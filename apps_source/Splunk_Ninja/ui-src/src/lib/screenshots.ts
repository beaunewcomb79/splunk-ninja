/**
 * Screenshot helpers — talks to the gateway /ui/screenshots/* endpoints.
 *
 * Two capture methods:
 *   - playwright: server-side headless Chromium logs into Splunk and shoots
 *   - selfie:     client-side iframe + html-to-image, posted as base64
 */

import html2canvas from 'html2canvas'
import { useGatewayStore } from '@/stores/gatewayStore'

export type ScreenshotMethod = 'playwright' | 'selfie'

function gatewayHeaders(): Record<string, string> {
  const { authToken } = useGatewayStore.getState()
  return authToken ? { Authorization: `Bearer ${authToken}` } : {}
}

/** Absolute URL for an image tag — null if gateway not configured. */
export function screenshotUrl(hashId: string, method: ScreenshotMethod): string | null {
  const { gatewayUrl } = useGatewayStore.getState()
  if (!gatewayUrl) return null
  return `${gatewayUrl}/ui/screenshots/${encodeURIComponent(hashId)}--${method}.png`
}

/** Fetch a screenshot as a blob URL (works around bearer-auth on <img src>). */
export async function fetchScreenshotBlobUrl(
  hashId: string,
  method: ScreenshotMethod,
): Promise<string | null> {
  const url = screenshotUrl(hashId, method)
  if (!url) return null
  try {
    const resp = await fetch(url, { headers: gatewayHeaders() })
    if (!resp.ok) return null
    const blob = await resp.blob()
    return URL.createObjectURL(blob)
  } catch {
    return null
  }
}

/** Ask which methods already have stored screenshots for this build. */
export async function getScreenshotStatus(
  hashId: string,
): Promise<{ playwright: boolean; selfie: boolean }> {
  const { gatewayUrl } = useGatewayStore.getState()
  if (!gatewayUrl) return { playwright: false, selfie: false }
  try {
    const resp = await fetch(
      `${gatewayUrl}/ui/screenshots/${encodeURIComponent(hashId)}/status`,
      { headers: gatewayHeaders() },
    )
    if (!resp.ok) return { playwright: false, selfie: false }
    return await resp.json()
  } catch {
    return { playwright: false, selfie: false }
  }
}

/** Trigger server-side Playwright capture. Resolves when PNG is on disk. */
export async function capturePlaywright(
  hashId: string,
  splunkUrl: string,
): Promise<void> {
  const { gatewayUrl } = useGatewayStore.getState()
  if (!gatewayUrl) throw new Error('Gateway not configured')

  // Splunk URL on the build record may be a relative path like
  // "/en-US/app/Splunk_Ninja/...". Make it absolute using the current
  // browser origin (which IS the Splunk Web origin in production).
  const absoluteUrl = splunkUrl.startsWith('http')
    ? splunkUrl
    : `${window.location.origin}${splunkUrl}`

  const resp = await fetch(`${gatewayUrl}/ui/screenshots/playwright`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...gatewayHeaders() },
    body: JSON.stringify({ hash_id: hashId, url: absoluteUrl }),
  })
  if (!resp.ok) {
    const text = await resp.text()
    throw new Error(`Playwright capture failed: ${resp.status} ${text}`)
  }
}

/**
 * Walk known Splunk Dashboard Studio container selectors and return the
 * vertical offset (px from doc top) of the first one we find. Falls back
 * to null so the caller can apply a fixed default.
 *
 * Splunk versions differ; cover the ones we've seen in the wild.
 */
function findDashboardContentTop(doc: Document): number | null {
  const selectors = [
    'splunk-dashboard-view',          // Studio web component (Splunk 10.x)
    '.dashboard-body',                // classic dashboard root
    '[data-test="dashboard-canvas"]', // newer Studio internal
    '.dashboard-view-content',        // Splunk Web wrapper
  ]
  for (const sel of selectors) {
    const el = doc.querySelector(sel) as HTMLElement | null
    if (el) {
      const rect = el.getBoundingClientRect()
      const offset = rect.top + (doc.defaultView?.scrollY ?? 0)
      if (offset > 0 && offset < 600) return Math.round(offset)
    }
  }
  return null
}

/** Browser-side selfie: iframe + html-to-image. Same-origin required. */
export async function captureSelfie(
  hashId: string,
  splunkUrl: string,
  waitMs = 8000,
): Promise<void> {
  const { gatewayUrl } = useGatewayStore.getState()
  if (!gatewayUrl) throw new Error('Gateway not configured')

  const iframe = document.createElement('iframe')
  iframe.style.cssText =
    'position:fixed; left:-99999px; top:0; width:1600px; height:1000px; border:0;'
  iframe.src = splunkUrl

  document.body.appendChild(iframe)
  try {
    // Wait for iframe load + extra time for dashboard panels to finish
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('iframe load timeout')), 30000)
      iframe.onload = () => { clearTimeout(timer); resolve() }
      iframe.onerror = () => { clearTimeout(timer); reject(new Error('iframe load error')) }
    })
    await new Promise((r) => setTimeout(r, waitMs))

    const doc = iframe.contentDocument
    if (!doc || !doc.body) {
      throw new Error('iframe document inaccessible (cross-origin?)')
    }

    // html2canvas — more permissive than html-to-image. allowTaint + useCORS
    // means we tolerate cross-origin images (they may render blank, but the
    // rest of the dashboard renders).
    const fullCanvas = await html2canvas(doc.body, {
      width: 1600,
      height: doc.body.scrollHeight || 1000,
      windowWidth: 1600,
      windowHeight: doc.body.scrollHeight || 1000,
      backgroundColor: '#ffffff',
      useCORS: true,
      allowTaint: true,
      logging: false,
      foreignObjectRendering: false,
    })

    // Crop Splunk page chrome — top nav, app sub-nav, and the dashboard
    // view header (title + Edit/Display/Actions toolbar). The combined chrome
    // is ~150px tall on a 1600-wide viewport in Splunk 9.x/10.x. Cropping
    // here keeps the upload small AND keeps the saved PNG viewer-ready.
    const cropTopPx = findDashboardContentTop(doc) ?? 150
    const canvas = document.createElement('canvas')
    canvas.width = fullCanvas.width
    canvas.height = Math.max(1, fullCanvas.height - cropTopPx)
    const ctx = canvas.getContext('2d')
    if (ctx) {
      ctx.drawImage(
        fullCanvas,
        0, cropTopPx, fullCanvas.width, fullCanvas.height - cropTopPx,
        0, 0, canvas.width, canvas.height,
      )
    }
    const dataUrl = canvas.toDataURL('image/png')
    const png_b64 = dataUrl.replace(/^data:image\/png;base64,/, '')

    const resp = await fetch(`${gatewayUrl}/ui/screenshots/selfie`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...gatewayHeaders() },
      body: JSON.stringify({ hash_id: hashId, png_b64 }),
    })
    if (!resp.ok) {
      const text = await resp.text()
      throw new Error(`Selfie upload failed: ${resp.status} ${text}`)
    }
  } finally {
    iframe.remove()
  }
}

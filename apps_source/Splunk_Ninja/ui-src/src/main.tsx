import React from 'react'
import { createRoot } from 'react-dom/client'
import { HashRouter } from 'react-router-dom'
import App from './App'
import './index.css'

function mount(container: HTMLElement) {
  container.textContent = ''
  // Add 'dark' class so our CSS custom properties (.dark { --background: ... }) activate.
  // Splunk controls <html> and won't have class="dark", so we set it on our root.
  container.classList.add('dark')
  // Also set it on <html> for any styles that target html.dark or :root.dark
  document.documentElement.classList.add('dark')
  createRoot(container).render(
    <React.StrictMode>
      <HashRouter>
        <App />
      </HashRouter>
    </React.StrictMode>,
  )
}

// Splunk's dashboard renderer injects <html> panel content asynchronously.
// MutationObserver waits for #ninja-root to appear before mounting React.
function waitForElement(id: string, timeout = 10000): Promise<HTMLElement> {
  return new Promise((resolve, reject) => {
    const el = document.getElementById(id)
    if (el) return resolve(el)

    const observer = new MutationObserver(() => {
      const found = document.getElementById(id)
      if (found) {
        observer.disconnect()
        resolve(found)
      }
    })

    observer.observe(document.body, { childList: true, subtree: true })

    setTimeout(() => {
      observer.disconnect()
      reject(new Error(`#${id} not found within ${timeout}ms`))
    }, timeout)
  })
}

waitForElement('ninja-root')
  .then(mount)
  .catch((err) => console.error('Splunk Ninja:', err.message))

import { buildRecordFromArtifact } from '@/lib/buildRecord'
import type { ArtifactResponse, SaveReport } from '@/lib/runEvents'
import { buildRecordExists, deployDashboardXML, saveBuildRecordWithGuard, viewExists } from '@/lib/splunk'

/**
 * Save a dashboard to Splunk: the view, then its KV Store build record.
 *
 * Each write is read back, because "the request was accepted" is not the same as
 * "Splunk has it". Never throws; the report says how far it got.
 */
export async function saveToSplunk(artifact: ArtifactResponse): Promise<SaveReport> {
  const { view_name: viewName, app } = artifact
  const report: SaveReport = {
    ok: false,
    view_saved: false,
    record_saved: false,
    url: `/en-US/app/${app}/${viewName}`,
    error: null,
  }

  const deployed = await deployDashboardXML(viewName, artifact.xml, app)
  if (!deployed.ok) {
    return { ...report, url: null, error: `Splunk did not accept the dashboard${httpNote(deployed.status)}.` }
  }
  if (!(await viewExists(viewName, app))) {
    return { ...report, url: null, error: 'Splunk accepted the dashboard, but it is not there when read back.' }
  }
  report.view_saved = true

  const missingRecord = 'The dashboard is in Splunk, but its build record is not, so it will not show in the builds list.'
  const record = buildRecordFromArtifact(artifact, new Date().toISOString())
  try {
    await saveBuildRecordWithGuard(record)
  } catch (err) {
    return { ...report, error: `${missingRecord} ${err instanceof Error ? err.message : String(err)}` }
  }
  if (!(await buildRecordExists(record))) {
    return { ...report, error: `${missingRecord} KV Store accepted the record, but it is not there when read back.` }
  }
  return { ...report, ok: true, record_saved: true }
}

function httpNote(status: number | null): string {
  if (status == null) return ' because Splunk did not answer'
  if (status === 401) return ' (HTTP 401). Your Splunk session may have ended, so sign in again'
  if (status === 403) return ' (HTTP 403). Your Splunk user may not save dashboards in this app'
  return ` (HTTP ${status})`
}

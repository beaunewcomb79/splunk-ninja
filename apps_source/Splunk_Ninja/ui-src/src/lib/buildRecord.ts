// The KV Store record of one saved dashboard version, and how a finished run
// becomes one. Pure, so it can be tested without a browser.

import type { ArtifactResponse, Usage } from './runEvents.ts'

export interface BuildRecord {
  hash_id: string
  dashboard_name: string
  view_name?: string        // Splunk view name (may differ from dashboard_name)
  // Lineage. Optional because rows saved before it existed do not have it.
  build_seq?: number        // monotonic per identity_hash; never reused
  parent_seq?: number | null // build_seq of the build this was forked from; null on root
  identity_hash?: string    // 8-char hash that groups all versions of one dashboard
  display_label?: string    // label from the lineage tree (e.g., "v3", "v1.1")
  version: string           // legacy display string
  theme: string
  timestamp: string
  created_at?: string       // ISO-8601, first seen; kept when the build is saved again
  updated_at?: string       // ISO-8601, last saved
  source?: 'kv' | 'filesystem' | 'registry'
  project: string
  prompt_summary: string
  final_prompt?: string    // full user prompt text (not truncated)
  file_path: string
  splunk_app_target: string
  splunk_url?: string      // direct link: /en-US/app/Splunk_Ninja/<view_name>
  needs_deploy?: boolean   // true if on filesystem but not yet deployed to Splunk
  /** All input read by the model, cached or not. Only true when cache_read_tokens is set. */
  input_tokens?: number
  output_tokens?: number
  /** Missing on builds saved when only uncached input was logged. */
  cache_read_tokens?: number
  cost_usd?: number
  duration_ms?: number
  model?: string
}

/** Input tokens of a build, or null when the full figure was never recorded. */
export function recordedInputTokens(build: BuildRecord): number | null {
  return build.cache_read_tokens == null ? null : (build.input_tokens ?? null)
}

/** `<identity hash>-b<seq>`: one KV Store row per saved version. */
export function buildKey(target: ArtifactResponse['target']): string {
  return `${target.hash}-b${target.build_seq}`
}

/** Turn a finished run into its build record. `nowIso` is the time of saving. */
export function buildRecordFromArtifact(artifact: ArtifactResponse, nowIso: string): BuildRecord {
  const { target, usage, prior } = artifact
  const parentSeq = artifact.arguments.match(/--parent-seq\s+(\d+)/)?.[1]
  const targetLabel = artifact.arguments.match(/--target-label\s+(\S+)/)?.[1]
  const prompt = artifact.prompt || artifact.arguments
  const spent = [usage, prior?.usage].filter((u): u is Usage => u != null)
  const total = (key: 'total_input_tokens' | 'output_tokens' | 'cache_read_tokens' | 'cost_usd') =>
    spent.reduce((sum, u) => sum + u[key], 0)

  return {
    hash_id: buildKey(target),
    dashboard_name: target.dashboard_name,
    view_name: artifact.view_name,
    build_seq: target.build_seq,
    parent_seq: parentSeq == null ? null : Number(parentSeq),
    identity_hash: target.hash,
    display_label: targetLabel ?? `v${target.build_seq}`,
    version: String(target.build_seq),
    theme: target.theme,
    timestamp: nowIso,
    created_at: nowIso,
    updated_at: nowIso,
    project: target.project,
    prompt_summary: prompt.slice(0, 200),
    final_prompt: prompt,
    file_path: target.json_path,
    splunk_app_target: artifact.app,
    model: spent[0]?.model,
    input_tokens: total('total_input_tokens'),
    output_tokens: total('output_tokens'),
    cache_read_tokens: total('cache_read_tokens'),
    cost_usd: total('cost_usd'),
    duration_ms: artifact.duration_ms + (prior?.duration_ms ?? 0),
  }
}

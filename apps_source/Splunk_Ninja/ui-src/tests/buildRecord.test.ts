import assert from 'node:assert/strict'
import { test } from 'node:test'
import { buildRecordFromArtifact, recordedInputTokens, type BuildRecord } from '../src/lib/buildRecord.ts'
import type { ArtifactResponse } from '../src/lib/runEvents.ts'
import { computeUsageStats } from '../src/lib/usageStats.ts'

const NOW = '2026-12-31T12:00:00.000Z'

const artifact: ArtifactResponse = {
  view_name: 'web--ocean-glass--b3--a1b2c3d4',
  app: 'Splunk_Ninja',
  xml: '<dashboard/>',
  json: {},
  target: {
    project: 'demo', dashboard_name: 'web', theme: 'ocean-glass', build_seq: 3, hash: 'a1b2c3d4',
    view_name: 'web--ocean-glass--b3--a1b2c3d4',
    json_path: 'projects/demo/dashboards/web--ocean-glass--b3--a1b2c3d4.json',
    xml_path: 'projects/demo/dashboards/web--ocean-glass--b3--a1b2c3d4.xml',
  },
  usage: {
    model: 'claude-opus-x', models: ['claude-opus-x'], input_tokens: 100, cache_read_tokens: 9000,
    cache_write_tokens: 900, output_tokens: 500, total_input_tokens: 10_000, cache_hit_rate: 0.9,
    cost_usd: 1.5, turns: 12,
  },
  prior: null,
  prompt: 'Add a host filter',
  arguments: 'web.json --project demo --build-seq 3 --parent-seq 1 --target-label v1.1 Add a host filter',
  duration_ms: 60_000,
}

test('the record keeps identity and lineage', () => {
  const record = buildRecordFromArtifact(artifact, NOW)
  assert.equal(record.hash_id, 'a1b2c3d4-b3')
  assert.equal(record.identity_hash, 'a1b2c3d4')
  assert.equal(record.build_seq, 3)
  assert.equal(record.parent_seq, 1)
  assert.equal(record.display_label, 'v1.1')
  assert.equal(record.file_path, artifact.target.json_path)
  assert.equal(record.final_prompt, 'Add a host filter')
})

test('a first build is a root labelled by its number', () => {
  const record = buildRecordFromArtifact({ ...artifact, arguments: 'x', target: { ...artifact.target, build_seq: 1 } }, NOW)
  assert.equal(record.parent_seq, null)
  assert.equal(record.display_label, 'v1')
})

test('usage is total input, with the resumed run added', () => {
  const alone = buildRecordFromArtifact(artifact, NOW)
  assert.equal(alone.input_tokens, 10_000)
  assert.equal(alone.cache_read_tokens, 9000)
  assert.equal(alone.model, 'claude-opus-x')

  const resumed = buildRecordFromArtifact({
    ...artifact,
    prior: {
      usage: { ...artifact.usage!, model: 'claude-sonnet-x', total_input_tokens: 5000, output_tokens: 100, cache_read_tokens: 4000, cost_usd: 0.5 },
      duration_ms: 30_000,
    },
  }, NOW)
  assert.equal(resumed.input_tokens, 15_000)
  assert.equal(resumed.output_tokens, 600)
  assert.equal(resumed.cache_read_tokens, 13_000)
  assert.equal(resumed.cost_usd, 2)
  assert.equal(resumed.duration_ms, 90_000)
  assert.equal(resumed.model, 'claude-opus-x')

  const onlySaved = buildRecordFromArtifact({ ...artifact, usage: null, prior: { usage: artifact.usage, duration_ms: 30_000 } }, NOW)
  assert.equal(onlySaved.cost_usd, 1.5)
  assert.equal(onlySaved.model, 'claude-opus-x')
})

test('usage totals leave out input that was never fully recorded', () => {
  const current = buildRecordFromArtifact(artifact, NOW)
  const older: BuildRecord = { ...current, cache_read_tokens: undefined, input_tokens: 42, model: '', cost_usd: 2 }
  assert.equal(recordedInputTokens(older), null)

  const stats = computeUsageStats([current, older])
  assert.deepEqual(stats.input, { total: 10_000, missing: 1 })
  assert.deepEqual(stats.cost, { total: 3.5, missing: 0 })
  assert.deepEqual(stats.models.map((m) => m.model), ['unknown', 'claude-opus-x'])
  assert.equal(computeUsageStats([older]).input.total, null)
  assert.equal(computeUsageStats([]).averageDurationMs, null)
})

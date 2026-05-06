// Lineage utilities for the build list (lineage-v2 model).
//
// Each build has:
//   build_seq    — monotonic integer per identity_hash, never reused
//   parent_seq   — build_seq of the build it was forked from (null on root)
//   identity_hash — 8-char hash that groups all versions of one dashboard
//
// Display labels ("v1", "v2", "v1.1") are derived from the tree, not stored
// as the source of truth. The labeling rule (matches user expectations):
//
//   - Root → "v1"
//   - First child of trunk-tip continues the trunk → "v{trunk+1}"
//   - Any other child branches as ".N" of its **major family**, where the
//     major family is the trunk node the build descends from.
//   - Branches don't get sub-branches; depth is capped at 2 ("v1.1", not
//     "v1.1.1"). Editing a branch produces another sibling within the same
//     family.

import type { BuildRecord } from '@/lib/splunk'
import { parseDashboardPath } from '@/lib/splunk'

// ── Parsing & comparison ──────────────────────────────────────────────────

export function parseVersion(v: string): number[] {
  return (v || '0').split('.').map((s) => {
    const n = parseInt(s, 10)
    return Number.isFinite(n) ? n : 0
  })
}

export function compareVersions(a: string, b: string): number {
  const av = parseVersion(a)
  const bv = parseVersion(b)
  const len = Math.max(av.length, bv.length)
  for (let i = 0; i < len; i++) {
    const x = av[i] ?? 0
    const y = bv[i] ?? 0
    if (x !== y) return x - y
  }
  return 0
}

// ── Identity & grouping ───────────────────────────────────────────────────

/**
 * Group key — different versions of the same dashboard share a key.
 * Prefer `identity_hash` from KV (lineage-v2), fall back to filename hash
 * (legacy 4-segment naming), then to project|name|theme for early rows.
 */
export function buildIdentityKey(b: BuildRecord): string {
  if (b.identity_hash) return `hash:${b.identity_hash}`
  const parsed = parseDashboardPath(b.file_path || '')
  if (parsed.hash) return `hash:${parsed.hash}`
  return `legacy:${b.project ?? ''}|${b.dashboard_name ?? ''}|${b.theme ?? ''}`
}

export function groupBuildsByIdentity(builds: BuildRecord[]): Map<string, BuildRecord[]> {
  const groups = new Map<string, BuildRecord[]>()
  for (const b of builds) {
    const k = buildIdentityKey(b)
    const arr = groups.get(k)
    if (arr) arr.push(b)
    else groups.set(k, [b])
  }
  // Sort each group by build_seq ascending (oldest first) for tree walking.
  // Records without build_seq (legacy) sort by `version` then created_at.
  for (const arr of groups.values()) {
    arr.sort((x, y) => {
      const xs = x.build_seq ?? -1
      const ys = y.build_seq ?? -1
      if (xs !== ys) return xs - ys
      const v = compareVersions(x.version || '0', y.version || '0')
      if (v !== 0) return v
      return (x.created_at || x.timestamp || '').localeCompare(y.created_at || y.timestamp || '')
    })
  }
  return groups
}

// ── Display label computation ─────────────────────────────────────────────

interface LabeledBuild {
  build: BuildRecord
  label: string
  isTrunk: boolean
  trunkPosition: number   // 1 for v1, 2 for v2, ... applies to trunk only
}

/**
 * Walk a group's builds in build_seq order and assign display labels.
 * Returns a Map keyed by build_seq → LabeledBuild.
 *
 * Falls back gracefully when records lack build_seq/parent_seq (legacy):
 * uses `version` as the label verbatim and treats the chain by version
 * comparison.
 */
export function computeDisplayLabels(group: BuildRecord[]): Map<string, LabeledBuild> {
  const out = new Map<string, LabeledBuild>()
  if (group.length === 0) return out

  // Fast path: every row has a stored display_label (post-migration).
  // Honor it verbatim — labeler rebuilds would otherwise be ambiguous when
  // multiple children share a parent (e.g. trunk extension vs sibling branch).
  // Trunk is inferred from "label has no dot", trunkPosition from the major.
  const allLabeled = group.every((b) => !!b.display_label)
  if (allLabeled) {
    for (const b of group) {
      const label = b.display_label!
      const major = parseInt(label.replace(/^v/i, ''), 10) || 0
      out.set(buildKey(b), {
        build: b,
        label,
        isTrunk: !label.includes('.'),
        trunkPosition: major,
      })
    }
    return out
  }

  // Legacy fallback path — no build_seq on any row in the group.
  const allLegacy = group.every((b) => b.build_seq == null)
  if (allLegacy) {
    for (const b of group) {
      const label = b.version || '1'
      out.set(buildKey(b), {
        build: b,
        label: `v${label}`,
        isTrunk: !label.includes('.'),
        trunkPosition: parseInt(label, 10) || 0,
      })
    }
    return out
  }

  // Lineage v2 path. Sort ascending by seq, walk top-down.
  const sorted = group.slice().sort((a, b) => (a.build_seq ?? 0) - (b.build_seq ?? 0))

  // Map from build_seq → labeled record (built incrementally).
  const bySeq = new Map<number, LabeledBuild>()
  // Track trunk membership for quick "is this build the current trunk-tip?" lookups.
  let trunkTipSeq: number | null = null
  let trunkPosition = 0
  // Branch counters keyed by major (e.g. "1" → next .N for v1's family).
  const branchCounters = new Map<number, number>()

  for (const b of sorted) {
    const seq = b.build_seq!
    const parentSeq = b.parent_seq ?? null

    if (parentSeq == null) {
      // Root → v1, starts the trunk
      trunkPosition = 1
      const labeled: LabeledBuild = {
        build: b,
        label: 'v1',
        isTrunk: true,
        trunkPosition,
      }
      bySeq.set(seq, labeled)
      trunkTipSeq = seq
      continue
    }

    const parent = bySeq.get(parentSeq)
    // Decide trunk vs branch.
    // Rule: a build extends the trunk if its parent is the trunk-tip AT THE
    // TIME the parent was created — i.e. parent is on trunk AND no earlier
    // sibling of this build has already extended the trunk.
    const parentIsTrunkTip = parent?.isTrunk && parentSeq === trunkTipSeq
    let labeled: LabeledBuild
    if (parentIsTrunkTip) {
      // First child of the current trunk-tip → continues trunk, +1 major.
      trunkPosition += 1
      labeled = {
        build: b,
        label: `v${trunkPosition}`,
        isTrunk: true,
        trunkPosition,
      }
      trunkTipSeq = seq
    } else {
      // Branch. Find the major-family root (the trunk ancestor of `parent`).
      const major = findMajorFamily(parent, bySeq)
      const next = (branchCounters.get(major) ?? 0) + 1
      branchCounters.set(major, next)
      labeled = {
        build: b,
        label: `v${major}.${next}`,
        isTrunk: false,
        trunkPosition: 0,
      }
    }
    bySeq.set(seq, labeled)
  }

  for (const lb of bySeq.values()) {
    out.set(buildKey(lb.build), lb)
  }
  return out
}

function buildKey(b: BuildRecord): string {
  return b.hash_id || `${b.dashboard_name}|${b.version}`
}

function findMajorFamily(start: LabeledBuild | undefined, bySeq: Map<number, LabeledBuild>): number {
  let cur = start
  // Walk up parents until we hit a trunk node, then return its trunkPosition.
  while (cur) {
    if (cur.isTrunk) return cur.trunkPosition
    const parentSeq = cur.build.parent_seq ?? null
    if (parentSeq == null) break
    cur = bySeq.get(parentSeq)
  }
  return 1
}

// ── Helpers used by UI for "edit older version" → next label ──────────────

/**
 * Given a target record being edited and the full group, decide the
 * label and (later) the parent_seq for the next build.
 *
 *   - Editing the trunk-tip → next major label, parent = target.
 *   - Editing anything else → next branch under target's major family,
 *     parent = target.
 *
 * Returns { label, parentSeq, isMajorBump }.
 */
export function planNextBuild(target: BuildRecord, group: BuildRecord[]): {
  label: string
  parentSeq: number | null
  isMajorBump: boolean
} {
  const labels = computeDisplayLabels(group)
  const labeled = labels.get(buildKey(target))
  // Find current trunk-tip
  const trunkTip = [...labels.values()]
    .filter((l) => l.isTrunk)
    .sort((a, b) => b.trunkPosition - a.trunkPosition)[0]

  if (labeled?.isTrunk && trunkTip && labeled.trunkPosition === trunkTip.trunkPosition) {
    // Editing the trunk-tip → major bump
    return {
      label: `v${trunkTip.trunkPosition + 1}`,
      parentSeq: target.build_seq ?? null,
      isMajorBump: true,
    }
  }

  // Otherwise, next branch in target's major family
  const major = labeled?.isTrunk
    ? labeled.trunkPosition
    : findMajorFamily(labeled, indexBySeq(group))
  // Count existing branches in this family
  let branchCount = 0
  for (const lb of labels.values()) {
    if (!lb.isTrunk && lb.label.startsWith(`v${major}.`)) branchCount++
  }
  return {
    label: `v${major}.${branchCount + 1}`,
    parentSeq: target.build_seq ?? null,
    isMajorBump: false,
  }
}

function indexBySeq(group: BuildRecord[]): Map<number, LabeledBuild> {
  // Lightweight wrapper for findMajorFamily when called outside of
  // computeDisplayLabels' main walk. Re-runs labeling to populate the map.
  const labels = computeDisplayLabels(group)
  const m = new Map<number, LabeledBuild>()
  for (const lb of labels.values()) {
    if (lb.build.build_seq != null) m.set(lb.build.build_seq, lb)
  }
  return m
}

/**
 * Allocate the next build_seq for a dashboard identity. Caller passes the
 * full group of existing builds — returns max(build_seq) + 1, or 1 if the
 * group has no rows yet.
 */
export function allocateBuildSeq(group: BuildRecord[]): number {
  let max = 0
  for (const b of group) {
    if (b.build_seq != null && b.build_seq > max) max = b.build_seq
  }
  return max + 1
}

export function isLatestInGroup(b: BuildRecord, group: BuildRecord[]): boolean {
  if (group.length === 0) return true
  const labels = computeDisplayLabels(group)
  const target = labels.get(buildKey(b))
  if (!target?.isTrunk) return false
  const trunkTip = [...labels.values()]
    .filter((l) => l.isTrunk)
    .sort((a, b2) => b2.trunkPosition - a.trunkPosition)[0]
  return trunkTip?.trunkPosition === target.trunkPosition
}

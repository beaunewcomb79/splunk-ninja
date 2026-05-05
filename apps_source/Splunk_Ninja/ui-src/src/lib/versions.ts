// Version utilities for the build list — dot-separated integer semver-ish.
//
// Versions look like "1", "2", "1.1", "2.3". Compare by splitting on '.' and
// comparing each segment as an integer (longer wins on tie — "1.1" > "1").

import type { BuildRecord } from '@/lib/splunk'
import { parseDashboardPath } from '@/lib/splunk'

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

/**
 * Group key identifies a "dashboard identity" — different versions of the
 * same dashboard share a key. Prefer the deterministic 8-char hash from the
 * filename (Phase 48); fall back to project|name|theme for legacy rows that
 * predate the hash convention.
 */
export function buildIdentityKey(b: BuildRecord): string {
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
  // Sort each group descending (latest first)
  for (const arr of groups.values()) {
    arr.sort((x, y) => compareVersions(y.version, x.version))
  }
  return groups
}

/**
 * Decide the output version when the user edits `target` and the dashboard
 * group has the supplied set of versions.
 *
 *   - Editing the latest version → major bump (next integer major).
 *   - Editing any older version  → minor bump within that target's major
 *     family: pick max minor among siblings sharing the major, +1.
 *
 * Examples (group versions in brackets):
 *   [1, 2]         edit 1   → "1.1"
 *   [1, 1.1, 2]    edit 1   → "1.2"
 *   [1, 1.1, 2]    edit 1.1 → "1.2"
 *   [1, 1.1, 2]    edit 2   → "3"     (major bump on latest)
 *   [1, 1.1]       edit 1.1 → "2"     (1.1 IS the latest)
 */
export function computeNextVersion(target: BuildRecord, group: BuildRecord[]): string {
  if (group.length === 0) {
    const major = parseInt(target.version, 10) || 0
    return String(major + 1)
  }
  // Latest = max version in group
  const latest = group.reduce((acc, b) => (compareVersions(b.version, acc.version) > 0 ? b : acc), group[0]!)
  if (compareVersions(target.version, latest.version) === 0) {
    // Major bump on the overall latest — keeps the linear "current" track.
    const major = parseInt(latest.version, 10) || 0
    return String(major + 1)
  }
  // Minor bump within target's major family
  const major = parseInt(target.version, 10) || 0
  let maxMinor = 0
  for (const b of group) {
    const segs = parseVersion(b.version)
    if ((segs[0] ?? 0) === major) {
      const minor = segs[1] ?? 0
      if (minor > maxMinor) maxMinor = minor
    }
  }
  return `${major}.${maxMinor + 1}`
}

export function isLatestInGroup(b: BuildRecord, group: BuildRecord[]): boolean {
  if (group.length === 0) return true
  const latest = group.reduce((acc, x) => (compareVersions(x.version, acc.version) > 0 ? x : acc), group[0]!)
  return compareVersions(b.version, latest.version) === 0
}

---
phase: quick-261231-prn
plan: 01
status: complete
---

# Quick Task 261231-prn: summary

Python now runs the dashboard stages, the gateway is the PM2 service `splunk-ninja-gateway`, the UI
shows only what the gateway reports, and every build is logged to `index=ninja`. Contract:
`agent-gateway/EVENTS.md`. Branch `feat/pipeline-runner`, not merged or pushed.

## Same prompt, before and after

| | Baseline (main) | New, run 1 | New, run 2 |
|---|---|---|---|
| Time | 8 min 3 s | 2 min 45 s | 2 min 27 s |
| Cost | $2.49 | $0.65 | $0.54 |
| Input tokens | 3,104,620 | 401,905 | 373,603 |
| Output tokens | 72,229 | 29,888 | 23,079 |
| Validator | clean | clean | clean |
| Panels with data | all 8 | all 8 | all 8 |

Run 1 refined with Haiku, run 2 with Sonnet. The recorded demo (a shorter request, 7 panels) took
2 min 1 s and $0.47.

## Verification

| Check | Result |
|---|---|
| Gateway tests | 614 passed, 1 expected failure (a known statistics bug) |
| Front end | lint clean, 24 tests passed, build passed |
| Mid-build question | the answer became the panel title |
| Reload, second tab | build and question came back in both |
| Cancel | Claude stopped in 0.5 s, no process left |
| Forced save failure | reported, no "Dashboard Complete"; the retry worked |
| KV Store warning | simulated at the page and in unit tests; Splunk was never stopped |
| Killed process | back after 4 s; mid-build 5.6 s, then resumed from Theme |
| Frozen event loop | back after 67 s (60 s limit), on a copy of the app with a test route |
| `pm2 resurrect` | brought the gateway back; the other 28 apps were untouched |
| Reboot | not tested |
| Cost and tokens | equal in the SDK result, `ninja:run`, the sum of `ninja:stage`, and the build record |
| Log outage plus gateway restart | 7 of 7 events arrived, once each |
| Demo privacy | no IPs, query strings, referrers or user names; no agent searched `autometa:events` |

## Differences from the plan

- Optimize and Tune use Sonnet 5.6: on one identical input it merged 4 base searches into 3, Haiku did not.
- `update` and `fix` have no shell and `pull` uses no agent. Other whole commands run in the SDK's
  sandbox. A review showed that text in the data could otherwise have reached a shell with Splunk's
  admin password.
- Building a dashboard again makes its next build. It used to overwrite build 1.

## Incident during testing

Splunk's parser runs subsearches unless told not to. A reviewer's probe therefore wrote an 18 GB
`zz_never.csv` in the search app's lookups folder; the reviewer stopped its search processes and
deleted the file. An empty `a.csv` from an earlier test was deleted too. The parser is now told not to run anything.

## Left for later

- `baseline-run-self-edits.patch`: edits the old pipeline made to its own instructions during the
  baseline. Undone. It proposes other names for two chart options; both names exist in Splunk's code.
- The ML alert agents default to `claude-sonnet-4-20250514`, which is retired, and one reads the empty
  index `ml_analytics`. Out of scope here.
- Agent searches run as a Splunk admin. A read-only Splunk user would be a second line of defence.
- `/status`, `/modules` and `/tasks/<id>` need no token (this Mac only).

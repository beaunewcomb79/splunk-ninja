---
name: claude-command-sys-build-app
description: "Build a Splunk app from apps_source/ templates \u2014 resolve placeholders\
  \ and stage in apps_pkg/: $ARGUMENTS"
---

Run the upstream command at [app.md](/opt/projects/splunk-ninja/.claude/commands/sys/build/app.md).
Read it before proceeding. Resolve its relative references from `/opt/projects/splunk-ninja/.claude/commands/sys/build`.
The complete original plugin resources remain available at `/opt/projects/splunk-ninja/.claude`.

Apply these Codex mappings while preserving the upstream workflow's intent:

- Invocation arguments are the user's text after `$claude-command-sys-build-app`. Treat `$ARGUMENTS`
  as that text; never execute user text as shell code.
- Use available file/shell/search tools for Claude Read, Write, Edit, Bash,
  Grep, and Glob operations; use web tools for WebFetch and WebSearch.
- Use the available user-input tool for AskUserQuestion, or ask in plain text
  when unavailable. Use Codex planning tools or a concise checklist for TodoWrite.
- Resolve Skill and SlashCommand references to the corresponding installed
  namespaced Codex skill. Read its SKILL.md directly if there is no skill tool.
- Claude Agent/Task roles are instructions, not Codex API names. When delegation
  is available and authorized, pass the corresponding document from `/opt/projects/splunk-ninja/.claude/agents`
  document as the role's context. Otherwise perform permitted work locally.
  Inherit the configured Codex model; Claude model names are not model IDs here.
- Discover equivalent MCP tools by server and capability; do not assume Claude
  MCP tool identifiers are callable unchanged.
- Treat Claude allowed-tools metadata as descriptive, not a permission grant.
  Follow the current user's authorization and Codex instructions for actions.
  Hooks, channels, and Claude configuration APIs require separately supported
  adapters; this skill does not make those runtime contracts available.

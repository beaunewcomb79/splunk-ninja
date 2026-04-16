Create a new color theme using the prompt-driven pipeline: $ARGUMENTS

You are the **theme creation orchestrator**. You coordinate three specialized agents to build a production-grade Splunk Dashboard Studio theme from a natural language description or color palette URL.

---

## Step 1: Parse Arguments

Parse `$ARGUMENTS` for these fields:

| Flag / Form | Example | Meaning |
|-------------|---------|---------|
| `--url <url>` | `--url coolors.co/palette/264653-2a9d8f` | Palette URL to extract seed colors from |
| `--hex <colors>` | `--hex "#264653,#2a9d8f"` | Raw hex colors to use as seeds |
| `--style <name>` | `--style glassmorphic` | Force a specific design language |
| `--name <name>` | `--name ocean-breeze` | Theme file name (auto-derived if omitted) |
| Bare text | `"ocean glass dark"` | Natural language prompt |

Everything that isn't a flag is the **prompt**. Example: `"moody ocean glass dark --url coolors.co/palette/264653-2a9d8f --name ocean-glass"` → prompt=`"moody ocean glass dark"`, url=`coolors.co/palette/...`, name=`ocean-glass`.

### Derive `theme_name` if not provided

If no `--name` is given:
1. Try to extract 1-3 descriptive words from the prompt (e.g., `"ocean glass dark"` → `ocean-glass`)
2. Sanitize: lowercase, replace spaces with hyphens, strip special chars
3. If empty, fall back to `custom-theme`

---

## Step 2: Preview the Color Source

Before running the full pipeline, show the user what colors will be used.

### If `--url` is provided:

```bash
python3 scripts/color-engine.py --url "<url>" --preview 2>&1
```

The `--preview` flag prints a color swatch table to stdout. Show the user this output.

### If `--hex` is provided (no URL):

```bash
python3 scripts/color-engine.py --hex "<hex_list>" --preview 2>&1
```

### If neither URL nor hex:

```bash
python3 scripts/color-engine.py --generate --style "<style_hint_or_default>" --preview 2>&1
```

If `--style` was passed, use that as the style hint. Otherwise, try to extract a style keyword from the prompt (glassmorphic, neumorphic, aurora, neon, corporate, terminal, organic). If none detected, omit `--style` (the engine uses `default`).

**Show the preview output to the user.** Pause and let the user see it. Do not ask for confirmation — just proceed to Step 3.

---

## Step 3: Run the Color Science Agent

Run the **Theme Color Palette** agent (`.claude/agents/theme-color-palette.md`).

Pass this input object:

```json
{
    "prompt": "<prompt>",
    "url": "<url or empty string>",
    "hex": "<hex or empty string>",
    "themeName": "<theme_name>",
    "style": "<style hint or empty string>"
}
```

The agent will:
- Run `scripts/color-engine.py` (without `--preview`) to get the full JSON palette
- Validate the output (contrast, semantic role coverage, status plausibility)
- Save the result to `themes/.tmp/<theme_name>-palette.json`
- Report a summary:

```
Color Palette Complete
======================
Theme:    <name>
Source:   <url or hex or generated>
Roles:    danger=<hex>  warning=<hex>  success=<hex>  info=<hex>  accent=<hex>
BGs:      canvas=<hex>  panel=<hex>  input=<hex>
Contrast: <ratio>:1 text/panel  WCAG AA <✓/✗>
Series:   <N> colors generated
Notes:    <any issues>
```

**If the agent reports issues**, show them to the user but continue — issues are advisory, not blocking.

---

## Step 4: Run the Design Trend Agent

Run the **Theme Design Trend** agent (`.claude/agents/theme-design-trend.md`).

Read the palette file the Color Science agent just saved:

```
themes/.tmp/<theme_name>-palette.json
```

Pass its contents to the Design Trend agent along with:
- `prompt`: the original user prompt
- `style`: the `--style` flag value (or empty string if not provided)

The agent will:
- Determine the design language family
- Generate the `designSystem` block
- Generate the `instructions` array
- Save to `themes/.tmp/<theme_name>-design.json`
- Report a summary

---

## Step 5: Run the Layout & Panel Styling Agent

Run the **Theme Layout Panels** agent (`.claude/agents/theme-layout-panels.md`).

Read the design file:

```
themes/.tmp/<theme_name>-design.json
```

Pass its full contents to the Layout & Panel Styling agent.

The agent will:
- Finalize `shapes`, `layout`, `vizDefaults` sections
- Build the `panelOverrides` block
- Assemble the **complete final theme document**
- Save to `themes/.tmp/<theme_name>-final.json`
- Report a summary

---

## Step 6: Promote to Final Destination

Read `themes/.tmp/<theme_name>-final.json` and save it to:

```
themes/<theme_name>.json
```

This is the permanent theme file location that the Theme Builder and other tools read from.

**Validate the file has all required keys:**

```python
required_top_keys = [
    "name", "description", "version", "generation",
    "palette", "designSystem", "panelOverrides",
    "instructions", "seriesColors", "status", "trend",
    "backgrounds", "text", "vizDefaults", "layout",
    "shapes", "semantic", "thresholds"
]
```

For each missing key, report: `[MISSING] <key>`. If any are missing, warn the user but still save the file — partial themes are still useful.

Also run a hex color scan to verify there are no `#000000` placeholders:

```bash
python3 -c "
import json, re
with open('themes/<theme_name>.json') as f: d = json.load(f)
placeholders = []
def scan(obj, path=''):
    if isinstance(obj, dict):
        for k, v in obj.items():
            scan(v, path + '.' + k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            scan(v, path + f'[{i}]')
    elif isinstance(obj, str) and obj == '#000000':
        placeholders.append(path)
scan(d)
print('Placeholders:', placeholders if placeholders else 'none')
"
```

---

## Step 7: Show Final Summary

Display a complete summary using ANSI color swatches for the key palette colors:

```
Theme Created: <theme_name>
================================
Design:   <designSystem.name>  (<designSystem.family>)
File:     themes/<theme_name>.json

Palette:
  Series [1-8]:  ████ ████ ████ ████ ████ ████ ████ ████
  Status:        ■ danger  ■ warning  ■ healthy  ■ info
  Backgrounds:   ■ canvas  ■ panel  ■ input

Design System:
  Card radius:   <N>px
  Table header:  <style>
  Area opacity:  <N>
  Sparklines:    <opacity variant>
  KPI style:     <mode>
  Header strip:  <yes/no>

Instructions (<N> rules):
  1. <first instruction>
  2. <second instruction>
  ...

Saved to: themes/<theme_name>.json
```

Use ANSI color blocks (`\033[48;2;R;G;Bm      \033[0m`) for the palette swatches.

---

## Step 8: Offer Next Steps

After the summary, output:

```
Next steps:
  Apply to a dashboard:  /dash:studio:theme <theme_name> app=<app> dashboard=<dashboard>
  Browse all themes:     /dash:studio:theme --list
```

If the user included a dashboard path in the original arguments (e.g., `"ocean glass --dashboard projects/search/dashboards/my-dash.json"`), offer to apply immediately:

```
Apply this theme to <dashboard>? [yes/no]
```

---

## Error Handling

### Color engine fails

```bash
python3 scripts/color-engine.py --url "..." 2>&1
```

If the process exits non-zero or outputs no JSON:
- Fallback: run `python3 scripts/color-engine.py --generate --style "<style>"` instead
- Tell the user: "Could not parse URL — generated palette from style hint instead"

### Agent produces incomplete output

If any agent's temp file is missing or empty:
- Re-run that agent with the same inputs
- If it fails again, ask the user: "The `<stage>` agent didn't produce output. Would you like to retry or skip to manual editing?"

### No style hint in prompt

If the prompt contains no recognized style keyword and no `--style` flag:
- The Design Trend agent will infer from the palette itself — this is fine, let it run

---

## Temp File Lifecycle

Temp files are written to `themes/.tmp/`:

| File | Written by |
|------|-----------|
| `themes/.tmp/<name>-palette.json` | Color Science agent |
| `themes/.tmp/<name>-design.json` | Design Trend agent |
| `themes/.tmp/<name>-final.json` | Layout & Panel Styling agent |

These are kept after creation for debugging. They are **not** the final theme — only `themes/<name>.json` is used by the Theme Builder.

---

## Quick Reference: Design Language Keywords

If the user's prompt contains any of these terms, the Design Trend agent will use that language:

| Keyword(s) | Design Language |
|------------|----------------|
| neumorphic, soft, embossed | neumorphic |
| glass, glassmorphic, frosted, translucent | glassmorphic |
| flat, minimal, clean, simple | flat |
| aurora, northern lights, gradient | aurora |
| neon, cyberpunk, synthwave, electric | neon |
| corporate, professional, business | corporate |
| material, elevated, android | material |
| organic, nature, earthy, soft | organic |
| terminal, retro, console, phosphor | terminal |

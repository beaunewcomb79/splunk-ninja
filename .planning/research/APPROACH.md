# Splunk Chrome Integration — Research

## Problem
Using `type="html"` view gives full CSS control but no Splunk chrome.
Using `<dashboard>` view gives Splunk chrome but Splunk CSS overrides our styles.

## Solution: Dashboard view + CSS isolation

### Approach
1. Use `<dashboard version="1.1" script="js/bundle.js" stylesheet="css/bundle.css">`
2. React mounts inside `<div id="ninja-root">`
3. Apply `all: initial` reset on `#ninja-root` to block Splunk's CSS cascade
4. Our CSS loads AFTER Splunk's (via stylesheet= attribute) and uses high-specificity `#ninja-root` scoping
5. Key Splunk elements to hide: `.dashboard-header`, `.fieldset`, panel chrome (we just want the top bar + our app)

### Why this works
- `all: initial` on `#ninja-root` resets ALL inherited CSS properties to their initial values
- Our stylesheet loads after Splunk's, so `#ninja-root *` selectors win specificity battles
- The Splunk bar (top header) renders OUTSIDE the dashboard body — it's above our panel, so it's unaffected by our reset
- Dropdown menus from the Splunk bar render in a portal (appended to `<body>`) so they naturally overlay everything

### CSS Reset Pattern
```css
#ninja-root {
  all: initial;
  display: block;
  /* Re-establish our own baseline */
  font-family: 'Geist', sans-serif;
  color: #e5e5e5;
  background: #0a0a0f;
  min-height: 100vh;
}
/* Also hide Splunk's dashboard chrome (panel borders, header row) */
.dashboard-header.clearfix { display: none !important; }
.fieldset { display: none !important; }
.dashboard-row .dashboard-cell { padding: 0 !important; }
.dashboard-panel { background: transparent !important; border: none !important; }
```

### Implementation Steps
1. Change control_plane.xml back to `<dashboard>` with script/stylesheet
2. Add CSS reset rules to bundle.css (or a separate splunk-reset.css)
3. Ensure Vite outputs to js/bundle.js and css/bundle.css
4. main.tsx uses MutationObserver to find #ninja-root (async injection)
5. Test: Splunk bar visible + functional, our app styled correctly below

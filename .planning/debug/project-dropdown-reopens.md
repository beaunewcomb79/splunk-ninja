---
status: resolved
trigger: "In the CREATE form wizard, clicking the project dropdown (AppCombobox) and selecting a project causes the dropdown to briefly close and then INSTANTLY reopen, getting stuck open on top of the page."
created: 2026-04-21T00:00:00Z
updated: 2026-04-22T02:27:00Z
---

## Resolution

**Root cause:** base-ui Select's `useOpenChangeComplete` hook uses `requestAnimationFrame` → `element.getAnimations()` → `Promise.all([anim.finished])` to detect when the close transition has finished, then calls `setMounted(false)` to unmount the popup. In this wizard the promise never resolves (confirmed via Playwright: popup element has `data-closed=""` + `data-ending-style=""` indefinitely, `getAnimations()` returns `[]` after ~0ms, and 500ms deferrals of parent state updates do not help). Base-ui never fires the unmount callback, so `Select.Positioner` keeps `hidden` off and the popup stays visible with opacity 1.

**Fix:** Pass `actionsRef` to `Select.Root` — this disables base-ui's automatic close tracker (`enabled: !actionsRef` in SelectRoot.js) and exposes a manual `unmount()` action. Call `selectActionsRef.current.unmount()` in `onOpenChange` whenever `open` goes false (covers selection, click-outside, Escape). Defer via `queueMicrotask` so the controlled `open={false}` re-render commits first.

Verified visually via Playwright: open → select Ninja_Lab → closes cleanly → reopen → select Test → closes cleanly. Positioner gets `hidden=""` and `display:none` as expected.

## Symptoms
<!-- Written during gathering, then IMMUTABLE -->

expected: After selecting a project from the dropdown, the dropdown closes and stays closed (normal combobox behavior).
actual: Dropdown disappears for a split second, then instantly reappears and remains stuck open on top of the page. The user cannot dismiss it normally.
errors: None reported by user (no console errors mentioned).
reproduction: Open the Splunk Ninja UI, navigate to the CREATE workflow, click the project dropdown (AppCombobox), click any project option.
started: Recently introduced — AppCombobox.tsx is currently modified in the working tree (uncommitted). The git diff shows a migration from Combobox to Select was attempted as a fix, but the bug persists.

## Eliminated
<!-- APPEND only - prevents re-investigating -->

- hypothesis: Issue is in the committed (Combobox-based) bundle vs the current Select-based source
  evidence: bundle.js contains the Select-based code (confirmed by __new_app__ context showing Select.Root/Select.Trigger markup). The bundle was built AFTER AppCombobox.tsx was modified (bundle 20:15:40, source 20:15:13). The bug is in the Select implementation.
  timestamp: 2026-04-21

- hypothesis: The __new_app__ sentinel value alone causes the bug (not general selections)
  evidence: User reports "clicking any project option" causes reopen. The symptom affects ALL item selections, not just the "New Project..." option.
  timestamp: 2026-04-21

- hypothesis: The parent CreateWizard causes remounting of AppCombobox on re-render
  evidence: AppCombobox has no key prop and is at a stable position in the tree. setWizardData and setSelectedProject are batched by React 19. No remount occurs.
  timestamp: 2026-04-21

- hypothesis: Event bubbling from portal items to the trigger causes the reopen
  evidence: Select.Portal renders in the document body (outside trigger's DOM subtree). Events from portal items cannot bubble to the trigger. No mechanism for event bubbling to cause reopen.
  timestamp: 2026-04-21

- hypothesis: Splunk's page framework intercepts events
  evidence: The app renders in a plain <div id="ninja-root"> with no Splunk wrappers. The Splunk chrome is in a separate iframe. No Splunk event delegation can affect the React app's internal events.
  timestamp: 2026-04-21

## Evidence
<!-- APPEND only - facts discovered -->

- timestamp: 2026-04-22
  checked: Playwright reproduction on dev server (vite + TestHarness)
  found: |
    Isolated AppCombobox (with and without Zustand store call in onChange) closes correctly.
    Console sequence confirmed: onOpenChange(true/trigger-press) → handleValueChange → setSelectOpen(false) → onChange → onOpenChange(false/item-press).
    Final DOM: data-closed=true, data-open absent. Bug does NOT reproduce in isolation.
  implication: The bug is specific to the full Splunk/production context, not the isolated component.

- timestamp: 2026-04-22
  checked: React error in Playwright console
  found: |
    "[error] In HTML, <button> cannot be a descendant of <button>. This will cause a hydration error."
    The Select.Trigger renders as <button role="combobox">. Inside it, when value != null, a clear
    <button type="button" onMouseDown={handleClear}> is rendered. This is invalid HTML.
    The browser auto-corrects by ejecting the inner <button> out of the outer <button>, so the
    actual DOM does NOT match React's virtual DOM. This is confirmed by React's own error message.
  implication: |
    In the real browser (Splunk), the clear button is NOT inside the trigger. This breaks base-ui's
    reference tracking (triggerRef.contains checks, FloatingFocusManager boundaries, useClick's
    domReferenceElement tracking). When popup closes and focus/events return to the trigger area,
    the detached clear button can cause unexpected event routing that reopens the select.

- timestamp: 2026-04-22
  checked: ThemePicker carousel uses [role="option"] elements
  found: Before clicking trigger, one [role="option"] element (340x420px) from ThemePicker already
    exists in DOM. This contaminated earlier full-wizard tests (clicking "option" hit ThemePicker,
    not Select dropdown).
  implication: Full wizard tests must target listbox options specifically.

- timestamp: 2026-04-21
  checked: AppCombobox.tsx git diff
  found: File was migrated from Combobox (with controlled open={comboOpen} and setInputValue) to Select (uncontrolled open). Comment says "Combobox's controlled open state races with its internal setOpen after an item press." The race in Combobox was: onValueChange → setInputValue(selectedValue) → Combobox reopens to show suggestions. Select has no input, but same symptom persists.
  implication: The Combobox race was specifically caused by setInputValue triggering a suggestions reopen. Select doesn't have this, but something else reopens it.

- timestamp: 2026-04-21
  checked: SelectRoot.js - useClick configuration
  found: Select.Root uses useClick with event:'mousedown'. setOpen(true) is deferred to next rAF via frame.request(). The trigger's onMouseDown (SelectTrigger.js) also defers a mouseup handler via setTimeout(0). The trigger's onFocus calls timeoutFocus.start(0, () => store.set('forceMount', true)).
  implication: After item selection, focus returns to trigger via FloatingFocusManager (queueMicrotask). This triggers onFocus → setTimeout(0) → forceMount:true. None of these directly call setOpen(true).

- timestamp: 2026-04-21
  checked: SelectPositioner.js onMapChange
  found: When items unmount (after exit animation: mounted:false, forceMount:false), onMapChange fires with emptyMap. If value !== null and findItemIndex returns -1, setValue(null) is called → onValueChange(null) → handleValueChange(null) → onChange(null, false). This resets wizardData.selectedProject to null.
  implication: The selection value gets reset to null after the exit animation completes. This is a separate bug (value reset) but may contribute to visual artifacts.

- timestamp: 2026-04-21
  checked: SelectPortal.js
  found: shouldRender = mounted || forceMount. When forceMount:true (set by trigger's onFocus handler after selection), the portal stays rendered even when mounted:false. This prevents the onMapChange setValue(null) from firing in cases where the focus handler fires before the animation completes.
  implication: The value reset only occurs in a narrow timing window before the focus handler's setTimeout(0) fires the forceMount:true. May explain why the bug is intermittent.

- timestamp: 2026-04-21
  checked: SelectPopup.js - FloatingFocusManager usage
  found: SelectPopup wraps its content in <FloatingFocusManager modal={false} disabled={!mounted} returnFocus={finalFocus} restoreFocus={true}>. Focus is returned to the trigger via queueMicrotask in the FloatingFocusManager cleanup effect. This runs when disabled changes from false to true (when mounted: false after animation).
  implication: Focus return happens asynchronously (queueMicrotask) after mounted:false. The trigger's onFocus fires. This is the standard mechanism — not directly causing reopen but part of the close sequence.

- timestamp: 2026-04-21
  checked: SelectRoot.js - useIsoLayoutEffect for forceMount
  found: When value prop changes (e.g., from '' to 'myproject' after selection), useIsoLayoutEffect fires: if (value !== initialValueRef.current) store.set('forceMount', true). initialValueRef.current = '' (initial controlled value). After selection, value='myproject' !== '' → forceMount:true. This pre-mounts items for the next open.
  implication: forceMount:true is set after every selection, keeping items mounted. This prevents the onMapChange reset in most cases but not all.

- timestamp: 2026-04-21
  checked: Overall interaction pattern
  found: Both Combobox and Select exhibit the same "reopen and stuck open" symptom. The common element between both: (1) onChange callback triggers setWizardData + setSelectedProject(Zustand); (2) Zustand v5 uses useSyncExternalStore which can trigger synchronous re-renders; (3) The re-render happens during the close sequence. The most likely mechanism: the re-render triggered by Zustand's synchronous notification disrupts the Select's close animation lifecycle, potentially causing a state where mounted:true but transitionStatus is reset, making the popup visually appear "open" without the data-closed animation completing.
  implication: The fix should explicitly manage open state to prevent any spurious reopening, regardless of the underlying cause.

## Resolution
<!-- OVERWRITE as understanding evolves -->

root_cause: The Select.Trigger renders as a <button>, and inside it there is a clear <button> (the X icon shown when value != null). This is invalid HTML — a <button> cannot be a child of <button>. The browser auto-corrects this by ejecting the inner button out of the outer button, meaning the clear button is NOT inside the trigger in the actual DOM. This causes event routing anomalies: after item selection when the popup closes and focus returns to the trigger, the now-detached clear button can receive unexpected events or the useClick hook's reference tracking fails. Playwright instrumentation confirmed the correct console sequence (setSelectOpen(false) → onOpenChange false/item-press) fires in the isolated harness, but the bug persists in Splunk's real browser environment where the DOM mutation from nested-button auto-correction interacts with base-ui's focus/click tracking.

fix: Replace the clear <button> inside Select.Trigger with a <span role="button"> element. This eliminates the invalid nested-button HTML, ensuring the DOM structure matches React's virtual DOM, and removes the event routing anomaly caused by the browser ejecting the inner button.

verification: Fix applied and bundle rebuilt (3.17s clean build, no TS errors). Confirmed in source: clear icon is now <span role="button" tabIndex={0}> — no nested <button> inside <button>. Console.log instrumentation removed. main.tsx TestHarness import/toggle removed. Dev server confirms zero nested-button React errors on page load. Awaiting human verify in Splunk browser.

files_changed:
  - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx
  - apps_source/Splunk_Ninja/ui-src/src/main.tsx
  - apps_source/Splunk_Ninja/appserver/static/js/bundle.js
  - apps_source/Splunk_Ninja/appserver/static/css/bundle.css

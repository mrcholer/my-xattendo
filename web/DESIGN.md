# My 42 UI conventions

The browser frontend is native HTML, CSS and JavaScript. No bundler, runtime dependencies, or remote assets.

- Keep existing IDs, data-view and data-v6-page hooks stable. Route visibility depends on #overview, its descendants, and CSS selectors. Do not remove legacy blocks solely because Overview hides them: Attendance uses several of them.
- Use existing theme tokens (--page, --surface, --card, --ink, --secondary, --muted, --border, --logged, --recorded, --locked, --error). Avoid hard-coded text/background colors. Preserve studio custom accents and radius/font settings.
- Shared spacing tokens --ui-space-1/2/3/4/6 represent 4/8/12/16/24px. --ui-touch is 40px, --ui-motion is 150ms. Keep reduced-motion support.
- Use existing 12-column Overview grid; cards should allow shrinking (min-width:0). Confine overflow to tables and heatmaps, not the document.
- Use semantic headings, labelled controls, focus-visible indicators and labelled scroll regions. Native modal dialogs retain their existing lifecycle. Keep the theme bootstrap synchronous to avoid a flash of the wrong theme.
- Update the service worker shell cache version whenever cached frontend assets change.

## Campus acceptance checks (not executed in this change)

1. Run make test; start make web. Test in Firefox and Chrome with the console open.
2. Sign in to Attendo and Intra; verify the local live badge, one-second timer, reconnect after interruption, lock history, and unchanged GNOME extension.
3. Visit Overview, Attendance, Analytics, Projects, Sessions, Lock history, Calendar, Reports, Insights, Settings, Notifications, Customize, System and Focus. Check titles, breadcrumbs, keyboard focus, active links, and back/forward.
4. Repeat at 360, 390, 768, 1024, 1280, 1440 and 1920px in light, dark and system themes. Check for page overflow, heatmap scrolling, sidebar focus trap, Escape, dialogs, command shortcuts, and form controls.
5. Verify privacy mode, including tooltips, command results, notifications and cached offline snapshots. Verify avatar upload, Mongo backup and Intra configuration; do not enter real secrets into test logs.
6. Check offline shell update, opt-in snapshot and installability. Check screen reader headings and labels, contrast, reduced motion and keyboard-only interactions.

The existing overview-current.svg is an illustration, not a captured browser screenshot. Do not claim visual regression tests passed until real browser tests have run.

## UI audit checklist

Status: implemented = source change made; partial = scope still incomplete; unverified = runtime or visual test required. None of these labels imply browser acceptance.

| Original issue | Before → after / remaining |
| --- | --- |
| A1–A3 | Stale repository/version/release labels → correct repository, version-neutral UI, explicit upstream releases. |
| A4–A5 | Mixed brand/static default title and breadcrumb → My 42, route titles and breadcrumbs. |
| B1 | Header inside main → header outside a single main; route shell and section hooks retained, project and command dialogs outside main. Footer retained inside content to preserve route visibility. |
| B2 | Profile and route headings competed → profile heading uses h2; detailed hierarchy still needs screen-reader verification. |
| B3–B5 | Added skip link, noscript fallback, route focus, icon labels; retained existing menu dismissal and improved focus behavior. |
| B6 | Native modal focus handling, backdrop dismissal and scroll locking added; browser verification required. |
| B7 | SVG viewBox normalized; common flame sprite extracted; other icon deduplication partial. |
| B8 | Labelled static tables and scroll regions; dynamically generated tables need runtime review. |
| B9 | System theme, dynamic theme-color, color-scheme metadata and reduced-motion styles. |
| B10 | Muted-text tokens improved; complete WCAG AA contrast measurement not performed. |
| C1–C2 | Removed redundant settings modal, retained preference controls, reduced duplicate header actions; full settings category rearrangement and appearance-control consolidation partial. |
| C3 | Attendance and settings sub-navigation improved; sidebar primary links retained. |
| C4 | Legacy attendance blocks retained because they are used on Attendance; no speculative deletion. |
| C5 | Shared empty-state styling and privacy states added; complete card-by-card retry/error state coverage partial. |
| D1 | Scripts deferred in existing order except early theme bootstrap; CSS preload added; only known obsolete dialog rules removed, broader unused CSS audit partial. |
| D2 | Shared spacing/motion/touch tokens and this document added; deeper token migration partial. |
| D3–D4 | Daily progress segments and attendance skeletons generated; existing ARIA and skeleton hooks retained. |
| D5–D6 | Cache bumped, manifest branding, Apple touch icon and dedicated maskable SVG added. Static server allowlist extended only for this new asset. Installability unverified. |
| E1–E4 | Layout and header refinements, responsive cards, navigation and heatmap scrolling improved; full visual testing unverified. |
| E5 | Existing password controls retained; keyboard import and responsive forms improved; full validation and secret-display review partial. |
| E6 | Notification, report, calendar tooltip, diagnostic and offline privacy presentation improved. Privacy is not encryption; complete masking audit unverified. |
| E7–E8 | Responsive and theme CSS changes made; all target widths, Firefox/Chrome and light/dark/system visual tests unverified. |
| E9 | Tabular timer digits added; complete number/date formatting consolidation partial. |
| F | Existing backend logic, protocol, timer, routes, integrations and dependencies retained; end-to-end regression testing required. |

### Static checks performed

- Syntax parsed all 22 JavaScript files (including the service worker).
- No duplicate IDs in the document; a single main element.
- No missing literal ID references in the checked modules other than the existing preview-only analytics-demo-data hook.
- All local HTML, manifest and service worker asset paths exist in the repository; required assets are in the shell cache list.
- No test execution claimed: Git clone failed in the execution environment because github.com could not be resolved. Run the campus acceptance checks above before merging.

### Intentionally retained

Route container #overview, legacy Attendance widgets, existing hash routes, preferences, custom theme system, all active data hooks and protocol behavior. The broad CSS cleanup is deliberately conservative because dynamically created elements and custom layouts depend on legacy selectors. The maskable SVG is a new standalone icon with an opaque background and central artwork.

### Follow-up: card recovery states

Shared `xattendoUI.showState` renders plain-text empty/error messages and optional Retry actions for Overview, Projects and Sessions. Loading regions expose `aria-busy`; request guards and existing abort logic are retained. This does not add polling, new requests or backend endpoints. Browser acceptance is still required.

### Follow-up: appearance controls and frontend validation

Appearance now groups preset accent, custom override, card radius, density, text size and reduced motion in one card. Existing preference storage keys and IDs remain stable. The inactive accent control is disabled so the override is explicit. Run `make test-ui` for static HTML, asset and cache validation; Node.js, when available, adds JavaScript syntax checking. The same static checks run under `make test`. Browser acceptance remains separate.

### Follow-up: date and number presentation

Overview fetch timestamps, notification times, Focus estimated finish, diagnostics and offline snapshot timestamps use the campus timezone (`Africa/Casablanca`) and 24-hour English formatting. Calendar dates remain UTC date-only values; attendance calculations, stored dates and elapsed-duration logic are unchanged. Analytics date labels use day-first English formatting. Numeric display regions use tabular digits. Static source checks are not a substitute for browser tests.

### Follow-up: startup dependency correction

The original synchronous body scripts ran before the deferred app.js. Deferring all body scripts while leaving app.js in the head changed that order and could cause app.js to call my42Live.start before live.js initialized. app.js now runs last, after all deferred components. Removed its duplicate sidebar active-link handler so navigation.js is the single route presentation owner. The static bootstrap test asserts app.js is last. Runtime acceptance still required.

### Follow-up: shared state styles and privacy navigation

Derived widgets reuse the same empty-state markup as Overview and Campus pages (with an equivalent early-bootstrap fallback). Removed redundant empty-state styling, a duplicate narrow-header declaration, and conflicting calendar pointer/focus overrides. Calendar hours and tooltips remain redacted in privacy mode; ordinary date navigation remains keyboard accessible. Shared error states clear an active skeleton before displaying recovery controls. Cache version 37. This is targeted cleanup, not a complete unused-CSS elimination. Runtime verification remains pending.

### Continuous validation

The Frontend checks workflow runs `make test-ui` on pushes to main and ui-audit-fix, pull requests to main, and manual dispatch. It uses Python 3.12 and Node 22, needs no campus credentials, and has read-only repository permissions. It does not exercise the backend or replace browser acceptance tests. Review its actual result before merging.

### Browser smoke validation

CI additionally serves the static frontend on localhost and runs Chromium via Playwright (test-only dependency). The fixture intercepts WebSocket and API requests and blocks external network traffic. It checks startup, route navigation, theme selection, calendar privacy labels, viewport overflow and command dialog keyboard behavior. Synthetic responses do not validate real campus services, backend calculations or integrations. Firefox and real campus acceptance remain separate. The first browser result must be reviewed before claiming a pass.

### Verified Chromium baseline and expanded CI

GitHub Actions run [46693543093](https://github.com/mrcholer/my-xattendo/actions/runs/46693543093) passed all six static checks and the synthetic Chromium smoke test at commit 2206a458. The browser log confirms fourteen routes and seven Overview viewport widths, with no captured runtime errors. The next workflow adds Firefox as an independent matrix job and runs the existing offline Python regression suite in addition to frontend checks. Theme checks now assert the actual requested theme, including the system preference. These expanded checks must pass before claiming cross-browser or backend regression coverage. Real campus acceptance and exhaustive accessibility/contrast testing remain manual.

### Expanded CI findings

Run 46693944153 passed Firefox and the static frontend suite but reported Chromium document overflow at 360px and an installer regression: uninstall left server.log behind. The uninstaller now removes its runtime log under the existing control lock when no server record exists; ordinary stop retains diagnostic logs. Narrow Overview/header layouts allow wrapping instead of clipping. Browser assertion failures now include overflowing element details. The precise Chromium overflow source was not identified by the previous log, so the responsive fix is provisional pending CI. Cache 38.

### Narrow profile and heatmap follow-up

CI run 46695456986 verified all 119 offline tests and Firefox. Chromium still overflowed at 360px; its diagnostic output identified profile eyebrow, button, heat legend and heat action elements. Narrow profile uses bounded grid tracks, full-width action controls and smaller avatar; heat legend and selected-day actions wrap in bounded tracks while the heatmap remains independently scrollable. No global horizontal clipping was introduced. Cache 39. Awaiting Chromium verification.

### Post-merge follow-up

Run 46696412018 passed all jobs, but run 46697462739 reproduced intermittent Chromium overflow on an unnamed action anchor. Bound narrow Overview action buttons and include text and parent identifiers in overflow diagnostics. Added mobile drawer Escape/focus-return coverage. Cache 40. Verification pending; contrast and real campus acceptance remain open.

### Default theme contrast checks

PR #6 merged after all three jobs passed in run 46698637607. The follow-up checks resolved default text/status tokens against page, card and surface backgrounds at WCAG AA 4.5:1 in both themes and system mode. Darkened light recorded/locked colors conservatively. This is token-level coverage, not a full WCAG audit: custom accents, gradients, charts, images, focus indicators and actual rendered combinations still require separate checks. Cache 41; new CI pending.

### Custom accent legibility

Default token contrast passed in CI 46699288611. Custom accents now retain the user's chosen value but adjust the rendered accent toward black (light theme) or white (dark theme) until 4.5:1 contrast is reached on standard opaque surfaces. Theme changes recompute the adjustment. Browser tests cover white on light and black on dark. Cache 42. This does not establish contrast for every possible rendered background or WCAG compliance; CI verification pending.

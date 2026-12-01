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

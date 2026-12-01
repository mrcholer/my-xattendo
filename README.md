<div align="center">

# My 42 · Xattendo

**Your 42 campus profile, attendance and projects — in one local dashboard.**

![Version](https://img.shields.io/badge/version-Live%20Workspace-a99bf5)
![Platform](https://img.shields.io/badge/platform-Linux-33353d)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![Frontend](https://img.shields.io/badge/frontend-Vanilla%20JS-F7DF1E)

[Features](#features) · [Installation](#installation) · [42 API setup](#connect-the-42-api) · [Architecture](#architecture) · [Troubleshooting](#troubleshooting)

</div>

My 42 is a local campus companion for 1337 students, built on the original [Attendo project by Mohamed Nasih](https://github.com/mohamednasih/attendo). It combines Attendo records, 42 Intra academic information and observed workstation locks in an Intra-inspired interface.

## Live updates

The dashboard connects to the local WebSocket endpoint `/api/live` automatically. A shared server loop checks campus sessions and fetches today's attendance, then pushes snapshots to open tabs. The loop waits 30 seconds between completed full snapshots; actual timing depends on Attendo and Intra latency. A separate server-side timer pushes lightweight updates every second using fresh Intra totals and matching local lock information. The live estimate pauses during observed locks and when source data becomes stale. Official Attendo records stay separate. The header displays the live connection state. If the socket disconnects, the app reconnects automatically without an HTTP polling fallback. Attendance, session checks, history, analytics, profile and project catalog use WebSocket messages. Open profile/project views update on incoming live snapshots at a slower cadence to limit upstream API calls. Assets, avatar image bytes and explicit settings changes retain HTTP. The GNOME and terminal integrations continue their own local collection. The socket accepts bounded, allowlisted read requests from same-origin localhost connections; no extra port or dependency is required.

## Current workspace

- Profile-first Overview with a full-width profile banner, cursus selector and academic statistics.
- Minimal attendance clock with a 36-segment daily progress bar and a direct Focus Mode shortcut.
- Compact Attendo connection card stacked above a flexible Python Piscine card.
- Yearly campus activity heatmap, project search and filters, grades, local project notes and GitHub links.
- Animated sidebar-only page navigation, mobile drawer and configurable card sizes, order and visibility.
- Optional SQLite attendance archive, shared backend cache and a native WebSocket Mini timer.
- Streaks with a flame beside the profile name, live daily progress, configurable rest days, and permanent local achievements.
- Conservative registration-window checks: Python module flags alone do not indicate a Piscine opening.

## Features

| Section | What you can do |
| --- | --- |
| **Overview** | View your profile, net attendance, recorded time, period goal, projects, Python Piscine availability and sync status. |
| **Attendance** | Inspect daily attendance and historical records, use the goal planner and enter focus mode. |
| **Analytics** | Explore charts, heatmap, calendar, monthly reports, forecasts and CSV exports. |
| **Projects** | Switch between your cursus, view registrations, validated projects, grades and available project sessions. |
| **Sessions** | Review campus location intervals and observed screen-lock history, including an hourly chart. |
| **Settings** | Manage themes, goals, refresh preferences, API credentials, notifications, appearance and diagnostics. |

The interface supports dark, light and system themes, a collapsible sidebar, **Ctrl+K** quick actions, responsive layouts, loading placeholders and optional offline snapshots.

## Dashboard preview

![Illustration of the My 42 Overview layout (not a live screenshot)](docs/screenshots/overview-current.svg)

*Current source-based layout illustration with fictional demo values. This is not a live browser screenshot or actual student information.*

The preview reflects the current sidebar, segmented attendance timer, stacked Attendo/Python Piscine cards, activity heatmap and project workspace.

### Earlier screenshots

<details>
<summary>View earlier dashboard previews (demo data)</summary>

These images show the earlier Xattendo interface, before the current workspace refactor. They are retained only as historical captures.

![Earlier overview](docs/screenshots/overview.webp)

| Analytics | Insights |
| --- | --- |
| ![Analytics](docs/screenshots/analytics.webp) | ![Insights](docs/screenshots/insights.webp) |
| **Calendar** | **Appearance and widgets** |
| ![Calendar](docs/screenshots/calendar.webp) | ![Customization](docs/screenshots/customize.webp) |

![Focus mode](docs/screenshots/focus.webp)

</details>

## Installation

### Requirements

- Linux with Python 3.10+ and Make.
- A supported browser (Firefox recommended) and signed-in 1337 Attendo and 42 Intra accounts.
- Git access to this repository.

No Node.js build step is required. Installation is user-local.

```bash
git clone https://github.com/mrcholer/my-xattendo.git
cd my-xattendo
make install
```

The installer creates the `logged-time` command, starts the local server and configures login startup. Keep the project folder in its installed location.

```bash
logged-time
```

The default dashboard address is [http://localhost:47831](http://localhost:47831).

Sign in to [Attendo](https://attendo.1337.ma/students/login) and [42 Intra](https://profile.intra.42.fr/) using the account sign-in panel. Return to the dashboard and refresh the session status if needed.

> [!NOTE]
> Firefox is recommended. Chrome-based browsers may take around 30 seconds to detect your sign-in. The 42 API connection described below is additional to your normal campus sign-in.

### Update

From your My 42 project directory:

```bash
make
```

This pulls updates from the configured Git remote, stops the previous server, migrates lock history if needed and reinstalls the launcher. Use **Ctrl+Shift+R** in your browser after updating.

### Uninstall

```bash
make uninstall
```

This stops the application and removes the launcher and startup integration. Saved lock history is preserved.

## Connect the 42 API

Full academic profile information, project registrations and exact Intra location intervals require authorized 42 API access.

1. Open [42 API applications](https://profile.intra.42.fr/oauth/applications) and create or select an authorized application with the public scope.
2. In My 42, open **Settings → 42 Intra API**.
3. Enter the application's UID and secret, then click **Connect to 42 API**.
4. Use **Test connection** to verify authorization. Refresh Overview or Projects.

The server uses the client-credentials flow, stores the application credentials in a local mode-600 JSON file and renews access tokens on demand. **Disconnect** removes the saved application credentials, but does not remove separately configured manual tokens.

> [!IMPORTANT]
> Never commit API credentials, access tokens, browser cookies or private attendance records. Rotate any secret that has been exposed. Local file permissions restrict access but do not encrypt the credential file.

### Avatar troubleshooting

Profile images downloaded successfully by the backend are cached persistently in `$XDG_DATA_HOME/my-42/avatars/` (default `~/.local/share/my-42/avatars/`), independently of the project checkout in goinfre. If the CDN returns HTTP 403, open **Settings → Profile photo**, choose your own saved image, and click **Save photo**. This account-specific override takes priority over automatic retrieval and is saved with mode 600. Use **Use automatic photo** to remove the override. No images are committed to Git.

To save a photo already downloaded from your signed-in Intra account, run from the project folder:

```bash
python3 -c 'import sys; from pathlib import Path; import campus_features as c; print(c.change_avatar(Path(sys.argv[1]).read_bytes()))' "$HOME/Downloads/avatar.jpg"
```

Then open Overview. A remote CDN HTTP 403 cannot be solved by changing the local storage path; a saved, authorized image is needed.

My 42 tries image URLs returned by the 42 API directly in the browser (without sending credentials), then tries the local image endpoint. If the API does not return the correct image, create a private `$XDG_CONFIG_HOME/xattendo/avatar.json` (default `~/.config/xattendo/avatar.json`) with mode 600 and this format:

```json
{"login":"YOUR_LOGIN","url":"https://cdn.intra.42.fr/users/IMAGE_ID/small_YOUR_LOGIN.jpg"}
```

The override applies only to the matching signed-in account. Keep personal image URLs out of Git. Refresh the profile to retry. Initials remain visible if both methods fail.

### Manual token (optional)

In Bash:

```bash
mkdir -p ~/.config/xattendo
umask 077
read -rs -p '42 API access token: ' token; echo
printf '%s\n' "$token" > ~/.config/xattendo/intra-token
unset token
chmod 600 ~/.config/xattendo/intra-token
```

Alternatively, provide `INTRA_API_TOKEN` in the server environment. Manual tokens must be renewed when they expire.

See the [official 42 API documentation](https://api.intra.42.fr/apidoc/2.0.html).

## My 42 Streaks

The flame beside your profile name opens your streak achievements. The customizable Overview card shows attendance, daily-goal and observed completed-period streaks, with a weekly calendar and live goal progress. The default minimum is four recorded hours per day; the separate streak goal is 6.5 hours. Rest days and holiday dates are configurable. Missing data leaves continuity unconfirmed rather than inventing attendance. Today's live estimate is provisional; milestone unlocks use recorded hours only.

Streak history, rules and achievements are stored per account in the local My 42 SQLite database, independently of the optional general-purpose archive. You can clear streak history in the achievement dialog; available campus records may rebuild it on subsequent snapshots. Changing thresholds recalculates known streaks but does not remove previously earned achievements. Period streaks use observed completed periods and the reported target at capture time.

## My 42 Mini

Launch the optional native floating attendance timer using:

```bash
make mini
```

Requires existing Python GTK 3 bindings. Mini uses the local WebSocket connection and supports compact and detailed views, adjustable opacity and always-on-top mode.

## GNOME extension

The GNOME Shell 42 extension displays attendance, daily progress, recorded time and screen locks in the desktop top bar.

From the repository:

```bash
make gnome
gnome-extensions enable logged-time@local
```

If GNOME has not discovered the extension, log out and back in before enabling it. The extension targets GNOME Shell 42; newer Shell versions use a different extension API.

## Attendance and data accuracy

- Today's and yesterday's net attendance may be estimates calculated from Intra location time minus observed locks.
- Official Attendo recorded time is displayed separately. Recorded values already exclude locks.
- Lock history can be incomplete, particularly when the collector was not running on a workstation.
- Period charts use recorded data; the previous period is identified separately when no current period is available.
- An open project session does not guarantee personal eligibility. Unknown registration status is not treated as closed.
- Exact session intervals and full academic data depend on the permissions and availability of the 42 API.

## Architecture

```text
my-xattendo/
├── web/
│   ├── index.html          # Dashboard markup and page templates
│   ├── style.css           # Shared styling
│   ├── app.js              # Attendance and session controller
│   ├── home.js             # Profile-first overview
│   ├── campus.js           # Projects and session views
│   ├── ui.js               # API settings and loading states
│   ├── theme.js            # Theme preferences
│   ├── sw.js               # Offline application shell
│   └── components/
│       ├── navigation.js   # Main routes and section tabs
│       ├── analytics.js    # Period analytics
│       ├── preferences.js  # Dashboard preferences and quick actions
│       ├── dialog.js       # Dialog interactions
│       ├── tools.js        # Reports, forecasts and other tools
│       ├── locks.js        # Hourly locks and period breakdown
│       ├── home.css        # Overview layout
│       └── layout.css      # Navigation and attendance layout
├── gnome-extension/       # GNOME Shell 42 integration
├── website.py             # Loopback HTTP and WebSocket server
├── live_updates.py        # Shared WebSocket event hub
├── live_timer.py          # One-second local attendance estimates
├── rpc_cache.py           # Bounded request cache
├── attendance_archive.py  # Opt-in SQLite attendance archive
├── mini.py                # Native floating timer
├── daily.py               # Attendance calculations
├── attendo_client.py      # Attendo integration
├── intra_client.py        # Intra location integration
├── campus_features.py     # Academic profile and project catalog
├── intra_credentials.py   # Local OAuth credential management
├── shared_history.py      # SQLite lock history
├── server_control.py      # Local server lifecycle
└── Makefile               # Installation, updates and tests
```

The frontend uses native HTML, CSS and JavaScript. The Python server binds to the local loopback interface. API credentials remain on the workstation; they are not included in browser preferences or Git. Offline snapshots are optional and may contain personal attendance data accessible to the local browser user.

### Development commands

| Command | Purpose |
| --- | --- |
| `make web` | Run the local web server in the foreground |
| `make test` | Run the offline Python unit tests |
| `make stats` | Show attendance in the terminal |
| `make once` | Produce one daily report |
| `make locks` | List observed lock intervals |
| `make help` | List additional commands |

## Troubleshooting

| Issue | What to check |
| --- | --- |
| Old interface after updating | Run `make` from the My 42 repository and hard-refresh the browser. |
| Profile or avatar unavailable | Test the API connection in Settings and refresh. A fallback avatar is shown when the image cannot load. |
| Projects missing | Verify the selected cursus and the API application's permissions. |
| Project catalog request fails | Retry later; project catalog requests use smaller pages to reduce response sizes. |
| Current period unavailable | Attendo may not have opened a current period. Inspect previous records in Analytics. |
| Missing lock records | Run the collector on each workstation used. Unavailable historical records cannot be reconstructed. |

## Restart recovery and MongoDB Atlas

`make` pulls fast-forward updates and reinstalls, replacing any running server from this checkout. `make restart` performs recovery without a Git pull. The launcher checks process ownership, script path, process start time, and HTTP health. It removes stale PID files, resumes suspended My 42 processes, tries graceful termination, and only escalates to a forced stop for matching processes. An unrelated listener is left alone; an available alternative port is selected. Login sessions, SQLite and configuration files are preserved.

Open **Settings → MongoDB Atlas** to optionally back up your recorded attendance, streak days, earned achievements, completed periods and streak rules. Paste an Atlas `mongodb+srv://` URI with a real URL-encoded password, choose a database (default `my42`), and select **Connect & back up**. The Atlas database user needs write access to the selected database and the workstation must be allowed by the Atlas network access list. The optional PyMongo driver is installed without sudo by `make dependencies`. If it cannot be installed, local mode still works.

The server stores the URI only in a private mode-600 configuration file outside the checkout. It never returns the URI to the UI or includes it in the backup. Data is saved to `attendance_backups` as a snapshot for the signed-in campus account and configuration, updated at most once every two minutes during successful live report sampling. **Back up now** triggers a manual update. The local SQLite database remains authoritative, and the remote copy is a one-way backup, not automatic cross-device restore. Disconnecting removes local connection settings without deleting the remote backup. Clearing local attendance/streak history is reflected in the next backup. Cookies, tokens, credentials and screen-lock logs are excluded.

## Lock-history storage

Workstations share the SQLite database at
`~/.local/state/logged-time/history/locks.sqlite3`. Stop older JSON-writing
collectors before deploying the update. The `make` update and desktop-login
updates both import existing JSON history, verify the database, and remove the
original JSON files after the import commits. Updated collectors write directly
to SQLite.

If an import fails verification, the originals stay in place and the app
reports the error. To rerun the migration and cleanup immediately, use
`make migrate-history`. To import without removing files during that command,
run `python3 shared_history.py migrate` instead.
The older archive at `~/.local/state/logged-time/locks.sqlite3` is read separately.

## Credits

My 42 extends [Mohamed Nasih's Attendo](https://github.com/mohamednasih/attendo). The original attendance integration and local lock-history architecture are retained.

The original project uses [CommitGen](https://github.com/mohamednasih/commitgen-project) for commit messages.

**Status:** current workspace changes are committed. The README preview is a layout illustration; live campus, browser and GNOME compatibility still require workstation testing.

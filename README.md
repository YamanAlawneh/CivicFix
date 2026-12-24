# CivicFix

[Open the live course demo](https://civicfixcp23.pythonanywhere.com/) · [Part 2 requirements and checks](REQUIREMENTS.md)

The shared demo requires a separate access code. Use sample photos and fictional identities. Keep the code private. Local setup is independent of this gate.

Municipal Issue Reporting and Service-Level Tracking System – SE440

Bilingual Flask / SQLite teaching MVP. Use synthetic data only. The local OIDC simulator lets anyone at this machine choose a staff identity. Keep the service on loopback.

## Run
On Windows with Python 3.12, double-click **Start.cmd** or run `./Start.cmd`. The first start needs Internet access for packages. Open **https://localhost:5000** when the server prints that address. A fresh local self-signed certificate is expected on each launch. Use the browser's local exception only for this test address. Stop with Ctrl+C. Do not run a second copy on the same port. To test in isolation set CIVIC_PORT to a free port and CIVIC_DATA to a new private folder before starting. Use the printed address.

On Linux or macOS with Python 3.12 run from the repository root

```sh
python3.12 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt && .venv/bin/python server.py
```

On a private course VM, bind the same service to loopback and forward localhost port 5000 through the university-approved secure tunnel. The hosted demo uses separate configuration.

## Walkthrough
1. Register a synthetic resident such as demo@example.invalid with a password of 8–128 characters. Copy the **Local mailbox** verification URL from the running console into the browser within 30 minutes. This simulates email delivery. For an actual test inbox set SMTP_HOST, SMTP_USER and SMTP_PASSWORD in the process environment for SMTP over TLS on port 465. Never commit credentials. Restarting invalidates links and sessions unless CIVIC_SECRET is set privately.
2. Choose a category, North or South, click the map or enter coordinates manually, add a description and optionally a site photo. Allow precise location access. The fix must be recent with accuracy of 100 m or better. Stay in Jordan within 100 m of the fix, including manual entries. Clear resets the selection. Amman and Zarqa are in North. Matching open reports use a separate 50 m radius and the same category. Photo limits are 25 MiB, 52 megapixels and 20,000 pixels per side. Supported decoders include JPEG, PNG, WebP, HEIF, AVIF, GIF, BMP, TIFF, ICO and JPEG 2000. OpenStreetMap tiles need Internet. A duplicate prompt lets you cancel and follow the existing issue or submit a separate report.
3. Use different browser profiles or sign out between actors. Under Staff sign-in choose a department or role, then View department accounts. Use Change department on the account screen to switch roles before signing in. An outdated form returns to the department picker. Choose Report dispatch and sign in as Report dispatcher. Merge a nearby duplicate or reject with a reason, or choose a priority and matching crew. Crew IDs 1–5 handle potholes, 6–10 lighting, 11–15 waste and 16–20 drainage.
4. Select Road and pothole repairs and sign in as Crew 1 for a pothole assigned to crew 1. Check the open job count beside the crew. Accept the assignment, start work, then attach a repair note and photo. As the original resident confirm or reopen. Refresh after another actor makes a change. In-app notices show the latest 100 events.
5. Choose Service supervision and sign in as Municipal services supervisor to review a department over the inclusive UTC assignment date range. On-time share counts the latest resolved or confirmed repairs at or before due time divided by all currently resolved or closed repairs. Overdue means still assigned or in progress after the deadline. Results also include pending work. Admin can reconcile due times with resolution events. The public monthly CSV uses the UTC closure month.
6. Pilot defaults live in config.py and static/ui.js. North/South and category labels are illustrative. Change departments only with a matching crew data migration. Reopening returns to In progress with the same deadline. If the original crew has eight active jobs, the reopened report stays In progress with its original deadline. The dispatcher receives a capacity notice and reassigns it to an available crew in the same department. It still counts in the department dashboard.

## Verification
Node.js is only needed for the two JavaScript checks. After activating the virtual environment or replacing python with .venv/Scripts/python.exe on Windows

```sh
python -m pytest -q --cov=. --cov-config=.coveragerc
node --check static/ui.js
node --check static/sla_picker.js
python load_test.py
```

The tests create temporary databases. tests.txt records 80 passing tests and 92.38% Python coverage. performance.txt records three local runs following the database connection update. The load script uses 300 Flask clients in one synchronized burst without HTTP transport, TLS or browser overhead. CI runs tests on pushes and pull requests. A full target-server test and native browser acceptance checks are still required. Do not upload instance/, .venv/, passwords or test inbox links. Git ignores generated data. For a manual upload use the clean source archive, extracted first.

## Operations
server.py starts the HTTPS service, simulated authorization-code issuer and a one-minute maintenance loop. app.py enforces transactions, role checks, notifications and state changes. schema.sql is the initial schema. Keep instance/ outside source control. Set CIVIC_DATA to a private persistent directory to relocate it. Do not use the demo identity service on a public network.

maintenance.py creates one snapshot per UTC day while running, keeps about seven days of backups and removes stale personal fields and unreferenced photos. After stopping the app, restore to a new directory and point CIVIC_DATA to it before restarting. Verify records and photos before switching users over.

```sh
python maintenance.py instance/backups/YYYY-MM-DD restored
```

Review retention, rate limits, real identity integration, trusted TLS termination, off-host backups and monitoring before any real pilot. Leaflet 1.9.4 is bundled with its license in static/. Map attribution belongs to OpenStreetMap contributors.


## Jordan map
The initial view uses a bundled Jordan outline and major roads clipped from Natural Earth 1:10m admin-0 countries and roads (public domain, https://www.naturalearthdata.com/). At street zoom the browser requests OpenStreetMap tiles with the site origin. If the tile provider is unavailable, the overview still works. The browser and server check coordinates against the same generalized polygon in static/jordan.json. This is an approximate service area, not a survey boundary. Pre-existing reports outside Jordan stay in the database but are omitted from the public map.


## SLA demonstration
Admin and supervisor can warn crews and inspect waiting work. Open the isolated simulation from either role. Choose dispatcher mode or select a department and crew. These scenarios do not change real assignments.

| Clock | Warning | Deadline | First simulated breach |
|---|---|---|---|
| Dispatcher from submission | 24 min | 30 min | 30 min 1 s |
| High priority crew from assignment | 19 h 12 min | 24 h | 24 h 1 s |

Other crew deadlines are 72 and 168 hours. Acceptance does not reset the clock. Repeat the breach check to verify escalation is not duplicated.

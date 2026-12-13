# December 13 software verification

Local Windows regression run on the disposable checkout used Python 3.13, the installed project environment and synthetic camera streams. The suite includes temporary SQLite databases, a blocked writer, concurrent starts, malformed input, credential rotation, WebSocket tickets, PAD tensor comparison, stale evidence, media integrity and native worker reconnects. Run `python -m unittest discover -s tests -v`. There are 57 backend tests and 12 Node tests at this revision.

The production Vite build succeeded. Edge loaded an authenticated production console, received live WebSocket state and visited all eight pages at 1366×768 and 1920×1080. The check captured sixteen local screenshots and checked horizontal overflow and page errors. The fixture disabled both physical cameras. Extended interactive and hardware qualification remains pending.

The direct Python requirements scan with pip-audit returned zero known advisories for the pinned packages checked. npm audit returned zero advisories for the frontend lockfile. Ruff security rules flagged native cleanup exception handling, the manifest downloader, random intervals for the optical timing tool and Git execution in packaging. Reviewed uses respectively concern shutdown, verified release URLs and hashes, non-security test timing, and local Git with argument arrays. These scans have finite scope. Private runtime data was excluded.

Windows CI covers Python 3.11 and 3.13. The frontend job installs from the lockfile, tests and builds. The final verification message links the exact hosted run. The archive uses committed source and the bundled production UI. See SECURITY_AUDIT.md for findings and docs/PHYSICAL_ACCEPTANCE.md for device trials.

# Troubleshooting

| Symptom | Local action |
|---|---|
| Dashboard says disconnected | Run `./start.ps1`, then refresh `http://127.0.0.1:8000`. Check **System health**. |
| Camera stays reconnecting | Check the source in **Camera configuration**. Use a distinct webcam index or private-LAN `http://` MJPEG URL without a username/password. Apply configuration to restart local workers. |
| Face/hand/liveness unavailable | Run `./setup.ps1` again to fetch verified models, then restart. Hardware accuracy still requires the validation checklist. |
| Liveness times out | Confirm a fresh driver feed and face detection diagnostics. Start a new challenge; timeout with no face/frame is intentional. |
| PDF/JSON not available | End the session first, then reopen it from history. Reports are local and only downloaded to the current browser. |
| PostgreSQL sync unavailable | It is optional. Configure a protected local `DRIVE_SENTINEL_POSTGRES_DSN` and install optional `psycopg`; the DSN is never shown in the dashboard. |
| Port 8000 is occupied | Run `./stop.ps1`, then start again. |

Never copy `.runtime`, model caches, databases, reports, evidence, signing keys, or credentials into GitHub or a shared folder.

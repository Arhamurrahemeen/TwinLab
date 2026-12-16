# Cloudflare Tunnel — public URLs for TwinLab

The laptop's backend and dashboard are published through a Cloudflare Tunnel, so the
Android app and the browser reach them on any network, with no LAN IP and no open ports.

| Public URL | Local service | Started by |
| :--- | :--- | :--- |
| https://api.omnitex.app | `http://127.0.0.1:8000` (FastAPI) | `uvicorn main:app --host 0.0.0.0 --port 8000` |
| https://twinlab.omnitex.app | `http://127.0.0.1:4173` (Vite preview, proxies `/api` + `/ws` to :8000) | `npm run build` then `npm run preview` in `frontend/` |

The Android app uses `https://api.omnitex.app` by default. A URL saved in its Settings screen overrides it.

Tunnel ID `32be9869-f55f-469c-8c3d-eb7985c34f7b`. Config: `C:\Users\Arham\.cloudflared\config.yml`:

```yaml
tunnel: 32be9869-f55f-469c-8c3d-eb7985c34f7b
credentials-file: C:\Users\Arham\.cloudflared\32be9869-f55f-469c-8c3d-eb7985c34f7b.json

ingress:
  - hostname: api.omnitex.app
    service: http://127.0.0.1:8000
  - hostname: twinlab.omnitex.app
    service: http://127.0.0.1:4173
  - service: http_status:404
```

The credentials JSON and `cert.pem` are secrets. Never commit them.

---

## 1. Run it by hand

Start the stack first (see the root README: Docker, ingestion, simulator, backend). Then:

```powershell
# dashboard for twinlab.omnitex.app (skip if you only need the API)
cd frontend
npm run build
npm run preview          # serves on :4173

# tunnel, in its own terminal; leave it open
cloudflared tunnel run
```

Inside Claude Code's `!` prompt (bash, not PowerShell), run it in the background instead:

```bash
nohup "/c/Program Files (x86)/cloudflared/cloudflared.exe" tunnel run > ~/cloudflared.log 2>&1 &
```

It is up when the log shows four `Registered tunnel connection` lines. Then check:

```powershell
curl https://api.omnitex.app/health      # -> {"status":"ok"}
```

To stop it, close its terminal, or run `Stop-Process -Name cloudflared`.

---

## 2. Run it as a Windows service (starts on boot)

A service runs as `LocalSystem`, which **does not** read `C:\Users\Arham\.cloudflared\`. Its
config must live in the system profile. Run everything below in an **Administrator PowerShell**.

```powershell
# 1. Stop any hand-started tunnel so the two don't fight
Stop-Process -Name cloudflared -ErrorAction SilentlyContinue

# 2. Copy config + credentials into the system profile
$sys = "C:\Windows\System32\config\systemprofile\.cloudflared"
New-Item -ItemType Directory -Force $sys | Out-Null
Copy-Item "$env:USERPROFILE\.cloudflared\config.yml" $sys
Copy-Item "$env:USERPROFILE\.cloudflared\32be9869-f55f-469c-8c3d-eb7985c34f7b.json" $sys

# 3. Point credentials-file at the new location
(Get-Content "$sys\config.yml") `
  -replace 'C:\\Users\\Arham\\.cloudflared', $sys |
  Set-Content "$sys\config.yml" -Encoding utf8

# 4. Install + start the service
cloudflared service install
Start-Service cloudflared
Get-Service cloudflared            # Status should be Running, StartType Automatic
```

Check it from any network: `curl https://api.omnitex.app/health`.

**After you edit `config.yml`** (new hostname, port change), edit the **system-profile copy**,
then run `Restart-Service cloudflared`. The copy in your user folder is ignored by the service.

**Remove the service:**

```powershell
cloudflared service uninstall
```

**Logs:** Windows Event Viewer → *Windows Logs → Application*, source `cloudflared`.

> The service only keeps the **tunnel** up. The backend (`uvicorn`), Docker stack and
> `npm run preview` still have to be running, or the public URLs return 502.

---

## 3. What the errors mean

| You see | Meaning | Fix |
| :--- | :--- | :--- |
| **530 / error 1033** | No tunnel connector is online | Start `cloudflared` (section 1) or check `Get-Service cloudflared` |
| **502 Bad Gateway** | Tunnel is up, local service isn't | Start uvicorn on :8000 / `npm run preview` on :4173 |
| **404** | Hostname not in `ingress` | Add it to `config.yml`, restart the tunnel |
| `Blocked request. This host is not allowed` | Vite rejects the hostname | Add it to `allowedHosts` in `frontend/vite.config.js` |

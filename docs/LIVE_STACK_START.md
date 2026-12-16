# Live stack start (API 8035, UI 5175)

Use these commands for the live paper stack. No `PYTHONPATH` and no token
export is needed: the launcher now sets both itself.

## 1. API on 127.0.0.1:8035

From `novamarket/`:

```powershell
..\.venv\Scripts\python.exe .runtime\nvm-final\launcher.py
```

Git Bash:

```bash
../.venv/Scripts/python.exe .runtime/nvm-final/launcher.py
```

The launcher:

- adds `novamarket/src` to the import path, so the running code is this
  worktree, not the `novacontrol` copy installed in `.venv`;
- reads `.runtime/admin-token`, creates it if it is missing, and exports it as
  `NOVACONTROL_ADMIN_TOKEN` for this process;
- keeps the data directory at `.runtime/nvm-final/data`.

`create_app` reads `.env` after this point, but a real process value wins, so a
different `NOVACONTROL_ADMIN_TOKEN` in `.env` cannot override the token file.

## 2. Frontend on 127.0.0.1:5175

From `novamarket/web/`:

```powershell
$env:NOVAMARKET_API_ORIGIN = "http://127.0.0.1:8035"
node node_modules\vite\bin\vite.js --host 127.0.0.1 --port 5175 --strictPort
```

Git Bash:

```bash
NOVAMARKET_API_ORIGIN=http://127.0.0.1:8035 \
  node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5175 --strictPort
```

The Vite proxy reads the same `.runtime/admin-token` file. It injects the key
only into `POST /market/local-session`; the browser then holds the HttpOnly
session cookie.

Do not start the API with a plain `uvicorn` command. That path skips the token
export and can fall back to the `NOVACONTROL_ADMIN_TOKEN` value in `.env`, which
then does not match the file the proxy uses. Use the launcher above.

## 3. Verify

```bash
curl -s http://127.0.0.1:8035/health
curl -s -X POST -H "Accept: application/json" http://127.0.0.1:5175/market/local-session
```

Expected: `/health` returns `"status":"ok"`, and the exchange returns
`{"status":"ok","mode":"local-session","expires_in":3600}`.

A direct exchange with the token file must also succeed:

```bash
TOKEN="$(cat .runtime/admin-token)"
curl -s -o /dev/null -w "%{http_code}\n" -X POST \
  -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8035/market/local-session
```

Expected: `200`.

## 4. Stop

Stop the two processes you started (the Python launcher and the `node` Vite
process). Do not stop the separate autonomous host. If the API was started
through `start.ps1`, close its `NovaMarket API` and `NovaMarket Web` windows
instead.

## 5. Why the old start failed

| Symptom | Cause | Fix |
|---|---|---|
| `TypeError: create_app() got an unexpected keyword argument 'data_dir'` | `.venv` imports the older `novacontrol` copy from the NovaControl root | launcher adds `novamarket/src` first |
| `401` on `/market/local-session` after a manual restart | the API read `NOVACONTROL_ADMIN_TOKEN` from `.env`, while Vite injected `.runtime/admin-token` | launcher exports the token file, and `load_dotenv` does not override it |

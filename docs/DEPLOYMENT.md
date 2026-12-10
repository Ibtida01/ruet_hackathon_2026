# Deployment and final submission

## Required decisions before 22:00 Bangladesh time, December 10, 2026

1. Apply the four organizer Discord clarifications (implemented in this revision); confirm Participant Guidelines, if available. Use a fresh database before evaluation if replacing an old test deployment; do not erase active evaluation state. Do not modify after contest lock.
2. Select an always-on VM/hosting service with public HTTPS, stable internet to the compiler provider, enough API credits and rate limits for multiple simultaneous rule compilations. No verified provider or hosting account is available in this environment.
3. Run `python -m scripts.preflight` with actual credentials. It must not rely on fallback. Run official fixture via the live compiler too; cold compile requires a fresh server or session. Check time budget under real network conditions. If provider cannot pass, choose a tested faster model/provider or use local-only knowingly; do not assume a slower reasoning model is better under 8s.
4. Use a single worker and one replica. If using SQLite, mount a **durable** writable local disk/volume. Ephemeral container disk is not durable across replacement. Do not share SQLite between concurrent worker processes.

## Docker

```bash
docker build -t night-watch .
docker volume create nw-data
docker run -d --name night-watch --restart unless-stopped \
  -p 8000:8000 --env-file .env \
  -e NW_DB_PATH=/data/night-watch.sqlite \
  -v nw-data:/data night-watch
curl -fsS http://127.0.0.1:8000/health
```

Copy `.env.example` to `.env` and set actual values locally. Do not commit `.env`. For Docker named volume, ensure it is writable by UID 10001; the image creates `/data` owned by that user, but an existing volume may require ownership correction. For memory-only omit `NW_DB_PATH` or leave it empty. If the host expects a different port, set `PORT` and adjust the proxy/port mapping. Container build and clean installation remain unverified here; CI contains a Docker smoke job.

## VM without Docker

```bash
python -m pip install -r requirements.txt
export NW_COMPILER_MODE=provider_first
export NW_DB_PATH=/var/lib/night-watch/night-watch.sqlite
# Set NW_API_KEY, NW_MODEL, NW_API_BASE in service manager secret environment.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --timeout-keep-alive 10
```

Create writable journal directory first. Use the OS service manager or hosting restart policy, not an interactive terminal. Terminate HTTPS with your trusted reverse proxy. Set proxy/read/request timeouts comfortably above 8s (e.g., 15s) while the application itself aims to complete within 8s. Do not require custom auth, CAPTCHA or private network access for grader endpoints. Keep exactly one worker; no `--reload`, horizontal autoscaling, or multiple replicas. A plain reverse proxy is enough.

SQLite uses WAL and FULL synchronization; event, status, response and compiled AST are one row. Each commit completes before response publication. During recovery the engine replays stored ASTs and verifies original results. Start readiness for a very large journal and disk-full/corruption behavior are not proven. The state/cache grows through evaluation. Keep enough disk/RAM, do not truncate journal or cache, and avoid changing code/policy during evaluation. Recovery cannot guarantee no downtime, and in-flight requests are not persisted.

## Public endpoint gate

From a machine outside the host network, before lock:

```bash
curl -fsS https://YOUR-HOST/health
python -m scripts.replay_night --base https://YOUR-HOST
# Run only against your own service, not organizer infrastructure.
python -m scripts.load_test --base https://YOUR-HOST --rounds 1 --nights 3 --burst 30
```

Use a fresh deployment/journal for a cold practice run if one was already sent. Verify a new custom night as well. Record actual URL and final commit SHA. Run CI and inspect results; ensure the deployed image exactly matches the submission commit. Stop auto-deploy workflows before lock; the included CI tests only and does not deploy.

## Git and form

```bash
git init
git add .
git diff --cached --stat
python scripts/check_secrets.py
git commit -m "Implement Night Watch rule engine and ordered ledger"
git rev-parse HEAD
# Create your team repository through GitHub; add its actual remote, then push.
```

Repository must be public or shared with organizer GitHub account according to the supplied PS. The organizer account and form URL are not in the archive. Submit public HTTPS base URL, repository and explanation video before 22:00 BST December 10. Keep service available through 22:00 BST December 12. No commits/redeploys after lock. No submission or external deployment was performed here.

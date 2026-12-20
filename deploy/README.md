# Deploy

- `openmaic.example.yml` — provider and slot configuration. Copy to `OpenMAIC-main/openmaic.yml`.
- `.env.example` — environment variables. Copy to `OpenMAIC-main/.env.local`.
- `start-stack.sh` — starts PostgreSQL, shims, and OpenMAIC; verifies health; restarts unhealthy services.
- `backup.sh` — PostgreSQL dump + materials/config tar.
- `rotate-logs.sh` — compresses logs over 10 MB and keeps 7 generations.
- `openmaic-stack.service` — oneshot boot service.
- `openmaic-watchdog.service` — persistent 30-second self-healing loop.

Paths default to `$HOME/OpenMAIC-main`, `$HOME/study-stack/services`, and `$HOME/openmaic-stack/logs`. Override with `OPENMAIC_REPO`, `OPENMAIC_SHIMS`, and `OPENMAIC_LOGS`.

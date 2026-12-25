# Production deployment — PostgreSQL/PostGIS + FastAPI + automatic TLS

The repository now includes a production Compose topology using PostGIS, the FastAPI container, and Caddy for HTTPS. This prepares a self-hosted deployment; it does not create a cloud account, DNS record, or public deployment.

## Prerequisites

- A Linux host with Docker Engine and the Docker Compose v2 plugin.
- A domain name with public A/AAAA records pointing to the host.
- Inbound TCP 80 and 443, and UDP 443 if HTTP/3 is desired.
- A persistent disk for the PostgreSQL volume and Caddy certificate data.
- A valid operational contact for the National Weather Service user-agent.

## Required environment

Export these values in the deployment environment or place them in an untracked .env file beside the Compose file:

- DOMAIN: public hostname, without scheme or path.
- POSTGRES_PASSWORD: 64 hexadecimal characters. Generate with openssl rand -hex 32; hexadecimal avoids URL-encoding ambiguity in the SQLAlchemy connection URL.
- ADMIN_TOKEN: independent high-entropy administrator secret. Generate with openssl rand -hex 32.
- NWS_USER_AGENT: an identifying application name and monitored contact address.

Never commit production secrets. Restrict .env permissions to the deployment account and back up secrets separately from the database.

## Deploy and verify

    docker compose -f docker-compose.production.yml config --quiet
    docker compose -f docker-compose.production.yml up -d --build
    docker compose -f docker-compose.production.yml ps
    docker compose -f docker-compose.production.yml logs --tail=200 api database proxy

The API container runs Alembic migrations, performs the idempotent seed operation, then starts Uvicorn. Migration 0005 provisions PostGIS geography tables and GiST indexes and backfills existing beacon coordinates. Provider and beacon proximity endpoints use PostGIS ST_DWithin on PostgreSQL and a Haversine fallback on SQLite.

Check https://$DOMAIN/health for process health and https://$DOMAIN/ready for database readiness and seed counts. Confirm that the TLS certificate is issued and renewals are working before opening public access.

## Security and operations

- PostgreSQL is not published to the host; only the reverse proxy publishes ports.
- The API runs as the non-root icare user and a read-only root filesystem.
- The proxy adds HSTS, content-type, referrer, and frame headers.
- The admin token is mandatory in this topology. It is not stored in the repository.
- The PostGIS database volume must be backed up and restore-tested. A volume is persistence, not a backup.
- Use a firewall, unattended security updates, host monitoring, and tested off-host encrypted backups.
- Provision tenant credentials through the admin API after first boot. Reviewer tokens are shown once and only their SHA-256 hashes are stored.

## External provisioning still required

A repository cannot provision the user's DNS provider, cloud account, host, firewall, backups, monitoring, or production secrets without authorized account access. This configuration is deploy-ready when those operator-owned prerequisites are supplied; it is not evidence that a public production instance exists.

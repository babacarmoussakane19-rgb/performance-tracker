# Deployment

`docker-compose.yml` runs PostgreSQL, a one-off migration job, the API and nginx. Only nginx is
published. It serves the web app and forwards `/api`, so everything shares one origin and CORS stays
off.

## On a server

1. Copy `.env.example` to `.env`, and generate both secrets with the commands it contains.
2. Set `COOKIE_SECURE=true`.
3. Put a reverse proxy with HTTPS (Caddy, Traefik, a load balancer) in front of port 8080. With
   secure cookies, signing in does not work over plain HTTP.
4. Run `docker compose up --build --detach`.

To update, pull the new code and run step 4 again. The API only starts once migrations succeed.

## Operations

| Need | How |
|---|---|
| Is the process alive? | `GET /api/health/live` |
| Can it reach the database? | `GET /api/health/ready` |
| Back up | `docker compose exec -T db pg_dump -U tracker performance_tracker > backup.sql` |
| Run migrations by hand | `docker compose run --rm migrate` |
| Undo the last migration | `docker compose run --rm migrate alembic downgrade -1`, after a backup |
| Sign everyone out | Change `JWT_SECRET` and restart |

`POSTGRES_PASSWORD` is only read when the volume is first created. To change it later, also change it
inside PostgreSQL.

## Before opening it to many users

- **Rate limiting.** Failed sign-ins are throttled per address and email, in the memory of one
  process. Behind another proxy, nginx sees that proxy's address: configure `real_ip` in
  `frontend/nginx.conf`. With several API replicas, rate limit at the proxy instead. Registration is
  not throttled.
- **Email.** Addresses are not verified and passwords cannot be reset.
- **Backups.** None are scheduled.

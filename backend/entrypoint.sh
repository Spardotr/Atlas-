#!/bin/sh
# Backend start-up: apply pending migrations, then serve the API on $PORT.
# Migrations run here and not during the build because the database is unreachable while building.
set -eu

python migrations/migrate.py

# [::] accepts IPv4 and IPv6: Railway's private network (frontend → backend) may use IPv6.
# The access log omits query strings and client addresses: no OAuth codes or personal data in logs.
exec gunicorn wsgi:app \
    --bind "[::]:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --threads "${GUNICORN_THREADS:-4}" \
    --access-logfile - \
    --access-logformat '"%(m)s %(U)s" %(s)s %(b)s %(D)sus'

#!/bin/sh
set -e

echo "En attente de PostgreSQL (${DB_HOST}:${DB_PORT:-5432})..."
until pg_isready -h "$DB_HOST" -p "${DB_PORT:-5432}" -U "$DB_USER" -q; do
  sleep 1
done
echo "PostgreSQL prêt."

# Seul le service web migre/collecte le statique (RUN_MIGRATIONS=1, voir
# docker-compose.yml) — web et celery démarrent en parallèle au premier `up` ; si les
# deux lançaient migrate en même temps sur une base vierge, ce serait une course.
if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  python manage.py migrate --noinput
  python manage.py collectstatic --noinput
  # Idempotent (get_or_create) — sûr à rejouer à chaque démarrage de conteneur.
  python manage.py seed_groups
fi

exec "$@"

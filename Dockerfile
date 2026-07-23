# Image backend (Django/DRF + Celery) : servie derrière l'image nginx (docker/nginx/)
# qui construit et sert la SPA séparément. Cette image ne contient jamais node/npm.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# psycopg2-binary (requirements.txt) est un wheel autonome — pas besoin de libpq-dev/gcc.
# postgresql-client fournit pg_isready, utilisé par l'entrypoint pour attendre la base.
RUN apt-get update && apt-get install -y --no-install-recommends \
        postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Le build de la SPA est géré par l'image nginx (docker/nginx/Dockerfile) : ces
# dossiers n'ont rien à faire dans l'image Django, même s'ils traînent sur la machine
# de build (déjà gitignorés, mais pas forcément absents du contexte docker).
RUN rm -rf copro/frontend/node_modules copro/frontend/dist

RUN chmod +x docker/django/entrypoint.sh \
    && adduser --disabled-password --gecos "" appuser \
    && mkdir -p /app/staticfiles /app/media \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000
ENTRYPOINT ["docker/django/entrypoint.sh"]
CMD ["gunicorn", "as_dimapresta.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]

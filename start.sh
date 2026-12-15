#!/usr/bin/env bash
set -o errexit

python manage.py migrate --noinput
python manage.py ensure_admin
exec gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120

#!/bin/bash
set -e

echo "migrate.."
python manage.py migrate --noinput

echo "collectstatic.."
python manage.py collectstatic --noinput

echo "Starting GUNICORN.."
exec gunicorn weather_routing.wsgi:application \
     --bind 0.0.0.0:8000 \
     --workers 3 \
     --timeout 120

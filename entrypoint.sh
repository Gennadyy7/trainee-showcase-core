#!/bin/sh

echo "Applying migrations..."
python manage.py migrate --noinput || {
  echo "Migrations failed. Exiting..."
  exit 1
}

echo "Starting application..."
exec gunicorn --bind 0.0.0.0:8000 core.wsgi:application
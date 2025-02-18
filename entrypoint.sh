#!/bin/sh

until python manage.py check --database default; do
  echo "Waiting for database to start..."
  sleep 2
done

echo "Database is ready!"

echo "Applying migrations..."
python manage.py migrate --noinput || {
  echo "Migrations failed. Exiting..."
  exit 1
}

echo "Starting application..."
exec gunicorn --bind 0.0.0.0:8000 core.wsgi:application
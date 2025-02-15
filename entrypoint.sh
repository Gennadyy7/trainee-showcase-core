#!/bin/sh

until python manage.py check --database default; do
  echo "Waiting for database to start..."
  sleep 2
done

python manage.py migrate --noinput

exec "$@"
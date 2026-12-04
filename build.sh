#!/usr/bin/env bash
# Render build command: bash build.sh
# Installs packages, collects static files, applies migrations to the hosted
# (Supabase) database and makes sure the demo accounts and sample data exist.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py seed_demo

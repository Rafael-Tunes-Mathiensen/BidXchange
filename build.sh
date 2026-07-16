#!/usr/bin/env bash

# Etapas de build executadas pelo Render em cada deploy.
set -o errexit
set -o nounset
set -o pipefail

python -m pip install --upgrade pip
python -m pip install -r requirements/production.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py check --deploy

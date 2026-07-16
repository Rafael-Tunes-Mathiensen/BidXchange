#!/usr/bin/env bash

# Etapas de build executadas pelo Render em cada deploy.
set -o errexit
set -o nounset
set -o pipefail

python -m pip install --upgrade pip
python -m pip install -r requirements/production.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput

# Bootstrap opcional e temporario. As credenciais devem existir somente no
# ambiente do primeiro deploy e ser removidas assim que o usuario for criado.
if [[ "${DJANGO_BOOTSTRAP_SUPERUSER:-false}" == "true" ]]; then
    python manage.py ensure_superuser
fi

python manage.py check --deploy

# Desenvolvimento

Este template usa Python 3.12, 3.13 ou 3.14 e Django 6.0.7.

## Primeiro uso no Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements/development.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

O servidor de desenvolvimento estará em `http://127.0.0.1:8000/`. O comando
`runserver` é exclusivamente local.

## Validação

```powershell
python manage.py check
python manage.py test
ruff check .
ruff format --check .
```

## Produção

Use `config.settings.production`, defina todas as variáveis obrigatórias e
execute o checklist antes da implantação:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.production"
$env:DJANGO_SECRET_KEY = "valor-do-gerenciador-de-segredos"
$env:DJANGO_ALLOWED_HOSTS = "example.com,www.example.com"
python manage.py check --deploy
```

Em sistemas POSIX, instale `requirements/production.txt` e execute a aplicação
com um servidor WSGI de produção, por exemplo:

```text
gunicorn config.wsgi:application
```

TLS, limites de corpo para uploads e restrições de rede para `/admin/` devem
ser configurados também no proxy/rede. Antes de aumentar HSTS, valide toda a
cadeia HTTPS. Nunca versione `.env`, chaves, senhas ou tokens.

## Organização

- `config/settings/`: configurações compartilhadas e por ambiente.
- `apps/accounts/`: usuário próprio extensível, definido antes do primeiro
  migration e com UUID.
- `apps/core/`: páginas institucionais e verificações básicas.
- `apps/`: demais aplicações de domínio independentes.
- `templates/`: base e componentes globais; templates específicos mantêm o
  namespace do app.
- `static/`: CSS e JavaScript próprios.
- `assets/images/`: imagens originais preservadas e servidas como estáticos.
- `staticfiles/`: saída de `collectstatic`, ignorada pelo Git.
- `media/`: uploads de usuários, separados dos estáticos e ignorados pelo Git.

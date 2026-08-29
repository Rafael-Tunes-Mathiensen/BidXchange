# Desenvolvimento

O BidXchange usa Python 3.12, 3.13 ou 3.14, Django 6.0.7 e PostgreSQL 18 em
todos os ambientes. O PostgreSQL local e executado em um conteiner para que o
esquema testado durante o desenvolvimento seja equivalente ao de producao.

## Primeiro uso no Windows (PowerShell)

```powershell
docker compose up -d --wait database
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements/development.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Fluxo de branches

- `develop` e a branch de desenvolvimento: todo trabalho cotidiano deve ser
  criado, testado e enviado para ela.
- `main` representa uma versao oficial. Atualize-a somente por uma pull request
  aprovada de `develop`.

Para iniciar o trabalho em uma maquina que acabou de clonar o repositorio:

```powershell
git switch develop
git pull --ff-only
```

Quando uma versao estiver pronta, abra uma pull request de `develop` para
`main`. Não envie commits diretamente para `main`.

O servidor de desenvolvimento estara em `http://127.0.0.1:8000/`. O comando
`runserver` e exclusivamente local.

## Banco de dados

`compose.yaml` cria o banco `bidxchange`, o usuário de aplicação `bidxchange` e
o Redis usado para distribuir eventos WebSocket.
As credenciais sao exclusivas para desenvolvimento local e correspondem a
`DATABASE_URL` de `.env.example`.

As migrations do Django sao a fonte oficial do esquema:

```powershell
python manage.py makemigrations
python manage.py migrate
python manage.py showmigrations
```

Para interromper o PostgreSQL sem apagar os dados:

```powershell
docker compose stop database redis
```

`docker compose down --volumes` apaga definitivamente o banco local e so deve
ser usado quando for necessario recria-lo do zero.

## Validação

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
ruff check .
ruff format --check .
```

Os testes também usam PostgreSQL. O usuário do contêiner possui permissão para
criar e remover o banco temporario de testes.

## Producao

Use `config.settings` com `DJANGO_ENV=production`, defina todas as variaveis obrigatorias e
execute o checklist antes da implantacao:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings"
$env:DJANGO_ENV = "production"
$env:DJANGO_SECRET_KEY = "valor-do-gerenciador-de-segredos"
$env:DJANGO_ALLOWED_HOSTS = "example.com,www.example.com"
$env:DJANGO_CSRF_TRUSTED_ORIGINS = "https://example.com,https://www.example.com"
$env:DATABASE_URL = "postgresql://usuario:senha@host:5432/banco?sslmode=require"
$env:EMAIL_HOST_USER = "app.bidxchange@gmail.com"
$env:EMAIL_HOST_PASSWORD = "senha-de-app-do-gmail"
$env:DEFAULT_FROM_EMAIL = "BidXchange <app.bidxchange@gmail.com>"
$env:ENABLE_REALTIME = "false"
python manage.py check --deploy
python manage.py collectstatic --noinput
python manage.py migrate --noinput
```

Na Vercel, instale `requirements/production.txt` por meio do `requirements.txt`
na raiz e siga [VERCEL_DEPLOY.md](VERCEL_DEPLOY.md). A Vercel executa este
projeto por WSGI; por isso, atualizações via WebSocket ficam desativadas na
produção. Nunca versione `.env`, URLs privadas, chaves, senhas ou tokens.

Em desenvolvimento, os e-mails sao exibidos no console. Em producao, eles sao
enviados pelo SMTP do Gmail com TLS na porta 587. Use a conta
`app.bidxchange@gmail.com` e gere uma senha de app no Google; a senha normal da
conta não funciona e a senha de app nunca deve ser versionada.

## Organização

- `config/settings.py`: configuração única orientada por variáveis de ambiente.
- `accounts/`: páginas públicas, autenticação, usuários e organizações.
- `bidxchange/`: todo o domínio e as páginas disponíveis após o login.
- `accounts/static/{css,js,images}/`: assets públicos e compartilhados.
- `bidxchange/static/{css,js}/`: assets do produto autenticado.
- `templates/accounts/`: templates públicos e de autenticação.
- `templates/bidxchange/`: templates do produto autenticado.
- `staticfiles/`: saida de `collectstatic`, ignorada pelo Git.
- `media/`: uploads de usuários; exige armazenamento externo em produção.

O Django encontra automaticamente os estáticos dentro dos dois apps instalados.
Um único `python manage.py collectstatic` reúne essas fontes em `staticfiles/`;
nunca edite `staticfiles/` diretamente.

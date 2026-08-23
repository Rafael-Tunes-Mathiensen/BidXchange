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
`main`. Nao envie commits diretamente para `main`.

O servidor de desenvolvimento estara em `http://127.0.0.1:8000/`. O comando
`runserver` e exclusivamente local.

## Banco de dados

`compose.yaml` cria o banco `bidxchange` e o usuario de aplicacao `bidxchange`.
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
docker compose stop database
```

`docker compose down --volumes` apaga definitivamente o banco local e so deve
ser usado quando for necessario recria-lo do zero.

## Validacao

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
ruff check .
ruff format --check .
```

Os testes tambem usam PostgreSQL. O usuario do conteiner possui permissao para
criar e remover o banco temporario de testes.

## Producao

Use `config.settings.production`, defina todas as variaveis obrigatorias e
execute o checklist antes da implantacao:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.production"
$env:DJANGO_SECRET_KEY = "valor-do-gerenciador-de-segredos"
$env:DJANGO_ALLOWED_HOSTS = "example.com,www.example.com"
$env:DATABASE_URL = "postgresql://usuario:senha@host:5432/banco"
$env:RESEND_API_KEY = "chave-com-permissao-somente-de-envio"
$env:DEFAULT_FROM_EMAIL = "BidXchange <nao-responda@dominio-verificado.com>"
python manage.py check --deploy
python manage.py collectstatic --noinput
python manage.py migrate --noinput
```

Em sistemas POSIX, instale `requirements/production.txt` e execute a aplicacao
com Gunicorn:

```text
gunicorn config.wsgi:application
```

TLS, limites de corpo para uploads e restricoes de rede para `/admin/` devem
ser configurados tambem no proxy. Nunca versione `.env`, URLs privadas, chaves,
senhas ou tokens.

Em desenvolvimento, os e-mails sao exibidos no console. Em producao, eles sao
enviados pela API HTTPS do Resend; o domínio do remetente deve estar verificado
e a chave deve possuir somente permissao de envio.

## Organizacao

- `config/settings/`: configuracoes compartilhadas e por ambiente.
- `apps/accounts/`: usuarios, organizacoes e niveis de permissao.
- `apps/quotes/`: categorias, cotacoes, favoritos e votacoes internas.
- `apps/proposals/`: propostas versionadas e avaliacoes.
- `apps/chat/`: conversas vinculadas a propostas selecionadas.
- `apps/core/`: visão geral, notificações, suporte, auditoria e páginas públicas.
- `apps/<app>/templates/<app>/`: templates pertencentes a cada domínio.
- `apps/<app>/static/<app>/`: CSS e JavaScript namespaced de cada domínio.
- `templates/`: layouts e componentes realmente compartilhados.
- `static/css/global.css`: paleta, fundação visual e componentes compartilhados.
- `static/images/`: identidade visual compartilhada.
- `staticfiles/`: saida de `collectstatic`, ignorada pelo Git.
- `media/`: uploads de usuarios; exige armazenamento externo em producao.

O Django encontra automaticamente os estáticos dentro dos apps instalados. Um
único `python manage.py collectstatic` reúne essas fontes e o diretório global em
`staticfiles/`; nunca edite `staticfiles/` diretamente.

# Arquitetura Django

O BidXchange usa Django 6 server-rendered e possui somente dois apps de projeto,
ambos na raiz do repositório:

- `accounts`: experiência pública e pré-login, autenticação, cadastro, usuário e
  organizações;
- `bidxchange`: todo o ambiente após o login, incluindo perfil, equipe,
  cotações, propostas, conversas, notificações, suporte e auditoria.

`config/` contém apenas a configuração do site (`settings.py`, `urls.py`,
`asgi.py` e `wsgi.py`). Recursos do domínio autenticado são módulos internos de
`bidxchange`, não apps Django adicionais.

## Estrutura

```text
accounts/
├── migrations/
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── tests/
├── models.py
├── urls.py
└── views.py
bidxchange/
├── forms/
├── migrations/
├── models/
├── policies/
├── selectors/
├── services/
├── static/
│   ├── css/
│   └── js/
├── tests/
└── views/
config/
└── settings.py
templates/
├── accounts/
└── bidxchange/
```

Templates são fontes do projeto e ficam somente na pasta `templates/` raiz,
separados pelo app proprietário. Estáticos são fontes dos apps e ficam somente
em `accounts/static/` ou `bidxchange/static/`, com `css/`, `js/` e, quando
necessário, `images/`. `staticfiles/` é saída gerada por `collectstatic` e nunca
deve ser editada manualmente.

## Responsabilidades

- `models/`: persistência, restrições e invariantes locais;
- `forms/`: validação dos formulários server-rendered;
- `policies/`: autorização de domínio;
- `selectors/`: consultas complexas e reutilizáveis;
- `services/`: workflows transacionais e efeitos colaterais;
- `views/`: adaptação HTTP e seleção da resposta.

## Banco e migrations

O app `accounts` preserva seu rótulo e histórico. Os antigos apps de produto
foram consolidados na migration inicial de `bidxchange`, mantendo os nomes
físicos das tabelas (`quotes_*`, `proposals_*`, `chat_*` e `core_*`).

- banco novo: execute `python manage.py migrate`;
- banco criado pela arquitetura antiga: no primeiro deploy desta mudança,
  execute `python manage.py migrate --fake-initial --noinput`.

O `--fake-initial` reconhece as tabelas preservadas e registra a nova migration
sem recriá-las. Faça backup antes de qualquer migration em produção.

## Validação

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py collectstatic --dry-run --noinput
ruff check .
ruff format --check .
```

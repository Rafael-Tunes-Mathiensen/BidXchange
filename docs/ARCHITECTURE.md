# Arquitetura Django

O BidXchange é uma aplicação Django 6 server-rendered organizada em cinco apps
instalados. Os limites seguem capacidades de negócio e preservam os rótulos e o
histórico de migrations dos domínios persistidos.

## Apps instalados

- `accounts`: usuário, organização, associação ativa, autenticação e equipe.
- `quotes`: categorias, cotações, favoritos e votações internas.
- `proposals`: propostas versionadas, escolha da vencedora e avaliações.
- `chat`: conversa privada e mensagens da negociação selecionada.
- `core`: visão geral, notificações, suporte, auditoria e páginas públicas.

O antigo app `dashboard` não representava um domínio independente. A visão geral
foi incorporada ao `core`, mantendo o namespace público `dashboard:`. A pasta de
migrations histórica permanece no repositório para não reescrever o histórico.

## Responsabilidades dos módulos

- `models.py`: persistência, restrições e invariantes locais.
- `forms.py`: entrada e validação dos formulários server-rendered.
- `policies.py`: decisões de autorização do domínio.
- `selectors.py`: consultas complexas e reutilizáveis.
- `services.py` ou `services/`: workflows com múltiplas escritas, transações,
  auditoria ou notificações.
- `views.py`: adaptação HTTP, mensagens e seleção da resposta.
- `apps/workspace.py`: contexto visual compartilhado do ambiente autenticado;
  não é um app Django.

Os serviços recebem objetos e valores do domínio, não o estado global da sessão.
Views continuam responsáveis por obter a associação ativa e transformar falhas
de domínio em respostas HTTP.

## Templates e arquivos estáticos

Cada app mantém fontes próprias em:

```text
apps/<app>/templates/<app>/
apps/<app>/static/<app>/css/
apps/<app>/static/<app>/js/
```

`templates/` contém somente layouts, parciais e páginas de erro compartilhadas.
`static/css/global.css` contém tokens, paleta e componentes usados por mais de um
app; `static/images/` contém a identidade visual compartilhada.

`STATIC_ROOT` aponta para `staticfiles/`, que é saída gerada. Um único comando
coleta as fontes globais e as fontes namespaced dos apps:

```powershell
python manage.py collectstatic --noinput
```

Nunca edite ou versione arquivos dentro de `staticfiles/`.

## Alterações de banco

Migrations são a fonte oficial do esquema. A remoção do campo redundante
`User.account_type` mantém `Organization.kind`, `OrganizationMembership.role`,
`is_staff` e `is_superuser` como fontes de verdade. A migration de limpeza do
dashboard remove somente a tabela de relatórios gerados que não participava de
nenhum fluxo da aplicação.

Antes de integrar mudanças, execute:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py collectstatic --dry-run --noinput
ruff check .
ruff format --check .
```

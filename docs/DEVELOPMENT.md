# Desenvolvimento

O BidXchange usa Python 3.12, 3.13 ou 3.14 e Django 6.1.1. O desenvolvimento
local e o CI usam PostgreSQL 18; a produção exige um PostgreSQL compatível e
aplica o mesmo esquema por meio das migrations. O frontend é validado com
Node.js 24 e usa npm para compilar a distribuição local de Bootstrap 5.3.8; as
versões das dependências estão fixadas em `package-lock.json`.

## Primeiro uso no Windows (PowerShell)

```powershell
docker compose up -d --wait database
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements/development.txt
npm ci
npm run build:ui
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Fluxo de branches

- `develop` é a branch de desenvolvimento: todo trabalho cotidiano deve ser
  criado, testado e enviado para ela.
- `main` representa uma versão oficial. Atualize-a somente por uma pull request
  aprovada de `develop`.

Para iniciar o trabalho em uma máquina que acabou de clonar o repositório:

```powershell
git switch develop
git pull --ff-only
```

Quando uma versão estiver pronta, abra uma pull request de `develop` para
`main`. Não envie commits diretamente para `main`.

O servidor de desenvolvimento estará em `http://127.0.0.1:8000/`. O comando
`runserver` é exclusivamente local.

## Frontend e Bootstrap

O tema mantém a identidade editorial: carvão, papel mineral, Azul Decisão,
títulos serifados e quinas retas. `frontend/ui/_tokens.scss` concentra a paleta
que alimenta o Bootstrap e as variáveis consumidas pelo CSS do projeto.
`frontend/ui/bootstrap.scss` seleciona os componentes e configura o tema;
`frontend/ui/bootstrap.js` inclui somente os plugins Alert e Offcanvas.

Ao alterar tokens, componentes, classes em templates ou classes geradas pelo
JavaScript, atualize a distribuição local:

```powershell
npm ci
npm run build:ui
npm run check:ui
npm run lint:styles
npm run test:ui
```

O build usa Sass para CSS, esbuild para JavaScript e PurgeCSS para retirar
seletores Bootstrap não utilizados. A revisão de segurança e a mitigação do
alerta residual de `braces` estão em [dependências frontend](FRONTEND_DEPENDENCIES.md).
A leitura de templates, widgets e scripts,
com uma lista explícita de estados dinâmicos preservados, determina o CSS final.
Se um novo estado ou nome de classe for montado dinamicamente, confira sua
presença na distribuição e ajuste a configuração em `frontend/build.mjs` quando
necessário. O CSS próprio não passa por essa remoção.

Os arquivos compilados e a licença ficam versionados em
`static/ui/vendor/bootstrap/`. Edite as fontes e execute o build; não altere os
arquivos minificados manualmente. `npm run check:ui` recompila em memória e falha
se o conteúdo versionado estiver desatualizado. O CI executa essa conferência,
Stylelint, a validação de sintaxe JavaScript e `npm run test:ui` em um job de
frontend. A suíte DOM usa jsdom 30.0.1, fixado no mesmo `package-lock.json` das
demais dependências. Os jobs específicos de notificações, regiões em tempo real
e assistente de cotação também usam `npm ci` e executam seus testes direcionados,
sem instalações temporárias ou `NODE_PATH`.

Use `btn`, `form-control`, `form-select`, `form-check`, `table`, `badge`,
`alert`, `row`, `col-*` e utilitários de espaço/alinhamento antes de criar novas
primitivas. Em templates Django, carregue `ui_forms` e renderize campos com
`{{ field|bootstrap_field }}` para preservar atributos e marcar erros por tipo
de widget. Ajuda e erros precisam de IDs relacionados ao `aria-describedby`
do campo, inclusive quando o JavaScript está desativado.

Bootstrap e os demais recursos são servidos pela própria aplicação, sem CDN.
Preserve a política CSP com scripts locais, estilos externos e comportamento
progressivo: formulários e navegação devem continuar utilizáveis se o bundle
não carregar. E-mails transacionais mantêm seu HTML e CSS inline próprios para
compatibilidade com clientes de e-mail.

A verificação visual deve cobrir desktop (1440 × 900), mobile (390 × 844),
foco por teclado, menu aberto/fechado e estados de formulário com erro e envio.

## Banco de dados

`compose.yaml` cria o banco `bidxchange`, o usuário de aplicação `bidxchange` e
também oferece um contêiner Redis para diagnósticos isolados. O realtime fica
desativado em desenvolvimento (`ENABLE_REALTIME=false`), portanto o fluxo local
normal inicia somente o PostgreSQL. As credenciais são exclusivas para
desenvolvimento local e correspondem a `DATABASE_URL` de `.env.example`.

As migrations do Django são a fonte oficial do esquema:

```powershell
python manage.py makemigrations
python manage.py migrate
python manage.py showmigrations
```

Para interromper o PostgreSQL sem apagar os dados:

```powershell
docker compose stop database
```

`docker compose down --volumes` apaga definitivamente o banco local e só deve
ser usado quando for necessário recriá-lo do zero.

## Validação

O [harness do repositório](../.agents/README.md) reúne os mesmos checks usados
no CI e é a fonte oficial do workflow, sem depender de skills pessoais.
`AGENTS.md` é a entrada para agentes; o [workflow](../.agents/workflow.md)
organiza o processo e `.agents/context/` indica quais fontes consultar conforme
a área afetada.

```powershell
python .agents/check.py doctor
python .agents/check.py quick
python .agents/check.py full
```

Para trabalho localizado, execute antes o teste Django ou JS diretamente
relacionado. Os perfis `frontend` e `backend` podem ser executados separadamente;
ambos rodam no CI, seguido do check agregado `harness/required`. `full` inclui
Ruff, Django checks, migrations pendentes, `collectstatic` em dry-run,
`npm run check:ui`, Stylelint, sintaxe JavaScript e as duas suítes de testes.

Os testes também usam PostgreSQL. O usuário do contêiner possui permissão para
criar e remover o banco temporário de testes.

## Produção

Use `config.settings` com `DJANGO_ENV=production`, defina todas as variáveis obrigatórias e
execute o checklist antes da implantação:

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
$env:ENABLE_REALTIME = "true"
$env:REDIS_URL = "rediss://usuario:senha@host-redis:6380/0"
python manage.py check --deploy
python manage.py collectstatic --noinput
# Somente para este processo, use a conexão direta do mesmo banco, sem pooler.
$env:DATABASE_URL = "postgresql://usuario:senha@host-direto:5432/banco?sslmode=require"
python manage.py migrate_release
```

Na Vercel, as dependências de produção estão repetidas no `requirements.txt` da
raiz porque o runtime não processa inclusões `-r` nesse arquivo. Siga
[VERCEL_DEPLOY.md](VERCEL_DEPLOY.md) e confirme que o deployment de produção
expõe `config.asgi.application`; o entrypoint WSGI não atende WebSocket. Nunca
versione `.env`, URLs privadas, chaves, senhas ou tokens.

Em desenvolvimento, os e-mails são exibidos no console. Em produção, eles são
enviados pelo SMTP do Gmail com TLS na porta 587. Use a conta
`app.bidxchange@gmail.com` e gere uma senha de app no Google; a senha normal da
conta não funciona e a senha de app nunca deve ser versionada.

### Operações administrativas

Os limites de login e recuperação de senha são armazenados no PostgreSQL, na
tabela `accounts_authenticationratelimit`, compartilhada por todos os processos.
Aplique a migration `accounts.0013_authenticationratelimit` antes de servir a nova
versão. Não é necessário configurar Redis ou alterar `CACHES` para esses limites.

Cada tentativa reserva uma vaga sob bloqueio de linha em transação. A janela
fixa começa na primeira tentativa e dura `LOGIN_RATE_WINDOW` ou
`PASSWORD_RESET_RATE_WINDOW` segundos; tentativas seguintes não prolongam a
expiração. Login considera e-mail normalizado e endereço de origem; recuperação
considera o e-mail normalizado, sem armazená-lo em texto nos contadores. Login
bem-sucedido limpa sua janela. Limite ou janela zero bloqueia as tentativas.

Se a persistência falhar, login é bloqueado e recuperação mantém a resposta
neutra sem enviar e-mail. A falha é registrada sem identidade ou detalhes de
conexão. Não há fallback para contadores locais. Reiniciar workers não apaga
contadores; todas as instâncias devem apontar para o mesmo banco. Configure
também limites de tráfego no proxy da implantação quando disponíveis; não
confie em `X-Forwarded-For` fornecido diretamente pelo cliente.

Para remover registros expirados, execute periodicamente no ambiente operacional
autorizado `python manage.py clear_expired_authentication_limits`. A expiração
lógica funciona mesmo antes dessa limpeza; janelas ativas são preservadas.

O Django Admin permanece instalado para os registros internos dos modelos, mas
não possui rota HTTP no URLconf do projeto. Contas com `is_staff=True` usam os
relatórios e os fluxos autorizados do próprio workspace; o endereço `/admin/`
responde com 404 em todos os ambientes e para qualquer sessão.

Tarefas operacionais de banco, usuários e deploy devem ser executadas com comandos
de gestão versionados e revisáveis, como `migrate_release`, `check_release_data` e
`ensure_superuser`, somente em um ambiente restrito com as credenciais corretas.
Uma manutenção recorrente que ainda não tenha comando próprio deve ganhar um
`management command` dedicado com validação e testes. Uso excepcional de
`manage.py shell` exige backup, registro da demanda e revisão prévia da operação;
ele nunca deve ser exposto como substituto web do Admin.

Para preparar uma limpeza integral dos dados operacionais de produção, primeiro
pause os processos que gravam dados e os deployments que possam reabri-los. A
trava de release não impede gravações da aplicação. Em seguida, execute
`python manage.py clear_production_data` sem `--execute`. O comando usa a conexão
direta `DATABASE_MIGRATION_URL` como origem do alvo e exibe banco, host e porta,
que devem estar explícitos e usar TLS, além da contagem por modelo, sem gravar.
Confira no provedor que esse endpoint
direto é o banco de Production. Após conferir a prévia, repita com
`--execute --confirm-target <banco@host:porta> --writes-paused`. O comando
exige `DJANGO_ENV=production`, PostgreSQL, confirmação exata do alvo, confirmação
de que as gravações estão pausadas e a trava usada pelas releases; as exclusões
são atômicas. Ele apaga contas, organizações, vínculos e demais registros de
negócio, sessões e logs administrativos. Mantém o catálogo de categorias, usado
como configuração inicial do produto, e os metadados internos do Django
(permissões e histórico de migrations). Não use em desenvolvimento ou staging.

O comando `python manage.py delete_expired_pending_accounts` remove cadastros
sem confirmação de e-mail após três dias, junto com a organização criada no
cadastro quando ela não possui outros vínculos ou dados operacionais. Em
produção, a Vercel o aciona diariamente pelo endpoint protegido por `CRON_SECRET`.

Os e-mails transacionais (cadastro, recuperação de senha, convites e avisos de
equipe) são gravados em `EmailOutbox` na mesma transação da operação e enviados
após o commit, com `EMAIL_TIMEOUT` finito. Falhas de SMTP não desfazem a
operação: a mensagem fica pendente e é reenviada com recuo exponencial por
`python manage.py send_pending_emails` ou pelo endpoint
`/api/cron/send-pending-emails/` (mesmo `CRON_SECRET`). A entrega é pelo menos
uma vez; as retentativas reutilizam o `Message-ID`. Agende esse comando ou
endpoint em intervalo curto no ambiente de produção.

## Organização

- `config/settings.py`: configuração única orientada por variáveis de ambiente.
- `accounts/`: páginas públicas, autenticação, usuários e organizações.
- `bidxchange/`: todo o domínio e as páginas disponíveis após o login.
- `frontend/`: fontes e configuração da distribuição Bootstrap.
- `static/ui/{css,js}/`: estilos e interações compartilhados.
- `static/ui/vendor/bootstrap/`: distribuição Bootstrap local e licença.
- `accounts/static/accounts/{css,js,images,vendor}/`: recursos públicos e de autenticação.
- `bidxchange/static/bidxchange/{css,js,images}/`: recursos do produto autenticado.
- `templates/accounts/`: templates públicos e de autenticação.
- `templates/bidxchange/`: templates do produto autenticado.
- `staticfiles/`: saída de `collectstatic`, ignorada pelo Git.
- `media/`: uploads de usuários; exige armazenamento externo em produção.

O Django encontra automaticamente os estáticos dentro dos dois apps instalados
e inclui `static/` pela configuração `STATICFILES_DIRS`. Referências em
`{% static %}` usam os prefixos `ui/`, `accounts/` e `bidxchange/`, sem
parâmetros manuais de versão.
Um único `python manage.py collectstatic` reúne essas fontes em `staticfiles/`;
nunca edite `staticfiles/` diretamente.

# Implantação na Vercel

O BidXchange é publicado na **Vercel** com o runtime Python. O
`pyproject.toml` fixa o entrypoint `config.asgi:application` para HTTP e
WebSocket; `config.wsgi.application` permanece disponível fora desse deploy.
O build executa `collectstatic`, e o deployment serve os arquivos gerados com
WhiteNoise por trás da infraestrutura da Vercel. Não use
`startup.txt`, Docker ou configurações de outro provedor para a produção.

O `requirements.txt` da raiz deve incluir `channels-redis`, usado pelo channel
layer quando `ENABLE_REALTIME=true`. Sem essa dependência, a publicação de
eventos após o commit pode retornar HTTP 500 mesmo depois de salvar a cotação.
O `pyproject.toml` também declara as dependências de produção para o resolvedor
`uv` da Vercel; mantenha suas versões iguais às de `requirements.txt`.

## 1. Banco de dados

No projeto da Vercel, abra **Storage** e conecte um PostgreSQL pelo Marketplace
(por exemplo, Neon). Configure `DATABASE_URL` para o **endpoint de pooling
transacional** do ambiente. A URL precisa usar TLS com `sslmode=require` (ou
mais restritivo). `dj-database-url` interpreta a URL, mas não cria um pooler.
Confirme no painel do provedor o modo do pooler e o limite de conexões; o nome
do host ou a porta, isoladamente, não comprovam que o endpoint é pooled.

No runtime ASGI, `CONN_MAX_AGE=0` fecha a conexão do Django ao fim de cada
requisição; `DISABLE_SERVER_SIDE_CURSORS=True` evita cursores incompatíveis com
pooling transacional. Dimensione o pool do provedor para a concorrência das
Functions, outros clientes e a reserva administrativa. Verifique conexões
ativas, esperas, recusas e erros sob carga em Preview antes de publicar.

Se o provedor exigir conexão direta para DDL/migrations, configure
`DATABASE_MIGRATION_URL` com o endpoint direto e TLS no mesmo ambiente. O build
usa essa URL para `check_release_data`, `migrate` e `collectstatic`; o runtime
continua usando `DATABASE_URL`. Se a variável estiver ausente, o build usa
`DATABASE_URL`. Confirme com o provedor se migrations são permitidas nesse
endpoint antes de depender desse fallback. Não registre nem imprima as URLs.

## 2. Variáveis de ambiente

Em **Settings > Environment Variables**, configure credenciais e banco distintos
para **Production** e **Preview**. Marque os valores secretos como *Sensitive*;
eles ficam criptografados e não podem ser lidos novamente no painel.

```text
DJANGO_SECRET_KEY=<chave-aleatoria-longa-e-exclusiva>                 # Sensitive
DJANGO_ALLOWED_HOSTS=<nome-do-projeto>.vercel.app
DJANGO_CSRF_TRUSTED_ORIGINS=https://<nome-do-projeto>.vercel.app
DATABASE_URL=<url-do-postgresql-com-sslmode-require>                  # Sensitive
DATABASE_MIGRATION_URL=<url-direta-com-sslmode-require>               # Sensitive, se necessária
EMAIL_HOST_USER=app.bidxchange@gmail.com
EMAIL_HOST_PASSWORD=<senha-de-app-do-gmail>                           # Sensitive
DEFAULT_FROM_EMAIL=BidXchange <app.bidxchange@gmail.com>
CRON_SECRET=<segredo-aleatorio-de-pelo-menos-16-caracteres>           # Sensitive
DJANGO_TRUST_X_FORWARDED_PROTO=true
```

Acrescente os valores específicos de cada ambiente:

```text
# Preview
DJANGO_ENV=preview
ENABLE_REALTIME=false

# Production
DJANGO_ENV=production
ENABLE_REALTIME=true
REDIS_URL=<url-do-redis-com-rediss>                                   # Sensitive
```

`DJANGO_ENV` deve corresponder ao `VERCEL_ENV` definido automaticamente pela
plataforma. A aplicação interrompe a inicialização quando o valor estiver
ausente, for desconhecido ou divergir de `VERCEL_ENV`, impedindo que um
deployment use `DEBUG` ou a chave local. Ela também rejeita realtime em Preview
e rejeita a produção com realtime quando `REDIS_URL` estiver ausente ou não usar
`rediss://`.

Nos deployments de Preview, tanto o host único do deployment quanto o alias
estável da branch são adicionados automaticamente a partir das variáveis de
sistema `VERCEL_URL` e `VERCEL_BRANCH_URL`. Os valores explícitos de host e
origem continuam obrigatórios e devem conter a URL estável da branch `develop`.

Não crie variáveis com prefixo `NEXT_PUBLIC_` nem salve esses valores em
`vercel.json`, no Git ou em arquivos `.env` versionados. `EMAIL_HOST_PASSWORD`,
`DJANGO_SECRET_KEY`, `DATABASE_URL` e `DATABASE_MIGRATION_URL` são credenciais e
jamais devem ser expostas em capturas de tela, logs ou código.

## 3. Importar e publicar

1. Em **Add New > Project**, importe `Rafael-Tunes-Mathiensen/BidXchange` do
   GitHub e selecione a branch `main` como Production Branch.
2. Confirme que o runtime usa `config.asgi:application` em Production e Preview,
   conforme o entrypoint explícito em `pyproject.toml`. Uma seleção de WSGI não
   habilita o endpoint WebSocket. O `vercel.json` define o *Build Command*:
   as migrations rodam em Production e Preview, enquanto a coleta de arquivos
   estáticos roda em todos os ambientes. O comando `check_release_data`
   permanece exclusivo de Production. Não sobrescreva esse comando no painel.

3. Salve as variáveis, faça o primeiro deploy e valide
   `https://<nome-do-projeto>.vercel.app/health/`.

4. Em Preview, valide também um arquivo em `/static/`, uma inicialização a frio,
   requisições concorrentes com acesso ao banco, o limite de conexões do pooler
   e a execução das migrations pelo endpoint escolhido. Repita as verificações
   críticas em Production sem expor URLs ou credenciais nos registros.

As migrations são executadas no build de produção. Antes de publicar uma
migration destrutiva, faça backup do PostgreSQL. Os deployments de Preview não
devem receber as credenciais da produção: configure para eles um
`DATABASE_URL`, uma `DJANGO_SECRET_KEY`, hosts, origens CSRF e credenciais de
e-mail próprios; nunca reutilize o banco ou os segredos de produção.

### Compatibilidade dos dados antes das migrations

O build de Production executa `python manage.py check_release_data` antes de
`migrate`. O comando consulta o histórico de migrations e as tabelas existentes,
sem criar tabelas, modificar dados ou registrar migrations. Bancos novos não
precisam ter essas tabelas previamente criadas.

Se `accounts.0010_alter_organization_phone` estiver pendente, telefones com mais
de 16 caracteres interrompem o build. Se `bidxchange.0004_correct_category_names`
estiver pendente, nomes de destino já usados por outro slug também interrompem
o build. Nenhuma migration é iniciada quando essas incompatibilidades são
detectadas. Os logs mostram apenas contagens, sem telefones, nomes ou outros
dados pessoais. Verificações de migrations já aplicadas são ignoradas.

Nomes personalizados nos slugs de categorias afetados geram um aviso com a
contagem: a migration existente os substituirá. Esse aviso não bloqueia o build.
O comando não normaliza telefones nem altera categorias automaticamente.

Antes de publicar, faça backup e ensaie a atualização em um banco isolado. Se a
checagem bloquear, revise os registros em ambiente restrito e faça um ajuste
assistido com o responsável pelos dados; não trunque telefones nem deduza o país
de um número nacional sem confirmação. Não edite migrations históricas e não use
`--fake` para contornar o impedimento. Uma migration posterior à `0010` não
consegue corrigir dados que impeçam a execução da própria `0010`.

Execute novamente a checagem depois do ajuste. Durante a atualização, serialize
os deploys e suspenda as escritas administrativas nos dados afetados: a consulta
prévia não bloqueia alterações concorrentes e não torna todas as migrations e o
deploy uma única transação. Falhas posteriores de infraestrutura ou build ainda
exigem avaliação do estado do banco antes de tentar novamente ou reverter código.

## Limpeza de cadastros pendentes

O `vercel.json` agenda diariamente, às 03:00 UTC, a remoção dos cadastros cuja
conta continua inativa e sem e-mail confirmado há pelo menos três dias. O cron
é executado apenas em Production e envia `CRON_SECRET` no cabeçalho
`Authorization`. Configure essa variável como *Sensitive* em Production; sem
ela, o endpoint responde 401 e nenhuma conta é removida. Confira a execução
em **Settings > Cron Jobs** após o deploy. A execução diária pode ocorrer depois
do horário nominal, de acordo com a precisão do plano da Vercel.

A limpeza remove usuário, vínculo, tokens e organização apenas quando o usuário
é o único proprietário e não há outros vínculos ou dados operacionais associados.
Contas verificadas que foram desativadas, usuários administrativos e cadastros
com outros dados são preservados. Para executar manualmente em ambiente restrito,
use `python manage.py delete_expired_pending_accounts`.

## Tempo real em produção

O realtime é exclusivo de Production. `ENABLE_REALTIME=true` monta a rota
`/ws/atualizacoes/` e exige `channels-redis` com `REDIS_URL` em TLS para que as
instâncias compartilhem eventos. Preview e desenvolvimento permanecem com
`ENABLE_REALTIME=false` e não montam a rota WebSocket.

Conexões WebSocket em Vercel Functions estão sujeitas à duração máxima da
função. O cliente implementa reconexão com espera progressiva, mas o deploy deve
ser validado por uma conexão autenticada e pela entrega de um evento entre duas
sessões. Uma flag ativa sem entrypoint ASGI não comprova que o canal está
operacional.

## Segurança operacional

Em **Settings > Security**, mantenha a proteção de logs e código-fonte ativa.
Não use a opção `public` em configurações de deploy. Após modificar variáveis
de ambiente, publique um novo deployment, pois a alteração não se aplica aos
deployments já existentes.

## Referências

- [Django na Vercel](https://vercel.com/changelog/zero-configuration-django-support)
- [Runtime Python e aplicações ASGI](https://vercel.com/docs/functions/runtimes/python)
- [WebSockets nas Vercel Functions](https://vercel.com/kb/guide/do-vercel-serverless-functions-support-websocket-connections)
- [Variáveis de ambiente na Vercel](https://vercel.com/docs/environment-variables/manage-across-environments)

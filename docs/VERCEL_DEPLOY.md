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

Configure obrigatoriamente `DATABASE_MIGRATION_URL` em Production e Preview,
com o endpoint **direto**, TLS e o mesmo banco de `DATABASE_URL` daquele ambiente.
Confirme no painel do provedor que não há pooling transacional: a trava de sessão
usada pelas migrations não funciona nesse modo de pooling, e o nome do host não
comprova o tipo de conexão. O build usa essa URL somente para `migrate_release`;
`collectstatic` e o runtime continuam usando `DATABASE_URL`. A ausência da
variável interrompe o build antes de qualquer migration, sem fallback para o
pooler. Não registre nem imprima as URLs.

## 2. Variáveis de ambiente

Em **Settings > Environment Variables**, configure credenciais e banco distintos
para **Production** e **Preview**. Marque os valores secretos como *Sensitive*;
eles ficam criptografados e não podem ser lidos novamente no painel.

```text
DJANGO_SECRET_KEY=<chave-aleatoria-longa-e-exclusiva>                 # Sensitive
DJANGO_ALLOWED_HOSTS=<nome-do-projeto>.vercel.app
DJANGO_CSRF_TRUSTED_ORIGINS=https://<nome-do-projeto>.vercel.app
DATABASE_URL=<url-do-postgresql-com-sslmode-require>                  # Sensitive
DATABASE_MIGRATION_URL=<url-direta-com-sslmode-require>               # Sensitive, obrigatória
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
   primeiro `collectstatic` prepara os estáticos em todos os ambientes; somente
   após seu sucesso, `migrate_release` executa em Production e Preview. Esse
   comando mantém a checagem dos dados e as migrations sob a mesma trava.
   Não sobrescreva o comando de build no painel.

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

O build de Production e Preview executa `python manage.py migrate_release`, que
adquire a trava antes de chamar `check_release_data` e `migrate --noinput`.
A checagem consulta o histórico de migrations e as tabelas existentes,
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

Execute novamente a checagem depois do ajuste. Durante a atualização, suspenda
as escritas nos dados afetados quando a migration exigir: a trava entre releases
não bloqueia escritas da aplicação nem torna o deploy uma única transação.

### Exclusão mútua e recuperação

`migrate_release` usa `pg_try_advisory_lock` com a chave fixa `0x426964586368`,
específica de cada banco. A mesma sessão direta do Django mantém a trava durante
`check_release_data` e `migrate`, inclusive entre commits de migrations distintas.
Outro build aguarda até 60 segundos; se não conseguir a trava, falha sem iniciar
migrations. O encerramento da conexão libera a trava em caso de sucesso, erro ou
término do processo. Não encerre nem substitua essa conexão em migrations ou
signals. Não execute `migrate` diretamente em deploys: clientes que ignoram esse
comando não participam da exclusão mútua.

Para operação manual autorizada, configure `DATABASE_URL` com a conexão direta
do ambiente apenas nesse processo e execute:

```text
python manage.py migrate_release --lock-timeout 60
```

O prazo limita a espera pela trava, não a duração das migrations. Mantenha apenas
um deploy candidato por ambiente e cancele builds obsoletos: a trava serializa as
migrations, mas não controla a ordem de publicação dos deployments da Vercel.

### Compatibilidade entre versões e rollback

Como a publicação pode falhar depois de uma migration confirmada, cada release
deve manter o esquema compatível com o código ainda publicado. A trava não
verifica automaticamente essa compatibilidade. Use expansão/contração:

1. **Expandir:** adicionar tabelas ou colunas opcionais, mantendo campos usados
   pela versão anterior. Em colunas novas obrigatórias, um `default` somente do
   Django não atende inserts do código antigo; planeje um default no banco ou
   mantenha a coluna anulável durante a transição.
2. **Transicionar:** publicar código que aceite ambos os formatos; migrar dados
   com acompanhamento. Não renomear/remover campos nem restringir valores que
   ainda sejam lidos ou gravados pela versão anterior.
3. **Contrair:** remover a estrutura antiga em outra release, somente quando não
   houver instâncias antigas e a janela de rollback correspondente tiver sido
   encerrada. Mudanças incompatíveis exigem janela de manutenção planejada.

Antes da publicação, restaure um backup em banco isolado, aplique a expansão e
teste leitura e escrita tanto da versão publicada quanto da candidata. Ensaie
uma falha após aplicar a migration e um rollback somente do código. Uma falha em
`collectstatic` não inicia migrations; falhas posteriores podem deixar migrations
confirmadas e exigem consultar o histórico antes de repetir o deploy.

Reverter o deployment **não reverte o banco**. Não execute migrations reversas,
`--fake`, exclusão de dados ou restauração automática para acompanhar o rollback
de código. Prefira correção progressiva; restauração destrutiva exige backup
validado, estimativa de perda das escritas posteriores, autorização específica e
procedimento ensaiado. Registre por release o backup, as migrations pendentes,
o resultado do ensaio com a versão anterior e o plano de recuperação.

## Encerramento automático de cotações

O `vercel.json` agenda diariamente, às 03:30 UTC, o endpoint
`/api/cron/close-expired-quotes/`, protegido pelo mesmo `CRON_SECRET`. Ele
encerra como "Encerrada sem escolha" as cotações abertas cujo prazo
(`closes_at`) terminou há pelo menos `QUOTE_DECISION_WINDOW_DAYS` dias
(padrão: 30). Durante essa janela a instituição continua podendo analisar as
propostas e escolher uma vencedora; novos envios já ficam bloqueados pelo prazo.
Cada encerramento gera um evento de auditoria `quote.auto_closed` sem ator e
notifica a instituição. Reexecuções não alteram cotações já encerradas. Para
executar manualmente: `python manage.py close_expired_quotes`.

## Dados de demonstração

O comando `seed_demo_data` cria, para uma instituição já cadastrada, três
fornecedores fictícios e um cenário completo: uma cotação concluída com proposta
escolhida, conversa no chat e avaliação; uma cotação aberta com duas propostas;
e um rascunho. Ele usa os serviços de escolha e avaliação da aplicação, recua as
datas para o passado e não duplica dados quando executado de novo.

Para executá-lo no deploy, defina em Production `DEMO_SEED_INSTITUTION_EMAIL`
(e-mail do usuário da instituição), `DEMO_SEED_SUPPLIER_EMAIL_PATTERN` (com
`{n}`, por exemplo `conta+fornecedor{n}@gmail.com`) e
`DEMO_SEED_SUPPLIER_PASSWORD` (*Sensitive*). O build executa o comando depois
das migrations, pela conexão direta. Com `DEMO_SEED_WINNER_SUPPLIER_EMAIL`, um
fornecedor já cadastrado vence a cotação concluída, conversa no chat e concorre
na cotação aberta, com os fictícios como concorrentes. Se uma das contas não
tiver o vínculo ativo esperado, o comando não grava nada, descreve os vínculos
no log e o build continua. Remova as variáveis após a publicação; sem
`DEMO_SEED_INSTITUTION_EMAIL`, o build não executa o comando.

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
- [Travas consultivas do PostgreSQL](https://www.postgresql.org/docs/18/explicit-locking.html#ADVISORY-LOCKS)
- [Compatibilidade do pooling transacional do PgBouncer](https://www.pgbouncer.org/features.html)

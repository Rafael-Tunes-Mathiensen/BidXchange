# Deploy no Render

O projeto está configurado para Django 6, PostgreSQL 18, WhiteNoise e Gunicorn no
Render. O arquivo `render.yaml` é a forma recomendada de manter a infraestrutura
reproduzível. Ele cria uma aplicação web e um banco Postgres gratuitos na região
Oregon, os conecta através de `DATABASE_URL` e configura o health check em
`/health/`.

## Usando o Blueprint

No Render, selecione **New > Blueprint**, conecte este repositório e confirme os
nomes dos serviços em `render.yaml`. Altere os nomes antes de criar o Blueprint
caso já existam recursos com esses nomes no seu workspace.

## Usando a configuração manual existente

Crie um banco **Render Postgres** na mesma região Oregon e adicione ao web
service a sua **Internal Database URL** como `DATABASE_URL`. Depois, substitua
os comandos atuais por:

```text
Build Command: bash build.sh
Start Command: gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --access-logfile - --error-logfile - --timeout 60
Health Check Path: /health/
```

Defina estas variáveis no serviço web:

```text
DJANGO_SETTINGS_MODULE=config.settings.production
DJANGO_SECRET_KEY=<Generate>
DATABASE_URL=<Internal Database URL>
DJANGO_TRUST_X_FORWARDED_PROTO=true
DJANGO_SECURE_SSL_REDIRECT=true
DJANGO_HSTS_SECONDS=31536000
DJANGO_HSTS_INCLUDE_SUBDOMAINS=true
DJANGO_HSTS_PRELOAD=true
RESEND_API_KEY=<chave-com-permissao-somente-de-envio>
DEFAULT_FROM_EMAIL=BidXchange <nao-responda@seu-dominio-verificado.com>
PYTHON_VERSION=3.14.3
```

`RENDER_EXTERNAL_HOSTNAME` é fornecida pelo Render. A configuração de produção
a usa automaticamente em `ALLOWED_HOSTS` e `CSRF_TRUSTED_ORIGINS`, portanto o
primeiro deploy não depende de conhecer o subdomínio `onrender.com` antes.

Para cada domínio próprio, acrescente suas variáveis no painel do Render:

```text
DJANGO_ALLOWED_HOSTS=bidxchange.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://bidxchange.example.com
```

Nunca inclua `https://` em `DJANGO_ALLOWED_HOSTS`; ela é obrigatória em
`DJANGO_CSRF_TRUSTED_ORIGINS`.

## Criacao inicial do administrador

O projeto inclui o comando idempotente `ensure_superuser`. Ele le as
credenciais do ambiente, grava somente o hash da senha e pode criar ou atualizar
o administrador durante um unico deploy.

Adicione temporariamente no web service:

```text
DJANGO_BOOTSTRAP_SUPERUSER=true
DJANGO_SUPERUSER_EMAIL=<e-mail-administrador>
DJANGO_SUPERUSER_NAME=<nome-completo-administrador>
DJANGO_SUPERUSER_PASSWORD=<senha-temporaria>
```

Inicie um deploy e confirme no log a mensagem de criacao. Em seguida, remova as
quatro variaveis do Render. O e-mail e a credencial de acesso; o UUID permanece
como identificador tecnico da conta. Troque a senha no primeiro acesso. Nunca coloque
essas credenciais em `.env.example`, `render.yaml`, logs, commits ou capturas de
tela.

## Limitações operacionais do plano gratuito

O filesystem do serviço é efêmero. WhiteNoise serve somente os arquivos
estáticos gerados durante o build; ele não é armazenamento de uploads. Atualmente
o projeto não possui campos de arquivo/imagem. Antes de implementar uploads,
adicione armazenamento externo compatível com S3 e não use `MEDIA_ROOT` como
armazenamento persistente no Render.

O Postgres gratuito expira após 30 dias e não oferece backups. Isso é adequado
para demonstração do TCC, mas não para dados que precisem persistir a longo
prazo. Antes da expiracao, exporte um backup logico com `pg_dump` pela External
Database URL ou migre para um banco pago. O serviço web gratuito também pode
hibernar depois de 15 minutos sem tráfego.

Referencias operacionais: [limites do plano gratuito](https://render.com/docs/free),
[backup do Render Postgres](https://render.com/docs/postgresql-backups) e
[especificacao do Blueprint](https://render.com/docs/blueprint-spec).

Os e-mails de confirmação, recuperação de senha e convite usam a API HTTPS do
Resend porque o plano gratuito do Render bloqueia as portas SMTP usuais. Antes
do deploy, verifique o domínio remetente no Resend, crie uma chave restrita a
**sending access** e grave-a somente como `RESEND_API_KEY` no ambiente. Nunca
use uma chave de acesso total nem versione a credencial.

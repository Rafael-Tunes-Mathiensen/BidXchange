# Implantação na Vercel

O BidXchange é publicado na **Vercel** usando Django por WSGI. Arquivos
estáticos são entregues pela CDN da Vercel. Não use `startup.txt`, Docker ou
configurações de outro provedor para a produção.

## 1. Banco de dados

No projeto da Vercel, abra **Storage** e conecte um PostgreSQL pelo Marketplace
(por exemplo, Neon). A integração deve criar `DATABASE_URL` para o ambiente de
produção. A URL precisa usar TLS com `sslmode=require` (ou mais restritivo).

## 2. Variáveis de ambiente

Em **Settings > Environment Variables**, configure os valores abaixo somente
para **Production**. Marque os valores secretos como *Sensitive*; eles ficam
criptografados e não podem ser lidos novamente no painel.

```text
DJANGO_ENV=production
DJANGO_SECRET_KEY=<chave-aleatoria-longa-e-exclusiva>                 # Sensitive
DJANGO_ALLOWED_HOSTS=<nome-do-projeto>.vercel.app
DJANGO_CSRF_TRUSTED_ORIGINS=https://<nome-do-projeto>.vercel.app
DATABASE_URL=<url-do-postgresql-com-sslmode-require>                  # Sensitive
EMAIL_HOST_USER=app.bidxchange@gmail.com
EMAIL_HOST_PASSWORD=<senha-de-app-do-gmail>                           # Sensitive
DEFAULT_FROM_EMAIL=BidXchange <app.bidxchange@gmail.com>
DJANGO_TRUST_X_FORWARDED_PROTO=true
ENABLE_REALTIME=false
```

Não crie variáveis com prefixo `NEXT_PUBLIC_` nem salve esses valores em
`vercel.json`, no Git ou em arquivos `.env` versionados. `EMAIL_HOST_PASSWORD`,
`DJANGO_SECRET_KEY` e `DATABASE_URL` são credenciais e jamais devem ser
expostas em capturas de tela, logs ou código.

## 3. Importar e publicar

1. Em **Add New > Project**, importe `Rafael-Tunes-Mathiensen/BidXchange` do
   GitHub e selecione a branch `main` como Production Branch.
2. Mantenha a detecção automática de Django da Vercel. O `vercel.json` do
   repositório define o *Build Command*: as migrations rodam somente em
   Production e a coleta de arquivos estáticos roda em todos os ambientes.
   Não sobrescreva esse comando no painel.

3. Salve as variáveis, faça o primeiro deploy e valide
   `https://<nome-do-projeto>.vercel.app/health/`.

As migrations são executadas no build de produção. Antes de publicar uma
migration destrutiva, faça backup do PostgreSQL. Os deployments de Preview não
devem receber as credenciais da produção. Caso um Preview precise ser testado
com dados, configure para ele um `DATABASE_URL` separado e variáveis próprias;
nunca reutilize o banco de produção.

## Limitação de tempo real

A Vercel executa este projeto em funções WSGI sem conexão WebSocket persistente.
Por isso `ENABLE_REALTIME=false` é obrigatório em produção: cotações, propostas,
autenticação e e-mails continuam funcionando, mas notificações em tempo real
não são abertas no navegador. Para reativá-las futuramente, será necessário
adotar uma infraestrutura ASGI persistente ou um serviço de eventos compatível.

## Segurança operacional

Em **Settings > Security**, mantenha a proteção de logs e código-fonte ativa.
Não use a opção `public` em configurações de deploy. Após modificar variáveis
de ambiente, publique um novo deployment, pois a alteração não se aplica aos
deployments já existentes.

## Referências

- [Django na Vercel](https://vercel.com/changelog/zero-configuration-django-support)
- [Variáveis de ambiente na Vercel](https://vercel.com/docs/environment-variables/manage-across-environments)

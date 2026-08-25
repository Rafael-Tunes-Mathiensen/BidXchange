# Implantação no Azure App Service

Este guia publica o BidXchange no **Azure App Service para Linux**, usando o
PostgreSQL hospedado no Neon. As credenciais ficam somente nos painéis do Azure,
Neon e Resend; nunca as registre no Git.

## 1. Criar a assinatura estudantil

1. Acesse [Azure for Students](https://azure.microsoft.com/pt-br/free/students/).
2. Entre com sua conta Microsoft e confirme seu vínculo estudantil com o e-mail
   institucional, quando solicitado.
3. Confirme que a assinatura **Azure for Students** aparece no portal. Ela não
   exige cartão e inclui crédito para serviços compatíveis.

## 2. Criar o banco PostgreSQL

1. Crie uma conta no [Neon](https://neon.com/) e um projeto PostgreSQL na região
   mais próxima do App Service.
2. Copie a *connection string* do banco e mantenha `sslmode=require` no final.
3. Não use a URL local do Docker em produção.

## 3. Criar o App Service

No portal do Azure, crie um **Web App** com estas opções:

- Publish: `Code`
- Runtime stack: Python 3.13 em Linux
- Region: a mais próxima do público do projeto
- Pricing plan: escolha o menor plano Linux disponível que caiba no crédito
  estudantil e confira a estimativa exibida pelo portal.

Na aba **Deployment**, conecte a conta GitHub, escolha o repositório
`Rafael-Tunes-Mathiensen/BidXchange` e a branch `main`. Assim, somente versões
oficiais publicadas na `main` atualizarão o ambiente público. O Azure cria o
workflow de GitHub Actions e os segredos de publicação necessários.

## 4. Configurar o ambiente

No App Service, abra **Settings > Environment variables** e adicione estes
valores em *App settings*. Troque todos os exemplos pelos valores reais:

```text
DJANGO_SETTINGS_MODULE=config.settings
DJANGO_ENV=production
DJANGO_SECRET_KEY=<chave-aleatoria-longa>
DJANGO_ALLOWED_HOSTS=<nome-do-app>.azurewebsites.net
DJANGO_CSRF_TRUSTED_ORIGINS=https://<nome-do-app>.azurewebsites.net
DATABASE_URL=<url-do-neon-com-sslmode-require>
REDIS_URL=<url-tls-rediss-do-provedor-redis>
DJANGO_TRUST_X_FORWARDED_PROTO=true
RESEND_API_KEY=<chave-do-resend>
DEFAULT_FROM_EMAIL=BidXchange <nao-responda@seu-dominio.com>
SCM_DO_BUILD_DURING_DEPLOYMENT=true
```

`RESEND_API_KEY` e `DEFAULT_FROM_EMAIL` são obrigatórios porque o sistema envia
links de confirmação, redefinição de senha e convites. O domínio do remetente
precisa estar verificado no Resend.

`REDIS_URL` é obrigatória para que eventos em tempo real funcionem entre todas
as instâncias. Use um Redis gerenciado com TLS (`rediss://`). No App Service,
habilite também **Web sockets** em **Settings > Configuration > General
settings**.

Em **Settings > Configuration > General settings**, defina o *Startup Command*:

```text
startup.txt
```

O arquivo está versionado no repositório e inicia o Django ASGI com Daphne.

## 5. Primeiro deploy

Depois que o workflow do GitHub Actions terminar, abra **Development Tools > SSH**
no App Service e execute as migrations:

```bash
python manage.py migrate --fake-initial --noinput
```

Se for necessário acessar o Django Admin, crie um superusuário manualmente com
`python manage.py createsuperuser`. Não execute
`bootstrap_test_account` em produção: o comando é bloqueado fora de
desenvolvimento e existe somente para ambientes de demonstração isolados.

Por fim, abra `https://<nome-do-app>.azurewebsites.net/health/`. A resposta
esperada é `200 OK`.

## Publicações seguintes

Trabalhe normalmente em `develop`. Quando uma versão estiver aprovada, faça a
pull request de `develop` para `main`. O GitHub Actions configurado pelo Azure
publicará somente essa versão oficial.

## Referências

- [Configurar aplicativos Python no Azure App Service](https://learn.microsoft.com/azure/app-service/configure-language-python)
- [Deploy de aplicativos Python por GitHub Actions](https://learn.microsoft.com/azure/developer/python/python-web-app-github-actions-app-service)

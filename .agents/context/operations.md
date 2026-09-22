# Operações e entrega

Consulte [desenvolvimento](../../docs/DEVELOPMENT.md),
[banco](../../docs/DATABASE.md) e
[deploy](../../docs/VERCEL_DEPLOY.md) para comandos e configuração atuais.

- O ambiente local e o CI usam PostgreSQL 18. Migrations são a fonte executável
  do esquema; nunca altere uma migration já aplicada. Testes Django usam banco
  temporário.
- `.env.example` documenta nomes de variáveis, mas `.env` e credenciais não
  podem ser versionados ou impressos em logs. `config/settings.py` define os
  ambientes e valida requisitos de produção.
- O realtime depende de Channels e Redis na produção. Confirme em
  `config/settings.py`, `config/asgi.py` e `bidxchange/realtime.py` antes de
  alterar eventos ou configuração.
- O CI principal está em `.github/workflows/django.yml`. O check final
  `harness/required` deve passar em PRs para `develop` e `main`; promoção para
  `main` parte apenas de `develop` do próprio repositório. A proteção remota
  complementa o CI e deve ser conferida no GitHub.
- Branches de trabalho vão para `develop`; `main` representa uma versão estável.
  Não altere regras remotas, faça merge nem inicie deploy sem autorização
  compatível com o pedido.

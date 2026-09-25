# Operações e entrega

Consulte [desenvolvimento](../../docs/DEVELOPMENT.md), [banco](../../docs/DATABASE.md)
e [deploy](../../docs/VERCEL_DEPLOY.md).

- PostgreSQL 18 e migrations são a fonte oficial do esquema; nunca altere
  migration aplicada.
- `.env.example` documenta variáveis, mas `.env` e credenciais não podem ser
  versionados ou impressos.
- O CI principal está em `.github/workflows/django.yml`.
- Branches de trabalho vão para `develop`; `main` representa uma versão estável.
  Não faça merge, deploy ou alteração remota sem autorização.

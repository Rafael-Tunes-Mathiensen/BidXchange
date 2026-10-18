# Operações e entrega

Consulte [desenvolvimento](../../docs/DEVELOPMENT.md), [banco](../../docs/DATABASE.md)
e [deploy](../../docs/VERCEL_DEPLOY.md).

- PostgreSQL 18 e migrations são a fonte oficial do esquema. As regras de
  migrations e cobertura de banco estão em [backend](backend.md).
- Ao mudar configuração ou deploy, atualize `.env.example` e documentação sem
  incluir segredos. Não versione nem imprima `.env` ou credenciais.
- Não altere dados de produção nem artefatos gerados. Execute checks de produção
  somente em ambiente seguro; os checks de desenvolvimento exigem banco local.
- O CI principal está em `.github/workflows/django.yml` e usa o verificador
  do repositório.
- Branches, publicação, PRs, CI obrigatório e proteção de `main` seguem o
  [guia de Git e GitHub](../github-workflow.md).

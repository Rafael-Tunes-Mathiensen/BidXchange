# Frontend

Templates Django ficam em `templates/`; estilos e scripts ficam em `static/ui/`,
`accounts/static/accounts/` e `bidxchange/static/bidxchange/`. Consulte
[arquitetura](../../docs/ARCHITECTURE.md), [desenvolvimento](../../docs/DEVELOPMENT.md)
e [design](../../DESIGN.md).

- Use somente os namespaces `ui/`, `accounts/` e `bidxchange/`.
- Fontes Bootstrap ficam em `frontend/`; uma alteração visual exige
  `npm run build:ui` e `npm run check:ui`.
- Não crie estilo inline, valores de paleta fora dos tokens nem cache-buster manual.
- Não edite `staticfiles/`, saída gerada por `collectstatic`.
- Preserve acessibilidade, progressive enhancement, validação e fonte da verdade
  no servidor. Testes JS ficam em `bidxchange/tests/js/`.

## Inspeção visual e interativa

Confira estados vazio, carregando, sucesso e erro, quando aplicáveis, além de
navegação por teclado e comportamentos relevantes. Inspecione desktop em
1440 × 900 e mobile em 390 × 844 na mesma rodada. Corrija os defeitos em lote e
faça no máximo uma rodada de confirmação.

O gate automatizado não substitui essa inspeção no navegador. As capturas para
PR e a separação entre evidências visuais e validação seguem o
[workflow](../workflow.md).

# Frontend

Templates Django ficam em `templates/`; estilos e scripts ficam em `static/ui/`,
`accounts/static/accounts/` e `bidxchange/static/bidxchange/`. Consulte
[arquitetura](../../docs/ARCHITECTURE.md), [desenvolvimento](../../docs/DEVELOPMENT.md)
e [design](../../DESIGN.md).

- Use somente os namespaces `ui/`, `accounts/` e `bidxchange/`.
- Fontes Bootstrap ficam em `frontend/`; uma alteração visual exige
  `npm run build:ui` e `npm run check:ui`.
- Preserve progressive enhancement e a validação no servidor.
- Testes JS ficam em `bidxchange/tests/js/`; alterações visuais também exigem
  inspeção de desktop, mobile, teclado e estados relevantes.

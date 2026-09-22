# Frontend

As páginas são templates Django em `templates/`, com estilos e scripts em
`static/ui/`, `accounts/static/accounts/` e
`bidxchange/static/bidxchange/`. A distribuição Bootstrap é gerada a partir de
`frontend/` e versionada em `static/ui/vendor/bootstrap/`. Consulte
[arquitetura](../../docs/ARCHITECTURE.md),
[desenvolvimento](../../docs/DEVELOPMENT.md) e
[design](../../DESIGN.md) antes de alterar apresentação.

- Use apenas os namespaces estáticos `ui/`, `accounts/` e `bidxchange/` nas
  referências de templates. Não edite `staticfiles/` nem arquivos minificados
  diretamente.
- Os tokens visuais ficam em `frontend/ui/_tokens.scss`. Uma alteração no tema
  exige `npm run build:ui` e depois `npm run check:ui`; o check compara a
  distribuição versionada com a compilação.
- Formulários e navegação devem funcionar sem JavaScript quando o fluxo oferece
  melhoria progressiva. O servidor continua sendo a fonte da verdade para
  validação e autorização.
- Localize testes JS em `bidxchange/tests/js/` e testes Django de views/forms nos
  diretórios `accounts/tests/` e `bidxchange/tests/`. Para uma mudança visual,
  confira desktop, mobile, foco por teclado e estados de erro/sucesso no navegador.

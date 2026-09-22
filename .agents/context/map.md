# Mapa de contexto

Abra somente o guia necessário e as fontes ligadas a ele. Um caminho listado
aqui indica onde procurar, não prova que o comportamento ainda seja o mesmo.

| Tipo de pedido | Contexto inicial | Verificação dirigida |
| --- | --- | --- |
| Texto ou documentação | [Fluxo](../workflow.md) e documento afetado | Links, diff e checks proporcionais |
| Cadastro, login, organizações, autorização, papéis, cotações, propostas, chat ou auditoria | [Backend](backend.md) | Testes em `accounts/tests/` ou `bidxchange/tests/` |
| Templates, CSS, JavaScript, Bootstrap ou acessibilidade | [Frontend](frontend.md) | Testes JS e inspeção no navegador quando visual |
| Banco, variáveis, realtime, CI, GitHub ou deploy | [Operações](operations.md) | Checks de configuração e cenário operacional afetado |

Fontes gerais: [produto](../../PRODUCT.md),
[arquitetura](../../docs/ARCHITECTURE.md),
[desenvolvimento](../../docs/DEVELOPMENT.md),
[banco](../../docs/DATABASE.md) e [design](../../DESIGN.md).
Busque o símbolo ou rota concreta com `rg` antes de ler arquivos inteiros.

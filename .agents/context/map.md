# Mapa de contexto

Abra somente o guia necessário e as fontes ligadas a ele. Um caminho indica
onde procurar, não prova que o comportamento ainda seja o mesmo.

| Tipo de pedido | Contexto inicial | Verificação dirigida |
| --- | --- | --- |
| Registro e acesso ao Trello | [Trello](../trello.md) | Cartão, escopo e membro confirmados |
| Branches, commits, PRs ou releases | [Git e GitHub](../github-workflow.md) | Diff, autorização e CI vigente |
| Texto ou documentação | [Fluxo](../workflow.md) e documento afetado | Links, diff e checks proporcionais |
| Domínio, autenticação ou autorização | [Backend](backend.md) | Testes em `accounts/tests/` ou `bidxchange/tests/` |
| Templates, CSS, JavaScript ou acessibilidade | [Frontend](frontend.md) | Testes JS e inspeção no navegador |
| Banco, variáveis, realtime, CI, GitHub ou deploy | [Operações](operations.md) | Checks de configuração e cenário operacional |

Fontes gerais: [produto](../../PRODUCT.md), [arquitetura](../../docs/ARCHITECTURE.md),
[desenvolvimento](../../docs/DEVELOPMENT.md), [banco](../../docs/DATABASE.md) e
[design](../../DESIGN.md). Busque símbolos e rotas concretas antes de ler
arquivos inteiros.

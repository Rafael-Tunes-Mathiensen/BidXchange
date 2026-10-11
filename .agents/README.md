# Harness de desenvolvimento

O harness reúne as regras, o contexto e as verificações versionadas do BidXchange.
É a fonte oficial para todos os colaboradores e agentes, independente de uma
instalação pessoal do Codex.

## Entrada e guias

Leia primeiro [AGENTS.md](../AGENTS.md). O [workflow](workflow.md) define escopo,
validação, revisão e entrega; o [mapa](context/map.md) seleciona o contexto
técnico. Consulte [Trello](trello.md) para registrar pedidos pelo conector ou
navegador e [Git/GitHub](github-workflow.md) para branches, commits, PRs e produção.

Cada regra detalhada tem um guia responsável. Ao atualizar o processo, altere
esse guia e mantenha os demais como referências, evitando cópias divergentes.
O projeto não depende da antiga skill `bidxchange-change-workflow` nem de seu
verificador pessoal; use somente os comandos do repositório.

## Verificação

Prepare o ambiente conforme [desenvolvimento](../docs/DEVELOPMENT.md), com
Python 3.12–3.14, Node.js 24, Git e dependências Python/npm. Use o ambiente virtual
do projeto e disponibilize as ferramentas no PATH; não dependa de caminhos
privados de runtimes do Codex. Execute na raiz:

```powershell
python .agents/check.py doctor
python .agents/check.py quick
python .agents/check.py frontend
python .agents/check.py backend
python .agents/check.py full
```

`doctor` verifica ferramentas sem imprimir valores de ambiente. `quick` cobre
integridade do diff, qualidade estática de backend/frontend e testes do harness.
`frontend` e `backend` adicionam as respectivas suítes; `full` reúne todas as
etapas. O CI usa os perfis do mesmo verificador. Testes direcionados, limitações,
inspeção visual e critérios de evidência são definidos no workflow e seus guias.

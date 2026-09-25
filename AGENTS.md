# Instruções para agentes no BidXchange

Leia este arquivo antes de analisar, alterar ou validar o repositório. O fluxo
detalhado está em [.agents/workflow.md](.agents/workflow.md), e o mapa ajuda a
abrir somente o contexto necessário.

Antes de editar, confira `git status --short --branch`, defina o comportamento
observável e preserve mudanças preexistentes. Use a skill local
`bidxchange-change-workflow` quando ela estiver disponível; ela é a referência
normativa para escopo, arquitetura, testes, validação, Git e entrega. Se a skill
não estiver instalada, siga integralmente `.agents/workflow.md` e não invente
regras ausentes.

Preserve os dois apps Django, seus labels, migrations, namespaces de URL e
nomes de tabelas. Não edite `staticfiles/`, segredos ou artefatos gerados.
Regras de domínio ficam em models, forms, policies, selectors e services; views
adaptam HTTP. Use testes proporcionais e nunca afirme que um check passou sem
executá-lo.

Use `python .agents/check.py quick` durante o trabalho e `full` antes de
entregar quando o ambiente permitir. Não faça commit, push, PR, merge ou deploy
sem autorização compatível com o pedido. Ao preencher uma PR, a seção
**Evidências** aceita somente screenshots/imagens de alterações visuais:
ausência de mudança visual significa deixá-la em branco. Testes, logs, links e
comandos pertencem à seção de validação, não são evidência visual.

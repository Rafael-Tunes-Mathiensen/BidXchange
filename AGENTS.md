# Instruções para agentes no BidXchange

Leia este arquivo antes de analisar, alterar ou validar o repositório. O harness
versionado é a referência normativa do BidXchange; ele não depende de uma skill
pessoal. Siga [.agents/workflow.md](.agents/workflow.md) para alterações e use o
[mapa de contexto](.agents/context/map.md) para abrir somente os guias necessários.

Antes de editar, confira `git status --short --branch`, defina o comportamento
observável e preserve mudanças preexistentes. Antes de editar ou criar uma
branch de trabalho, registre e atribua o pedido no Trello conforme o
[guia de Trello](.agents/trello.md), usando o conector ou o navegador.

Preserve os dois apps Django, seus labels, migrations, namespaces de URL e
nomes de tabelas. Não edite `staticfiles/`, segredos ou artefatos gerados.
Regras de domínio ficam em models, forms, policies, selectors e services; views
adaptam HTTP. Use testes proporcionais e nunca afirme que um check passou sem
executá-lo.

Use `python .agents/check.py quick` durante o trabalho e `full` antes de
entregar quando o ambiente permitir. Não faça commit, push, PR, merge ou deploy
sem autorização compatível com o pedido; os limites estão no
[guia de Git e GitHub](.agents/github-workflow.md). Ao preencher uma PR, siga as
regras de evidências visuais e validação do workflow.

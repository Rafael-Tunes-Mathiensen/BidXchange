# Fluxo para alterações

## Antes de escrever

Traduza o pedido em objetivo, comportamento observável e critérios de aceite.
Confira `git status --short --branch`, leia o mapa de contexto e inspecione
código e testes afetados. Classifique a alteração como `feat`, `fix`, `refactor`,
`docs`, `test`, `chore` ou `perf`. Pare para perguntar somente quando uma
decisão de produto não puder ser derivada do pedido ou do repositório.

Faça a menor alteração coesa, preserve mudanças preexistentes e mantenha a
arquitetura local: models/forms/policies/selectors/services para domínio e
views para HTTP. Não edite migrations aplicadas, `staticfiles/`, segredos ou
dados de produção.

## PRs e evidências

No template, **Evidências** contém exclusivamente screenshots/imagens de
alterações visuais. Se não houver mudança visual, mantenha-a em branco. Quando
houver, capture desktop (1440 × 900) e mobile (390 × 844) quando aplicável,
descrevendo tela, estado e viewport. Se não houver ferramenta ou ambiente para
captura, solicite ao usuário anexos manuais. Nunca invente links, anexos ou
imagens. Comandos, testes e logs não pertencem a **Evidências**; registre-os na
descrição da PR quando houver espaço apropriado, mesmo quando a validação for a
razão para afirmar que não há evidência visual.

## Verificação e entrega

Execute primeiro testes direcionados; depois `python .agents/check.py quick` e,
quando possível, `python .agents/check.py full`. Para UI, a verificação
automatizada não substitui inspeção visual real. Revise `git diff --check`,
`git diff --stat`, o diff completo e `git status --short`. Não faça commit,
push, PR, merge ou deploy sem autorização.

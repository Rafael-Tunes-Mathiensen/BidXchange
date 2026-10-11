# Git e GitHub

Consulte este guia ao criar ou trocar branch, commitar, enviar alterações, abrir
PR, acompanhar CI ou promover uma versão. O registro prévio segue o
[guia de Trello](trello.md).

## Branches e autorização

`develop` é a linha de integração; `main` representa produção. Trabalho novo
parte da `develop` atualizada e retorna por PR. Use uma branch própria por
mudança; continue na branch existente quando o usuário tiver autorizado nela
um conjunto de alterações relacionadas.

Confirme primeiro que o worktree está limpo ou que as mudanças existentes
pertencem ao mesmo trabalho. Atualize referências remotas e mantenha `develop`
o mais atualizada possível. Quando autorizado, atualize a branch local somente
por fast-forward (`git pull --ff-only` ou `git merge --ff-only origin/develop`
após fetch). Não use stash, reset destrutivo, rebase ou force push para contornar
conflitos sem autorização.

O nome segue exatamente `tipo/nome/descricao-breve`, em português, minúsculas,
sem acentuação. Use somente letras sem acento, números e hífens nos segmentos.
`tipo` é `feat`, `fix`, `refactor`, `docs`, `test`, `chore` ou `perf`; `nome`
identifica a pessoa real e autenticada responsável, também atribuída no Trello;
`descricao-breve` é geral e super curta. Não use `codex` nem um autor fixo por
convenção.

O pedido para alterar o projeto autoriza criar a branch de trabalho e fazer
commits locais como parte da implementação, respeitando restrições explícitas
do usuário. Isso não autoriza publicação: push, PR, merge, tag, release e deploy
exigem autorização explícita compatível com a ação.

## Commits

Faça um commit por mudança lógica distinta e validada, coeso e revisável. Não
fragmente mecanicamente por arquivo nem inclua mudanças do usuário ou de outro
escopo. Revise exatamente o que será incluído com `git diff --staged`.

Use Conventional Commits com assunto curto em português, iniciando a descrição
com verbo no infinitivo: `<tipo>: <verbo no infinitivo> <complemento>`.
Exemplos: `fix: corrigir o cálculo da proposta`, `refactor: alterar a validação`
e `feat: adicionar filtro de cotações`. Não use formas como “corrija”, “altere”
ou “adicione”. Confira clareza, ortografia e acentuação,
preservando identificadores e nomes técnicos. Não crie commits intermediários
quebrados nem reescreva histórico remoto sem autorização.

## Pull requests e CI

Quando o pedido incluir envio e abertura de PR:

1. Confirme o cartão atribuído, a branch própria diferente de `main`/`develop`,
   sua origem na versão mais recente possível de `develop` e o nome correto.
2. Revise diff, commits e estado da branch antes do push autorizado.
3. Abra a PR com base `develop`, preenchendo o
   [template real](../.github/pull_request_template.md) e seguindo as regras de
   evidências e validação do [workflow](workflow.md).
4. Atribua a PR à própria pessoa autenticada (`assign yourself`) e confirme.
5. Verifique os checks e aguarde todo o CI obrigatório. A configuração atual
   está em [django.yml](../.github/workflows/django.yml): `harness/frontend`,
   `harness/backend-py3.12`, `harness/backend-py3.13`,
   `harness/backend-py3.14` e o agregado `harness/required`. Confirme os nomes
   e requisitos vigentes no GitHub.
6. Corrija ou reporte falhas existentes ou introduzidas. Não declare pronta
   para merge uma PR com check obrigatório pendente ou falhando. Se faltar
   acesso para investigar a Vercel, informe o limite e não descreva a alteração
   como publicada apenas por ter passado localmente.

Toda alteração destinada ao GitHub chega primeiro à `develop`. Não envie uma
branch de trabalho diretamente à `main`. Se já estiver em `develop`, confirme
que foi integrada pelo fluxo aprovado e não abra PR redundante. Sem comprovação
do fluxo, prefira branch própria e PR para `develop`. Não considere a entrega
ao GitHub concluída antes da integração na `develop`, da PR preenchida e do CI
obrigatório sem erros. Uma PR validada, ainda sem merge autorizado, está pronta
para merge e deve ser apresentada nesse estado, sem inferir permissão para integrar.

Se não houver cliente GitHub autenticado, não improvise tokens: entregue o
trabalho local e os passos manuais restantes.

## Produção e proteções

Antes de qualquer ação que envolva `main`, peça confirmação explícita e imediata
de que o usuário deseja a ação e autoriza publicar uma versão estável. Isso
inclui trocar para ou atualizar `main`, abrir PR para ela, merge, commit, push,
tag, release ou deploy de produção. Não infira essa confirmação de autorização
anterior para implementar, commitar ou enviar à `develop`. Nunca faça commit ou
push direto em `main`. Releases são promovidas por PR de `develop` para `main`.

Proteções recomendadas, a alterar somente com autorização explícita:

- `main`: PR com aprovação do CODEOWNER, CI verde, conversas resolvidas,
  origem em `develop`, bloqueio de force push e exclusão.
- `develop`: PR, CI verde, conversas resolvidas, bloqueio de force push e exclusão.
- Branch atualizada antes do merge quando o custo de novo CI for aceitável e
  exclusão automática da branch após merge.

Confirme os nomes reais dos checks antes de torná-los obrigatórios. Merge e
deploy permanecem ações separadas da validação e da abertura de PR.

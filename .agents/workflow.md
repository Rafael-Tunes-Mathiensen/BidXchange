# Fluxo para alterações

Este é o fluxo oficial, compartilhado e versionado do BidXchange. Ele substitui
a antiga skill pessoal; não exige instalação de skills nem scripts fora do
repositório.

## Antes de escrever

1. Confira `git status --short --branch` e preserve mudanças preexistentes. Se
   houver sobreposição material com o pedido, explique o conflito antes de editar.
2. Traduza o pedido em comportamento esperado e critérios de aceite observáveis.
   Classifique-o como `feat`, `fix`, `refactor`, `docs`, `test`, `chore` ou `perf`.
   Identifique riscos de banco, autorização, interface, tempo real, configuração,
   dependências e deploy. Pergunte somente por decisões que não possam ser
   derivadas do pedido ou do repositório.
3. Antes de editar ou criar a branch, cumpra o [registro no Trello](trello.md).
   Para criar ou trocar branch, commitar ou entregar no GitHub, siga o
   [guia de Git e GitHub](github-workflow.md).
4. Use o [mapa de contexto](context/map.md), leia os documentos relacionados e
   inspecione a implementação e os testes existentes antes de propor abstrações.

## Implementação e cobertura

Faça a menor mudança coesa que satisfaça o pedido, salvo refatoração ou
reformulação ampla explicitamente solicitada. Não acrescente alterações alheias.
Quando mudar comportamento, inclua ou atualize os testes que exercitem seu risco
principal, inclusive estados inválidos e acesso negado quando aplicáveis.

- Domínio, persistência, autorização e transações: siga [backend](context/backend.md).
- Interface, assets e inspeção no navegador: siga [frontend](context/frontend.md).
- Banco, configuração, realtime e deploy: siga [operações](context/operations.md).

## Validação em camadas

Execute primeiro os testes diretamente relacionados. Para Django, use
`python manage.py test <label.do.teste>`; para JavaScript, execute o arquivo de
teste relacionado com `node --test <caminho.do.teste>`. Depois, na raiz:

```powershell
python .agents/check.py quick
python .agents/check.py full
```

Use `quick` durante o trabalho e `full` antes da entrega quando o ambiente
permitir. Consulte os perfis e pré-requisitos no [README](README.md). O gate
completo cobre integridade do diff, Django checks, migrations pendentes,
`collectstatic` em dry-run, Ruff, distribuição Bootstrap, Stylelint, sintaxe
JavaScript, testes do harness e suítes Django/JavaScript. Não rode checks de
desenvolvimento em banco remoto ou ambiente de produção; preserve as proteções
do verificador. Execute checks de produção somente em ambiente seguro e adequado.

Não afirme que uma etapa passou sem executá-la. Se algo não puder rodar, registre
comando, causa e risco residual. O gate automatizado não substitui inspeção real
de alterações visuais ou interativas; veja o guia de frontend.

## Revisão e pull requests

Revise `git diff --check`, `git diff --stat`, o diff completo e
`git status --short`. Confirme critérios de aceite, convenções do Django e do
projeto, ausência de segredos, artefatos gerados, logs de depuração, placeholders
e mudanças fora do escopo. Confira migrations, documentação e `.env.example`
quando aplicáveis, sem alterar migrations já aplicadas. Revise clareza,
ortografia, gramática e acentuação em textos, documentação, commits e PRs.

No [template de PR](../.github/pull_request_template.md), **Evidências** contém
exclusivamente screenshots/imagens de alterações visuais. Sem mudança visual,
deixe a seção em branco. Identifique tela, estado e viewport das imagens. Se
não houver ferramenta ou ambiente para captura, solicite anexos manuais; nunca
invente imagens, anexos ou links. Testes, logs, links e comandos pertencem à
seção **Validação**, inclusive quando justificam a ausência de evidência visual.
Marque somente checkboxes efetivamente verificados. Sempre sincronize a branch
com a `develop` atual antes de liberar uma PR e ao entrar ou retomar uma branch
após atualizações em `develop`; envie a versão atualizada e aguarde seus checks
obrigatórios. Após o merge, confirme a integração em `develop`, atualize-a e
exclua a branch de trabalho local e remota, preservando trabalho não integrado.
Base, atribuição, CI, autorização e os procedimentos de sincronização e limpeza
seguem o [guia de Git e GitHub](github-workflow.md).

## Entrega

Informe de forma concisa:

- comportamento entregue, decisões e arquivos ou áreas alteradas;
- código e URL do cartão, quadro/lista e membro atribuído;
- comandos executados e resultados, limitações e validações manuais pendentes;
- migrations, configurações e riscos relevantes;
- estado Git e próximo passo no GitHub, sem afirmar commit, push, PR, integração
  ou publicação que não tenham ocorrido.

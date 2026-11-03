# Registro de alterações no Trello

Antes de editar arquivos ou criar uma branch de trabalho, localize ou crie o
cartão do pedido e atribua-o à pessoa responsável. Pedidos de alteração que
autorizem este workflow incluem esse registro; consultas conceituais e inspeções
somente leitura não exigem mutações no Trello.

## Quadro e formas de acesso

O quadro oficial é [Metodologia Ageis](https://trello.com/b/IIEeC3KI/metodologia-ageis).
Comece por ele e restrinja a pesquisa a esse quadro antes de considerar outro.

- Identificador curto: `IIEeC3KI`.
- ID completo do quadro: `6a8ed9e53d3df73f6507af4c`.
- ID da área de trabalho: `6a8ed76208e5348a19941b75`.
- Para conectores que exigem ARI:
  `ari:cloud:trello::board/workspace/6a8ed76208e5348a19941b75/6a8ed9e53d3df73f6507af4c`.

Confirme que o recurso encontrado corresponde ao projeto; um ID ou uma URL
armazenados não substituem a verificação do quadro acessado.

Use o conector quando funcionar. Se estiver indisponível ou retornar recurso
inexistente, falta de acesso ou listas vazias incompatíveis com o acesso conhecido,
use o navegador autenticado. Pode tentar o ID completo para descartar falha de
resolução da URL; não repita indefinidamente a mesma consulta. Se a falha do
conector já foi confirmada na sessão, siga diretamente pelo navegador.

No navegador, confirme o quadro, a conta autenticada e o acesso aos cartões.
Ser convidado da área de trabalho e membro do quadro não significa ser seu dono
ou administrador, nem comprova falta de acesso. Não altere visibilidade, papéis
ou permissões para contornar um erro de integração. Não conclua a causa de uma
falha a partir de uma mensagem genérica do conector.

Se nenhum meio permitir acessar e registrar o cartão, interrompa antes das
edições e explique o bloqueio concreto, solicitando conexão ou acesso necessário.
Não simule o cartão nem substitua o Trello por um arquivo local.

## Localizar, registrar e atribuir

1. Procure um cartão pelo objetivo, domínio e critérios de aceite, sem depender
   de igualdade literal de título. Reutilize-o somente se o escopo coincidir;
   quando for o cartão de acompanhamento já acordado para o trabalho, registre
   nele o novo escopo autorizado. Se houver vários candidatos plausíveis, peça
   indicação em vez de escolher arbitrariamente.
2. Se não houver cartão correspondente, confira o padrão de códigos e o maior
   código válido entre cartões ativos e arquivados. Use o próximo código,
   preservando o formato existente. No quadro, o padrão é
   `[NNN] - [TÍTULO SUCINTO EM MAIÚSCULAS]`. Não confunda o número da URL do
   cartão com esse código. Se quadro, lista ou código forem incertos, peça
   orientação antes de criar.
3. Escolha a lista conforme a organização atual do quadro e a fase real do
   trabalho. A descrição deve seguir o padrão existente de Informações Gerais,
   Componentes e Comportamento, incluindo contexto, resultado esperado,
   critérios de aceite, riscos e restrições conhecidos. Não declare concluída
   uma implementação ainda não realizada.
4. Confirme a identidade pelo perfil autenticado e atribua à mesma pessoa
   identificada no segmento `nome` da branch. Não atribua por semelhança incerta;
   se o membro correto não estiver disponível, explique e peça orientação.
5. Preserve descrição e histórico de cartões existentes. Complemente somente
   informações pertinentes ao pedido autorizado. Confirme a gravação e a
   atribuição antes de prosseguir; registre código, URL, quadro/lista e membro
   para a entrega.

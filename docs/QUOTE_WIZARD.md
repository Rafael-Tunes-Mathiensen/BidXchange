# Assistente de criação de cotações

A página `/instituicao/cotacoes/nova/` organiza o preenchimento em três etapas:
pedido, prazos e revisão. A edição de rascunhos
existentes mantém seu formulário atual.

Os controles permanecem no mesmo formulário. O JavaScript valida a etapa antes
de avançar, permite voltar sem apagar valores e apresenta um resumo antes das
ações de salvar rascunho e publicar. Sem JavaScript, os campos e as ações finais
continuam disponíveis em um formulário completo.

## Navegação e apresentação

| Etapa | Conteúdo |
| --- | --- |
| Pedido | Nome, categoria, descrição, quantidade e unidade de medida, incluindo unidade personalizada quando necessária. |
| Prazos | Encerramento das propostas, limite de entrega e urgência. |
| Revisão | Tabela com os dados, atalhos para editar o pedido ou os prazos e ações de salvar rascunho ou publicar. |

Três indicadores com número e nome ficam alinhados acima dos campos. A etapa
atual tem destaque visual e `aria-current="step"`; o texto de status informa sua
posição e nome. Os botões “Voltar” e “Continuar” ficam nas extremidades da
navegação. Os indicadores também permitem mudar de etapa, validando os campos
anteriores antes de avançar. Na revisão, “Continuar” dá lugar às ações finais.

No desktop, os campos relacionados compartilham a mesma linha. Em telas
estreitas, eles se empilham e os indicadores mantêm seus números e nomes.
As dicas e os exemplos ficam em blocos expansíveis; as regras essenciais dos
prazos continuam junto aos campos. A revisão usa uma tabela com rótulos e valores
alinhados, adaptada à largura disponível. A página não utiliza ilustrações. Os erros
aparecem junto ao campo e o primeiro campo inválido recebe foco. Ao trocar de
etapa, o foco vai para seu título, com espaço para o cabeçalho fixo.

## Recuperação do preenchimento

O progresso temporário usa `sessionStorage`, separado por usuário e organização,
com validade de até 24 horas desde a última gravação. Guarda os campos e a etapa
atual, permitindo recarregar ou retornar ao assistente na mesma aba. Fechar a aba,
limpar os dados do navegador ou encerrar esse armazenamento pode remover o
progresso. Ele não substitui um rascunho salvo no banco.

Os registros anteriores de cinco etapas continuam recuperáveis: necessidade,
especificações e quantidade correspondem a Pedido; prazos e revisão mantêm
suas funções no novo fluxo. Os campos e o identificador do preenchimento são
preservados ao converter o registro temporário para a versão 2.

Dados de uma resposta atual a um POST inválido têm prioridade sobre o
armazenamento temporário. Ao retornar pelo histórico a um POST antigo, uma
tentativa mais recente da aba é restaurada antes de qualquer gravação; erros
da resposta antiga só permanecem quando pertencem à mesma versão.
Cada versão do preenchimento recebe um `draftId`, renovado quando
um campo muda e enviado como `wizard_draft_id`. Após salvar o rascunho ou publicar,
o servidor confirma a criação no detalhe da cotação com um token assinado,
independente para cada criação e válido por 24 horas. A confirmação verifica
usuário, organização, cotação e versão do progresso, e seu parâmetro é removido
da URL pelo navegador após o processamento. Essa confirmação limpa
somente o progresso cujo identificador corresponde à versão concluída, sem
apagar um preenchimento mais recente.

Ao voltar pelo histórico do navegador, o assistente reconcilia os campos com o
progresso válido da aba. Se a versão concluída já foi removida e não há outro
preenchimento salvo, ele começa vazio, evitando recuperar os dados concluídos
do cache de navegação. Progresso expirado ou inválido é descartado. A ação
“Limpar preenchimento” também permite começar novamente, com confirmação quando
há dados em andamento. Se o armazenamento estiver indisponível, o assistente
informa a limitação e mantém a navegação entre etapas funcionando.

## Validação e contexto

O contexto da organização é conferido novamente no POST. Se outra aba trocar a
organização ativa durante o preenchimento, a publicação é bloqueada e os valores
são preservados. O identificador enviado pelo formulário não concede acesso.

As validações definitivas continuam nos Django Forms e nos serviços existentes:
categoria ativa, quantidade positiva, unidade personalizada válida e prazos
coerentes. Os limites de encerramento usados no navegador são calculados no fuso
ativo do Django, informado pelo template; a configuração atual é
`America/Sao_Paulo`. Isso mantém a validação antecipada alinhada ao servidor
mesmo quando o navegador usa outro fuso. Nenhuma cotação incompleta é criada ao
avançar etapas. Não há migrations, novas dependências ou variáveis de ambiente.

O encerramento deve ocorrer pelo menos uma hora no futuro e, no máximo, em
30 dias. O campo de data e hora arredonda o mínimo para o primeiro minuto que
atenda à regra. A mesma validação vale para criação e edição de rascunhos,
inclusive sem JavaScript. Horários escolhidos anteriormente não são ajustados
automaticamente: caso deixem de atender ao mínimo, o usuário precisa revisá-los.

Os arquivos de ilustração existentes foram preservados para os outros fluxos
que os utilizam; esta tela deixou de carregá-los.

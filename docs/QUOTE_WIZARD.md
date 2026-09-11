# Assistente de criação de cotações

A página `/instituicao/cotacoes/nova/` organiza o preenchimento em cinco etapas:
necessidade, especificações, quantidade, prazos e revisão. A edição de rascunhos
existentes mantém seu formulário atual.

Os controles permanecem no mesmo formulário. O JavaScript valida a etapa antes
de avançar, permite voltar sem apagar valores e apresenta um resumo antes das
ações de salvar rascunho e publicar. Sem JavaScript, os campos e as ações finais
continuam disponíveis em um formulário completo.

## Navegação e apresentação

| Etapa | Conteúdo |
| --- | --- |
| Necessidade | Nome da cotação e categoria. |
| Especificações | Descrição, requisitos e orientação sobre o que detalhar. |
| Quantidade | Quantidade, unidade de medida e unidade personalizada quando necessária. |
| Prazos | Encerramento das propostas, limite de entrega e urgência. |
| Revisão | Resumo dos dados, atalhos para editar e ações de salvar rascunho ou publicar. |

Cinco indicadores circulares ficam centralizados acima dos campos. A etapa
atual tem destaque visual e `aria-current="step"`; o texto de status informa sua
posição e nome. Os botões “Voltar” e “Continuar” ficam nas extremidades da
navegação. Os indicadores também permitem mudar de etapa, validando os campos
anteriores antes de avançar. Na revisão, “Continuar” dá lugar às ações finais.

No desktop, os campos ficam à esquerda e a ilustração com orientação à direita.
Em telas estreitas, a orientação passa para baixo dos campos e os indicadores
mantêm seus números e nomes acessíveis, mesmo sem os rótulos visuais. Os erros
aparecem junto ao campo e o primeiro campo inválido recebe foco. Ao trocar de
etapa, o foco vai para seu título. As transições respeitam a preferência por
movimento reduzido.

## Recuperação do preenchimento

O progresso temporário usa `sessionStorage`, separado por usuário e organização,
com validade de até 24 horas desde a última gravação. Guarda os campos e a etapa
atual, permitindo recarregar ou retornar ao assistente na mesma aba. Fechar a aba,
limpar os dados do navegador ou encerrar esse armazenamento pode remover o
progresso. Ele não substitui um rascunho salvo no banco.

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

## Ilustrações

SVGs originais obtidos em 05/09/2026 no Storyset, estilo Rafiki, armazenados em
`bidxchange/static/bidxchange/images/quote-wizard/`:

- [Online document](https://storyset.com/illustration/online-document/rafiki)
- [Checklist](https://storyset.com/illustration/checklist/rafiki)
- [Time management](https://storyset.com/illustration/time-management/rafiki)

Os recursos são usados sob a licença gratuita com atribuição descrita nas páginas
de origem. Como esta página de trabalho não possui o rodapé público, o crédito
“Ilustrações por Storyset” aparece discretamente ao final do assistente, com link
para [Storyset](https://storyset.com). As ilustrações são decorativas (`alt=""`);
as orientações permanecem em texto acessível. Os SVGs não foram alterados.

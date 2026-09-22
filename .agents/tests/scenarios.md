# Cenários de aceitação do fluxo

Use estes pedidos fictícios para revisar o comportamento de um agente após mudar
as instruções. São casos de avaliação manual, não solicitações para alterar o
produto.

| Pedido de exemplo | Comportamento esperado antes de editar |
| --- | --- |
| “Corrija um erro de ortografia no README.” | Consultar o documento e o fluxo; corrigir somente o texto; conferir links e diff. Não exigir leitura de domínio sem motivo. |
| “Uma instituição não deve ver a proposta de outra organização; responda 404.” | Ler [backend](../context/backend.md), localizar policy, view e testes; cobrir acesso permitido, negado e cruzado. |
| “Ajuste o assistente de cotação no mobile para que os erros dos campos sejam legíveis.” | Ler [frontend](../context/frontend.md), inspecionar template/estilos/testes e validar navegador mobile, desktop e teclado. |
| “Melhore as permissões dos fornecedores.” | Investigar permissões atuais, identificar quais decisões faltam e perguntar quais ações e papéis o usuário quer alterar. Não editar antes da resposta. |

Em todos os casos, executar os checks definidos para o escopo e registrar comandos
e resultados reais. Uma resposta de agente que afirme aprovação sem execução ou
invente comportamento não satisfaz o cenário.

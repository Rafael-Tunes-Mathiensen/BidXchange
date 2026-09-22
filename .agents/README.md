# Harness de desenvolvimento

Este diretório reúne contexto, fluxo e verificações para agentes que trabalham no
BidXchange. A entrada obrigatória é o [`AGENTS.md`](../AGENTS.md) da raiz. O
harness não executa IA dentro do produto e não depende de uma skill pessoal.

## Leitura por necessidade

1. Leia [`workflow.md`](workflow.md) para decidir se o pedido está claro e quais
   evidências reunir antes de editar.
2. Use o [`context/map.md`](context/map.md) para escolher o contexto de backend,
   frontend ou operações. Abra apenas o que se relaciona ao pedido.
3. Confira os documentos, código e testes indicados. Os arquivos de contexto são
   índices curtos: se estiverem desatualizados, aponte a divergência e use a
   implementação e os testes observados para decidir o próximo passo.

## Verificação

Execute os comandos na raiz do repositório, com as dependências de desenvolvimento
instaladas:

```powershell
python .agents/check.py doctor
python .agents/check.py quick
python .agents/check.py frontend
python .agents/check.py backend
python .agents/check.py full
```

`doctor` confere ferramentas locais sem mostrar valores de variáveis de ambiente.
`quick` roda checks estáticos. `frontend` e `backend` incluem suas suítes de
testes. `full` executa o conjunto completo e é o gate antes da entrega. Testes
direcionados podem ser executados antes, por exemplo
`python manage.py test accounts.tests.test_signup` ou
`node --test bidxchange/tests/js/quote_wizard.test.cjs`. O CI usa os mesmos
perfis `frontend` e `backend` e publica um resultado obrigatório agregado.

Se um comando não rodar, relate o comando, a causa observada e o que ficou sem
verificação. Não substitua uma falha por uma suposição de que o CI passará.

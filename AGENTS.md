# Instruções para agentes no BidXchange

Leia este arquivo antes de analisar, alterar ou validar o repositório. Estas
instruções valem para qualquer agente, independentemente da ferramenta usada.

## Projeto em poucas linhas

O BidXchange é uma plataforma de cotações para instituições de ensino. Uma
instituição publica uma necessidade, fornecedores apresentam propostas e a equipe
compara as condições antes de registrar a escolha. O produto usa Django 6 com
páginas renderizadas no servidor. `accounts` cuida da experiência pública,
identidade e organizações; `bidxchange` contém o produto autenticado. `config`
configura o site. Leia [PRODUCT.md](PRODUCT.md) e
[a arquitetura](docs/ARCHITECTURE.md) somente quando a tarefa precisar de mais
detalhes.

## Antes de editar

1. Leia o [fluxo de trabalho](.agents/workflow.md) e consulte o
   [mapa de contexto](.agents/context/map.md) para abrir apenas as referências
   relacionadas ao pedido.
2. Confira `git status --short --branch`, o código e os testes afetados. Preserve
   alterações preexistentes e não deduza o comportamento apenas pelo nome de um
   arquivo ou por memória.
3. Defina o comportamento esperado e como verificá-lo. Se uma ambiguidade que
   não pode ser resolvida pelo repositório puder mudar o resultado, pergunte ao
   usuário **antes de editar**. Enquanto isso, faça somente investigação.
4. Separe fatos observados, inferências e dúvidas. Ao relatar uma conclusão,
   indique o arquivo, teste ou comando que a sustenta. Nunca afirme que um check
   passou sem executá-lo.

## Limites permanentes

- Preserve os dois apps Django, seus labels, migrations aplicadas, namespaces de
  URL e nomes de tabelas. Não edite `staticfiles/` nem artefatos gerados à mão.
- Regras de domínio ficam em models, forms, policies, selectors e services;
  views adaptam HTTP. Autorização deve ser conferida no servidor e por organização.
- Não exponha segredos nem use dados ou credenciais de produção em testes locais.
- Use os checks de [.agents/check.py](.agents/check.py) e testes proporcionais à
  mudança; execute `python .agents/check.py full` antes de entregar. Uma falha ou
  etapa não executada deve ser descrita com sua causa e risco residual.
- Não crie commit, push, PR, merge ou deploy sem autorização compatível com o
  pedido. A `main` recebe apenas PR de promoção da `develop`. Ao criar branch,
  identifique a pessoa real responsável, nunca o agente.

O [guia do harness](.agents/README.md) explica seus arquivos e comandos.

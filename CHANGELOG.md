# Histórico de versões

## Não publicado

## 3.0.0 — 2026-12-02

- Encerra automaticamente, como "Encerrada sem escolha", as cotações abertas
  cujo prazo terminou há mais de `QUOTE_DECISION_WINDOW_DAYS` dias (padrão: 30),
  com tarefa agendada diária, comando `close_expired_quotes`, auditoria e aviso
  à instituição e aos fornecedores.
- Permite anexar um arquivo opcional (PDF, PNG, JPG ou TXT de até 2 MB) aos
  chamados de suporte, validado pelo conteúdo e disponível apenas ao
  solicitante e à equipe BidXchange.
- Apresenta ao fornecedor as avaliações recebidas, com nota média, total e
  comentários das instituições (RF17).
- Adiciona à administração a consulta de usuários e organizações, com filtros,
  vínculos e histórico de ações registrado em auditoria.
- Restaura o catálogo padrão de categorias (as 13 categorias de 0002, 0004 e
  0008), que deixou de aparecer na criação de cotações. A migration recria só
  as categorias ausentes e não altera as existentes.
- Ajusta o visual da tela de convidar fornecedor, que passa a usar o cartão de
  formulário das demais telas, com espaçamento interno e largura proporcional.
- Alinha os botões de ação no cabeçalho das telas de detalhe da cotação e da
  proposta: no computador, ficam em uma única linha com a mesma altura; no
  celular, em duas colunas, com o botão restante ocupando a largura toda.
- Adiciona o comando `seed_demo_data`, que cria fornecedores fictícios e um
  cenário de demonstração (cotação concluída com chat e avaliação, cotação
  aberta com propostas e rascunho) para uma instituição existente. O build da
  Vercel o executa somente quando `DEMO_SEED_INSTITUTION_EMAIL` está definida.
- Permite ao comando `seed_demo_data` usar um fornecedor já cadastrado como
  vencedor (`DEMO_SEED_WINNER_SUPPLIER_EMAIL`) e, quando uma conta não tem o
  vínculo esperado, descrevê-la no log sem gravar dados nem falhar o build.

### Atualização

A atualização desde a 2.5.0 aplica as migrations `bidxchange` 0011 e 0012. Confira o
backup do PostgreSQL e siga o [guia de implantação](docs/VERCEL_DEPLOY.md) para
aplicar as migrations com `migrate_release`. Opcionalmente, defina
`QUOTE_DECISION_WINDOW_DAYS`; o novo cron `/api/cron/close-expired-quotes/` usa
o `CRON_SECRET` já configurado.

## 2.5.0 — 2026-12-01

- Permite que a equipe administrativa ative e suspenda contas. A suspensão
  revoga as sessões existentes.
- Adiciona filtros, histórico e exportação em CSV UTF-8 aos relatórios
  administrativos.
- Permite que instituições convidem fornecedores por e-mail, com expiração do
  link, limite de envios e registro em auditoria.
- Permite prorrogar o prazo de cotações publicadas e apresenta o histórico
  de cotações conforme o perfil da organização.
- Amplia a cobertura automatizada de requisitos e atualiza as evidências
  de privacidade e auditoria.

### Atualização

A atualização desde a 2.0.0 aplica as migrations `accounts` 0016 e 0017 e
`bidxchange` 0010. Confira o backup do PostgreSQL e siga o
[guia de implantação](docs/VERCEL_DEPLOY.md) para validar os dados e aplicar
as migrations com `migrate_release`.

## 2.0.0 — 2026-11-03

Primeira versão oficial do BidXchange. As versões 1.x permanecem preservadas
como histórico de desenvolvimento anterior ao lançamento oficial.

- Consolida o fluxo de cotações, propostas, comparação, votação e negociação
  privada entre instituições de ensino e fornecedores.
- Reformula o envio de propostas e simplifica a criação e os prazos das cotações.
- Adiciona critérios de decisão à comparação de propostas e corrige o cálculo
  da melhor oferta conforme as preferências da instituição.
- Amplia o cadastro de fornecedores por categoria, com solicitação e aprovação
  de novas categorias, e integra a consulta de endereço por CEP.
- Melhora a gestão da equipe, a apresentação dos cargos e permissões e as ações
  sobre fornecedores favoritos.
- Torna o envio de e-mails resiliente com fila persistente e novas tentativas.
- Compartilha limites de autenticação entre instâncias, encerra WebSockets de
  sessões inválidas e oferece recuperação amigável para erros de CSRF.
- Adiciona limpeza de contas inativas, serializa migrations no deploy e ajusta
  o entrypoint ASGI e o pooling PostgreSQL na Vercel.
- Corrige layouts públicos, atualiza dependências frontend e consolida o
  harness de desenvolvimento e integração contínua.

### Atualização

A atualização desde a 1.3.0 inclui as migrations `accounts` 0012 a 0015 e
`bidxchange` 0007 a 0009. Faça backup do banco e siga
[docs/VERCEL_DEPLOY.md](docs/VERCEL_DEPLOY.md) para validar os dados e aplicar
as migrations com `migrate_release`.

Na Vercel, configure `DATABASE_URL` com pooling transacional e
`DATABASE_MIGRATION_URL` com conexão direta, obrigatória em Production e Preview.
Confira `CRON_SECRET`, a limpeza de contas pendentes e o processamento da fila
de e-mails, além das variáveis de e-mail e outbox descritas em `.env.example` e
[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Em produção, mantenha Redis com TLS
quando `ENABLE_REALTIME=true`.

## 1.3.0 — 2026-09-25

- Pagina cotações, propostas e notificações, preservando a navegação entre páginas.
- Revoga conexões WebSocket de usuários removidos da equipe.
- Corrige falhas ao criar e encerrar cotações em produção e inclui `channels-redis` nas dependências de produção.
- Padroniza os bloqueios transacionais ao atualizar propostas.
- Corrige o alinhamento do convite de membros e associa instruções e erros aos campos dos formulários.

### Atualização

Não há novas migrations. O deploy deve instalar `channels-redis==4.3.0` a partir de `requirements.txt`. Em produção, mantenha Redis com TLS quando `ENABLE_REALTIME=true`; Preview e desenvolvimento permanecem sem WebSocket. Siga [docs/VERCEL_DEPLOY.md](docs/VERCEL_DEPLOY.md).


## 1.2.0 — 2026-09-22

- Guia a criação de cotações em etapas, com progresso persistido no navegador,
  validação por etapa e retomada segura de rascunhos.
- Padroniza a interface pública e autenticada com Bootstrap 5.3.8 local e
  reorganiza os arquivos estáticos por namespace.
- Impede acesso cruzado a rascunhos, preserva votos ao remover membros e aceita
  fornecedores com nomes iguais nas votações sem confundir as propostas.
- Limita o carregamento do histórico do chat e remove a rota pública do Django
  Admin.
- Melhora os fluxos de cadastro e confirmação de e-mail, inclusive o
  redirecionamento de contas pendentes e o bloqueio de contas suspensas.
- Atualiza a base do projeto para Django 6.1.1.
- Alinha a documentação ao estado atual do projeto, torna as instruções
  compatíveis com qualquer agente de IA e vincula a autoria à pessoa real
  responsável pela alteração.
- Restringe o realtime à produção e exige Redis com TLS quando o recurso está
  habilitado, mantendo desenvolvimento e Preview sem WebSocket.
- Remove relatórios documentais e artefatos obsoletos.

### Atualização

A versão inclui as migrations `bidxchange` 0005 e 0006. Antes de publicar,
confirme que os participantes das votações pertencem à organização correta e
que cada proposta aparece no máximo uma vez por votação. O deploy também exige
configuração segura de produção e Redis com TLS quando o realtime estiver
habilitado. Siga o fluxo documentado em
[docs/VERCEL_DEPLOY.md](docs/VERCEL_DEPLOY.md).

## 1.1.1 — 2026-09-11

- Guia a criação de cotações em etapas, com progresso persistido no navegador,
  validação por etapa e retomada segura de rascunhos.
- Padroniza a interface pública e autenticada com Bootstrap 5.3.8 local,
  preservando o design editorial, a acessibilidade e o funcionamento sem CDN.
- Melhora a página de confirmação de e-mail e a continuidade do cadastro.
- Adiciona verificação front-end ao cadastro, mantendo os formulários Django
  como fonte definitiva das regras.
- Amplia a cobertura automatizada do assistente de cotação, dos componentes de
  interface e dos fluxos de cadastro.

### Atualização

A versão não acrescenta migrations nem novas variáveis de ambiente. O frontend
passa a usar os artefatos Bootstrap versionados em `static/ui/vendor/bootstrap/`;
eles devem permanecer sincronizados com as fontes em `frontend/ui/`. Siga o
fluxo de produção documentado em
[docs/VERCEL_DEPLOY.md](docs/VERCEL_DEPLOY.md).

## 1.1.0 — 2026-09-05

- Separa consultas reutilizáveis e workflows de cadastro, convites, perfil,
  equipe, cotações, propostas, conversas e suporte.
- Testa rollback de operações, consumo de tokens e eventos após commit; o
  aceite de convite revalida se a conta permanece ativa.
- Abre e marca notificações por POST protegido por CSRF.
- Preserva a digitação no chat durante atualizações da lista de conversas.
- Melhora contraste, formulários de data/hora e consultas do Django Admin.
- Inclui as melhorias acumuladas de telefone, textos, cadastro e páginas de
  erro desde a versão oficial 1.0.0.

### Atualização

A publicação inclui as migrations já integradas em `develop`: `accounts`
0009 a 0011 e `bidxchange` 0003 e 0004. A refatoração de serviços não acrescenta
migrations ou variáveis de ambiente. Siga o fluxo de produção documentado em
[docs/VERCEL_DEPLOY.md](docs/VERCEL_DEPLOY.md).

O build de produção verifica telefones acima do limite e colisões de nomes de
categorias antes das migrations pendentes. Essa verificação não altera dados;
incompatibilidades interrompem o build para ajuste assistido.

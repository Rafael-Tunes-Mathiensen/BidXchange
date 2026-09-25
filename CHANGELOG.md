# Histórico de versões

## Não publicado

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

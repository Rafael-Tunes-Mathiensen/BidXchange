# Auditoria e aprimoramento da suíte de testes

Data: 24/11/2026. Base auditada: `34853e0be3e2a69a70e77c2596657f6cd548a64d`
(`origin/develop`). Cartão [086](https://trello.com/c/RYo1AFWj), quadro
Metodologia Ageis / Revisão, atribuído a Rafael Tunes Mathiensen.

## A. Diagnóstico inicial

O projeto possui dois apps Django com templates renderizados no servidor:
`accounts` cuida de identidade, cadastro, organizações, vínculos, convites,
verificação e outbox; `bidxchange` contém cotações, propostas, votação, chat,
notificações, suporte e administração interna. `config` configura o site.
Models concentram invariantes/constraints, forms validam entrada, policies
autorizam, selectors consultam, services coordenam transações e views adaptam
HTTP. Não foram encontrados serializers ou Django REST Framework.

Ferramentas existentes: Django `TestCase`, `SimpleTestCase`, `TransactionTestCase`,
cliente HTTP e ASGI/Channels; `unittest.mock`; PostgreSQL real para constraints,
locks e migrations; Node `node:test`/`node:assert` e jsdom para JavaScript.
Não há pytest, factories externas, cobertura configurada ou navegador E2E no CI.
As fixtures são criadas pelo próprio ORM; SMTP, CEP e canais têm substituições
controladas em testes específicos.

A estrutura é ampla e já cobre regressões importantes: multitenancy, CSRF,
limites distribuídos de autenticação, auditoria, rollback, publicação após commit,
paginação e migrations históricas. A existência desses testes não demonstra
sozinha que todas as regras ou integrações estejam cobertas.

## B. Testes existentes

Inventário da base: **348 métodos Django em 37 arquivos, 5 testes do harness
em um arquivo e 67 itens JavaScript em sete arquivos: 420 itens executáveis**.
Os itens JS incluem 63 testes no topo e quatro subtestes dinâmicos; loops e
`subTest` Python não foram somados como novos métodos. Helpers e `__init__.py`
não entram na contagem. `.agents/tests/scenarios.md` contém exemplos manuais do
workflow, não testes executáveis do produto.

Legenda: U = unidade/validação isolada; I = integração com ORM/HTTP; T = transação,
concorrência ou migration; D = DOM simulado. Os tipos podem coexistir no arquivo.

### Accounts

Todos os caminhos abaixo partem de `accounts/tests/`.

| Arquivo | Nº inicial | Tipo | Cenários e regras exercitados |
| --- | ---: | --- | --- |
| `test_addresses.py` | 10 | U/I/T | Endereços dos dois perfis, normalização, CEP/UF inválidos, edição manual, cache/timeout/limite/erro do provedor, migration preservando dados. |
| `test_cleanup.py` | 6 | I | Pendente com três dias, fronteira temporal, contas recentes/suspensas, organização compartilhada/com atividade, cron autorizado e negado. |
| `test_email_outbox.py` | 8 | I/T | Commit/rollback, SMTP indisponível, backoff, teto de tentativas, lease vencido, purge e convite. |
| `test_login_security.py` | 2 | I | Limite após falhas e limpeza no sucesso. |
| `test_models.py` | 6 | I | UUID/hash, telefone obrigatório, owner ativo único, superuser/bootstrap e bloqueio fora de DEBUG. |
| `test_release_data.py` | 4 | T | Preflight sem escrita/PII, dados incompatíveis, nomes personalizados, migration aplicada e banco novo. |
| `test_release_migrations.py` | 8 | T | Advisory lock entre processos, espera/liberação, falhas, commits intermediários, expansão compatível, timeout e transação externa. |
| `test_service_workflows.py` | 12 | I | Cadastro/rollback, convite existente/novo, usuário errado/inativo, confirmação única/expirada/suspensa e e-mail organizacional. |
| `test_shared_authentication_limits.py` | 9 | I/T | Janela fixa, expiração exata, normalização/origem, valores zero, falha de banco, cleanup e disputa por slots entre threads/processos. |
| `test_signup.py` | 18 | I | Cadastro/ativação/reuso, aceite legal, HTML/JSON, e-mail pendente/existente/suspenso, máscaras/erros e conta sem organização. |
| `test_supplier_categories.py` | 13 | I | Categorias múltiplas/Outros, categoria ausente/inativa, instituição ignora campos, alteração pelo owner e rejeição sem permissão. |
| `test_transactional_emails.py` | 3 | I | Reset envia texto/HTML, endereço desconhecido neutro e limite de mensagens. |
| `test_ui_forms.py` | 7 | U | ARIA/IDs, fieldset, widgets, valores/constraints, escape e mensagens. |

### Produto e configuração

Caminhos sem outro prefixo partem de `bidxchange/tests/`.

| Arquivo | Nº inicial | Tipo | Cenários e regras exercitados |
| --- | ---: | --- | --- |
| `account/test_team_management.py` | 20 | I | Papéis, contexto organizacional, perfil, confirmação de e-mail, convites, ativação/remoção, administração e acesso negado. |
| `chat/test_views.py` | 7 | I | Mensagem/notificação/auditoria, usuário externo e outra organização, cursor sem lacunas em datas iguais, limites de consulta e template. |
| `core/test_category_requests.py` | 17 | I | Solicitação, aprovação/rejeição/colisão, e-mail, resposta/fechamento e autorização staff/fornecedor. |
| `core/test_dashboard.py` | 7 | U/I | Pluralização, dashboard/template/URL por perfil, acesso cruzado e redirects. |
| `core/test_notification_read.py` | 7 | I | GET/HEAD sem escrita, CSRF, POST idempotente, destinatário/tenant, destino inseguro e formulário. |
| `core/test_poll_status.py` | 2 | U | Votação futura e expirada. |
| `core/test_service_workflows.py` | 2 | I | Rollback de perfil e suporte se auditoria falhar. |
| `core/test_views.py` | 30 | I | Páginas públicas/legais, headers/erros/health, navegação/login, notificações, staff e logout por POST. |
| `proposals/test_amount.py` | 3 | I | Moeda BR/canônica exata, zero/negativo/malformado/excessivo e formatação inicial. |
| `proposals/test_decision_criteria.py` | 11 | I | Ranking, elegibilidade, limite, critérios persistidos, auditoria, seleção, CSRF e permissões. |
| `proposals/test_flow.py` | 3 | I | Feedback acessível, proposta elegível e jornada cotação → proposta → votação → seleção → chat. |
| `proposals/test_models.py` | 1 | I | Constraint de uma proposta ativa por fornecedor/cotação. |
| `proposals/test_views.py` | 21 | I | Wizard, moeda, HTML/JSON, prazo, comparação, confirmação/critério inválido, papéis, cotação indisponível e recuperação CSRF. |
| `quotes/test_engagement_views.py` | 8 | I | Votos, remoção idempotente/auditada de favorito, fornecedor inativo, isolamento, método e redirect externo. |
| `quotes/test_forms.py` | 5 | I | Unidade customizada, quantidade, prazo mínimo de uma hora, sem máximo e arredondamento do mínimo HTML. |
| `quotes/test_poll_options.py` | 7 | I/T | Título, fornecedores homônimos, opções únicas e migration preservando opções/votos. |
| `quotes/test_wizard.py` | 26 | I | Cadastro/rascunho, papéis, organização ativa, contexto assinado/adulterado/expirado, falha e fallback sem JS. |
| `test_admin_querysets.py` | 1 | I | Changelists com relações e orçamento de consultas. |
| `test_date_widgets.py` | 5 | U | Datas HTML, preservação de entrada inválida, datas impossíveis e datetime local. |
| `test_pagination.py` | 4 | I | Vazio/fora de faixa, limite 25/26, ordenação estável e isolamento. |
| `test_realtime.py` | 9 | T | ASGI, sessão/logout/expiração/senha alterada, membership revogada, heartbeat e commit. |
| `test_requirements_coverage.py` | 21 | I | Listagens isoladas, oportunidades, propostas próprias, encerramento, avaliação 1–5, indicadores, senha e favoritos. |
| `test_service_transactions.py` | 9 | T | Locks por cotação, revalidação após espera, isolamento entre negócios, rollback e publicação após commit. |
| `config/tests/test_settings.py` | 16 | U | Subprocessos de configuração e mocks do build: ambiente, segredo, hosts, pooling, ASGI, ordem/falhas de build/migration. |

### JavaScript e harness

Os testes DOM usam HTML sintético e executam o JavaScript do projeto.

| Caminho | Nº inicial | Tipo | Cenários |
| --- | ---: | --- | --- |
| `bidxchange/tests/js/notification_read.test.cjs` | 3 | D | POST/CSRF, escape, dismiss, URL externa/inválida/com credenciais e fallback sem token. |
| `bidxchange/tests/js/proposal_wizard.test.cjs` | 12 | D | Moeda/cursor, validação, revisão, prazo/preço, erros HTML/JSON/rede/CSRF e retry; inclui quatro filhos. |
| `bidxchange/tests/js/quote_wizard.test.cjs` | 25 | D | Navegação/ARIA, storage isolado/corrompido/expirado, fusos/prazos, publicação/rascunho, confirmação e histórico. |
| `bidxchange/tests/js/realtime.test.cjs` | 11 | D | Heartbeat, atualização de regiões, preservação de formulário/foco/scroll e falhas. |
| `bidxchange/tests/js/signup_address.test.cjs` | 8 | D | Máscaras, rascunho sem senha, lookup/resposta obsoleta, CEP e feedback. |
| `bidxchange/tests/js/signup_supplier_categories.test.cjs` | 6 | D | Etapas/Enter, seleção obrigatória, rascunho e retorno por erro do backend. |
| `bidxchange/tests/js/team.test.cjs` | 2 | D | Ajuda/foco, painel único e Escape. |
| `.agents/tests/test_check.py` | 5 | U | Plano quick, falha interrompe sequência, SHA inválido, links e template de PR. |

O CI já existe em `.github/workflows/django.yml`: frontend em Node 24.15.0,
backend em Python 3.12/3.13/3.14 com PostgreSQL 18 e gate agregado
`harness/required`. Executa os perfis do verificador em pushes/PRs para
develop/main. Não foi necessário criar outro pipeline ou framework.

## C. Resultados da execução inicial

| Suíte | Encontrados/executados | Aprovados | Falhas | Ignorados | Tempo |
| --- | ---: | ---: | ---: | ---: | ---: |
| Django, dependências fixadas | 348 | 348 | 0 | 0 | 165,136 s |
| JavaScript | 67 | 67 | 0 | 0 | 7,512 s |
| Harness | 5 | 5 | 0 | 0 | 0,036 s |

A primeira tentativa encontrou PostgreSQL parado e usou o Python disponível
com Django 6.0.7. Após iniciar o container local, essa execução também aprovou
348 testes em 149,266 s; ela não é a referência de comparação. Foi criado um
virtualenv separado com `requirements/development.txt` (Django 6.1.1) e repetida
a baseline em checkout imutável da base acima. Nenhum `.env` foi copiado.

Os testes usam bancos locais `test_bidxchange_audit_*`, criados/removidos pelo
runner. Avisos 400/403/404/405/422/503 e exceções simuladas fazem parte dos
cenários negativos; não equivalem a falhas do runner. Não houve defeito de
produção comprovado pela baseline nem dependência externa indispensável indisponível.

## D. Problemas e lacunas identificados

1. **Falsos positivos possíveis:** o teste de envio após encerramento verificava
   só ausência da proposta; um payload inválido produziria o mesmo resultado.
   A avaliação verificava somente o estado final, sem comprovar a primeira
   gravação e a atualização da mesma linha. Proposta alheia aceitava 403 ou 404
   indiscriminadamente, sem verificar conteúdo exposto.
2. **Lacunas de domínio:** o assistente cobria GET da edição, mas não o POST
   persistido/publicação, adulteração de ownership ou ausência de efeitos em
   edições negadas. Faltavam regressões dedicadas para vários relacionamentos
   cruzados e constraints numéricas/temporais reais do banco.
3. **Seleção e histórico:** o fluxo feliz existente não demonstrava rejeição dos
   concorrentes preservando versões históricas, cadeia de múltiplas substituições
   e ausência de conversa/notificação/auditoria após seleção negada.
4. **Autenticação:** recuperação de senha parava no envio do e-mail, sem consumir
   o link real pela rota/template/outbox do projeto, nem provar expiração e reuso.
5. **Fragilidade de relógio:** o heartbeat JS alterava uma string do fonte para
   acelerar o relógio e esperava 10 ms reais. Também não verificava o efeito da
   resposta recebida. Reformatar o fonte ou variar o agendamento poderia quebrá-lo.
6. **Proteções operacionais:** o harness não tinha regressões para bloqueio de
   banco remoto/deploy, precedência de ambiente, redação de segredos e composição
   das suítes dos perfis.

Lacunas residuais: expiração/revogação de convites, rotação/cooldown de confirmação
de e-mail organizacional, disputa entre workers da outbox, endpoints cron de
envio de e-mail e fronteiras adicionais do ranking. `config/tests/test_settings.py`
herda parte do ambiente e seus subprocessos não têm timeout; o teste denominado
secure settings verifica somente parte das opções de segurança. Não se recomenda
remover a herança de ambiente indiscriminadamente: testes multiprocesso precisam
receber a conexão de banco de testes correta.

Não foram encontrados testes vazios ou duplicatas que justificassem remoção.
Repetições entre HTTP e serviço verificam contratos diferentes. Há duplicação
localizada de dados de cadastro, contratos HTML/CSS acoplados ao markup e queries
fixas do Admin que podem exigir manutenção após atualização do framework.
O nome de um teste de telefone sugere E.164, mas valida principalmente vazio e
limites; merece um teste com número inválido não vazio e internacional válido.

`TestCase` e `TransactionTestCase` fornecem isolamento de banco; testes de migration
restauram o esquema e concorrentes fecham conexões. O mixin de e-mail imediato
usa cleanup e simula intencionalmente o commit; os testes próprios da outbox
cobrem o timing real. Alguns testes JS de signup fecham o DOM apenas no fim do
corpo: `t.after`/`finally` também no caminho de falha seria mais robusto.

As regressões de autorização verificam 403/404, dados não expostos e ausência de
efeitos persistidos. Nenhuma vulnerabilidade nova foi confirmada nesta auditoria;
isso não constitui prova de ausência de vulnerabilidades. `full_clean()` valida
relações no Python; não transforma todas essas relações em constraints de banco.

## E. Melhorias realizadas

Sem alteração de código de produção, migrations ou dependências versionadas:

| Arquivo | Alteração | Problema evitado |
| --- | --- | --- |
| `accounts/tests/test_password_reset.py` | 7 testes novos | Link real, usuário correto, GET sem mutação, senha inválida/retry, expiração, adulteração/usuário inexistente, reuso e conta inativa. |
| `bidxchange/tests/quotes/test_lifecycle.py` | 12 testes novos | Edição/publicação autorizada, estado publicado imutável, payload forjado, invalidade sem persistência, seleção negada, concorrentes/histórico e cadeia supersedes. |
| `bidxchange/tests/test_domain_integrity.py` | 13 testes novos | Relações válidas/cruzadas em full_clean; constraints de quantidade/data/valor/nota no PostgreSQL, inclusive fronteiras válidas. |
| `bidxchange/tests/test_requirements_coverage.py` | 3 testes fortalecidos | Payload previamente válido e 404 após encerramento; atualização da mesma avaliação; 404 sem dados de proposta alheia. |
| `bidxchange/tests/js/realtime.test.cjs` | 1 teste fortalecido + 2 novos | Relógio controlado nativo do Node, envio no instante correto, resposta, timeout/recuo, revogação 4403 e pagehide sem reconectar. |
| `.agents/tests/test_check.py` | 5 testes novos | Ambiente seguro antes de executar comandos, leitura de configuração, redação sintética e perfis corretos. |

As classes novas de domínio usam a fixture existente e MD5 somente sob
`override_settings` para não repetir hashes caros em cenários sem foco em senha.
Os testes de armazenamento/segurança da senha continuam usando os hashers reais.
O reset executa callbacks de commit capturados e envia para locmem, sem SMTP.
Nenhum teste preexistente foi removido.

Na validação focada inicial houve duas falhas de subtestes do novo cenário de
quantidade zero: a expectativa era erro no campo, mas `QuoteForm` expõe a
CheckConstraint em `__all__`. A expectativa foi corrigida conforme o contrato
real; quantidade textual inválida também foi coberta. O método corrigido passou
(oito combinações em um método). Não houve mudança de produção para acomodá-lo.

Revisão independente: sem defeitos acionáveis nos seis arquivos de testes;
hashes SHA-256 registrados em `docs/agentes/tarefas/86.md`. O revisor executou
13 testes JS de realtime e 10 do harness; a execução Django foi conduzida pelo
responsável principal.

## F. Resultados finais

**459 testes aprovados: 380 Django, 69 JavaScript e 10 do harness**, sem falhas,
ignorados ou cancelados. A suíte passou pelo gate `full`, incluindo system
checks, migrations pendentes, collectstatic em dry-run, Ruff, distribuição
Bootstrap, Stylelint e sintaxe JavaScript. O `quick` também passou.

| Suíte no full | Inicial | Final | Aprovados finais | Falhas/ignorados | Tempo final |
| --- | ---: | ---: | ---: | --- | ---: |
| Django | 348 | 380 | 380 | 0 / 0 | 150,857 s |
| JavaScript | 67 | 69 | 69 | 0 / 0 | 2,812 s |
| Harness | 5 | 10 | 10 | 0 / 0 | 0,024 s |
| Total | 420 | 459 | 459 | 0 / 0 | — |

Não houve regressão observada. A execução adicional de Django para medir a
cobertura também aprovou 380/380 em 150,008 s. Os tempos são medições locais,
com cache e processos concorrentes; não constituem benchmark de desempenho.
Os 53 testes Django novos ou diretamente afetados também passaram com
`--shuffle=86` (40,953 s), sem falhas ou ignorados, verificando outra ordem.

Cobertura medida com coverage.py 7.17.5, instalado apenas no virtualenv temporário:

| Métrica Python | Inicial | Final | Diferença |
| --- | ---: | ---: | ---: |
| Linhas executáveis | 3.797/4.214 (90,10%) | 3.839/4.214 (91,10%) | +42 linhas / +1,00 p.p. |
| Branches | 586/820 (71,46%) | 610/820 (74,39%) | +24 branches / +2,93 p.p. |
| Índice combinado do coverage | 87,07% | 88,38% | +1,31 p.p. |

Exemplos de ganho de branches: models de cotações 19,23% → 65,38%; models de
propostas 61,11% → 83,33%; serviços de cotações 37,50% → 87,50%. A cobertura
continua parcial: restam 375 linhas e 210 branches não executados nesse escopo.

Mesma base de produção, interpretador e comando nas duas medições. Escopo:
`accounts,bidxchange,config`, omitindo `*/tests/*,*/migrations/*`.
Não inclui JS, templates, CSS, scripts de deploy nem harness. A medição não
instrumenta os subprocessos de configuração/migrations, portanto porcentagens
baixas nesses módulos não significam ausência dos respectivos testes.

### Reprodução

Na raiz do checkout de trabalho, com Python e dependências do projeto preparados:

```powershell
python manage.py test accounts.tests.test_password_reset bidxchange.tests.quotes.test_lifecycle bidxchange.tests.test_domain_integrity bidxchange.tests.test_requirements_coverage --noinput
python manage.py test accounts.tests.test_password_reset bidxchange.tests.quotes.test_lifecycle bidxchange.tests.test_domain_integrity bidxchange.tests.test_requirements_coverage --shuffle=86 --noinput
node --test bidxchange/tests/js/realtime.test.cjs
python -m unittest discover -s .agents/tests
python .agents/check.py quick
python .agents/check.py full
python -m coverage run --branch --source=accounts,bidxchange,config --omit="*/tests/*,*/migrations/*" manage.py test --noinput
python -m coverage report
```

Coverage é ferramenta opcional para esta medição, sem alteração dos requirements.
Neste computador foi usado o interpretador de `.venv/test-audit-runtime`; a
baseline está em `.venv/test-audit-baseline` e as alterações em
`.venv/test-audit-worktree`, branch `test/rafael/auditar-testes`.
O checkout original foi preservado com README e documentos da auditoria legal.

## G. Recomendações

1. Priorizar os negativos residuais de convites/verificação, concorrência da
   outbox e cobertura dos comandos/cron de envio de e-mail. Fortalecer as
   assertions de segurança de configuração e isolar somente variáveis pertinentes.
2. Registrar relatórios de cobertura no CI e acompanhar branches por módulo e
   risco; estabelecer uma baseline revisada antes de escolher qualquer meta.
   Cobertura elevada de linhas não substitui cenários nem assertions.
3. Adicionar uma jornada curta em navegador real (cadastro, criar/publicar,
   propor, selecionar e conversar) antes de expandir E2E. jsdom não comprova
   layout, acessibilidade real, BFCache, plugin de telefone ou navegação integrada.
4. Validar Redis, SMTP e ViaCEP em ambiente de integração controlado. A suíte
   atual evita depender desses serviços e não demonstra sua disponibilidade real.
5. `npm ci` informou seis vulnerabilidades (cinco moderadas e uma alta) na árvore
   instalada. Fazer triagem de dependências em tarefa própria; não foi aplicado
   `npm audit fix` nem houve atualização alheia ao escopo.

As validações locais usam Python 3.14 e Node 24.20.0; Python 3.12/3.13 e a versão
exata do Node do CI não foram executados localmente. Os resultados acima foram
obtidos antes da publicação da PR e não representam execução de CI remoto.
O pedido complementar autoriza publicar a branch e abrir PR para develop,
acompanhando o CI. Merge e deploy permanecem fora desse pedido. Não houve
inspeção visual: não há alteração de interface.

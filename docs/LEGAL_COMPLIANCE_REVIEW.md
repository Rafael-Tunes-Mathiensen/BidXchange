# Auditoria técnica documental de adequação legal — card 063

Data: **30/10/2026**. Responsável pelo cartão: **Rafael Tunes**.
Cartão: [063 — Trello](https://trello.com/c/JCzUavIN).
Base examinada: `0657041153c17b55a535232119c8bea8ec8466cf`.
Branch de trabalho: `docs/rafael/auditoria-legal`.

## Resultado e alcance

**Auditoria concluída no escopo; adequação legal não demonstrada.**
Há controles técnicos e documentos públicos, mas faltam evidências essenciais
de identificação do responsável pelo serviço, atendimento a titulares,
governança, retenção e enquadramento das operações. Este relatório documenta
essas pendências; não declara infrações nem certifica atendimento a todas as leis.

O escopo foi verificar código, templates, configuração versionada, documentação
e testes existentes. Não houve acesso a produção, dados de usuários, contratos,
painéis de fornecedores, backups ou configurações efetivamente implantadas.
Não foram lidos arquivos de segredos nem executados comandos contra banco remoto.
Na rodada original, nenhum fluxo ou documento público foi alterado.
O resultado não substitui avaliação jurídica contextual nem teste de acessibilidade.

## Método e interpretação das evidências

O [repositório ctresb/leis](https://github.com/ctresb/leis) foi consultado como
índice inicial. Seu README alerta para OCR e consulta às fontes oficiais.
Não foi possível consultar individualmente os arquivos desse corpus; não houve
varredura integral das leis. As referências normativas abaixo são fontes oficiais
selecionadas a partir dos fluxos observados e verificadas durante esta auditoria.

As referências `arquivo:linha` apontam para a base identificada acima.
Testes citados foram inspecionados como evidência do comportamento esperado;
sua presença não significa que foram executados nesta etapa de inventário.
Os comandos e resultados efetivamente executados ficam no
[registro da tarefa 063](agentes/tarefas/63.md).

- **Comprovado:** comportamento ou divergência observável no código/documento.
- **Operacional:** evidência necessária não disponível no repositório examinado.
- **Condicional:** requisito depende de público, contrato, operação ou enquadramento.
- **P1/P2/P3:** ordem técnica sugerida para tratamento, sem classificação de infração.

Ausência de evidência no repositório não prova ausência de processo externo.
As funções responsáveis indicadas devem ser atribuídas a pessoas pela operação.

## Inventário de dados e fluxos

| Área | Evidência e comportamento observado |
| --- | --- |
| Usuários | `accounts/models.py:58`: UUID, nome, e-mail, confirmação e autenticação Django. Não foram localizados campos específicos de CPF, RG, gênero, sexo ou nascimento nos models/forms examinados. |
| Organizações | `accounts/models.py:113`: razão social, CNPJ, contato, endereço e categoria; `:150` mantém vínculo/cargo dos representantes. Dados empresariais podem também identificar pessoas conforme o contexto. |
| Convites | `accounts/models.py:251`: e-mail, remetente, destinatário que aceitou, datas e hash de token. Conta nova é criada no aceite em `accounts/services/invitations.py:136`. |
| Cotação e proposta | `bidxchange/models/proposals.py:20`: autor, fornecedor, condições comerciais e notas. `bidxchange/services/proposals.py:388` preserva critérios e snapshot da decisão. |
| Chat e suporte | `bidxchange/models/chat.py:36` e `models/core.py:77`: remetente/solicitante, mensagens, contato, respostas e URL de anexo. Campos livres podem conter dados não solicitados, inclusive de terceiros. |
| Auditoria | `bidxchange/models/core.py:124`: autor, ação, alvo, metadados, IP e data. Views recebem `REMOTE_ADDR`, por exemplo `accounts/auth_views.py:159`. |
| Navegador | `accounts/static/accounts/js/signup-draft.js:7` mantém rascunho na sessão da aba, sem senha/aceite na lista de campos; `bidxchange/static/bidxchange/js/quote-wizard.js:92` também mantém rascunho de cotação. |
| Infraestrutura | `config/settings.py:167` prevê Redis opcional; `:325` configura Gmail SMTP. `docs/VERCEL_DEPLOY.md:3` descreve Vercel e `:18` PostgreSQL com provedor variável; Neon é exemplo, não contratação comprovada. |
| Consulta de endereço | `accounts/services/postal_codes.py:23` transmite CEP ao ViaCEP pelo servidor. Não transmite o formulário inteiro nesse fluxo. |

As cotações da instituição são segregadas e fornecedores consultam oportunidades
abertas em `bidxchange/selectors/quotes.py:39`. Papéis limitam a escolha em
`bidxchange/policies/proposals.py:14`. A seleção humana fecha a cotação, registra
a proposta vencedora e cria conversa em `bidxchange/services/proposals.py:343`.
Não foram localizados checkout, processamento de pagamento ou assinatura de
contrato. Isso não exclui, isoladamente, regras relativas a ofertas eletrônicas.

## Matriz de aplicabilidade

| Tema | Enquadramento a confirmar e referência oficial |
| --- | --- |
| Proteção de dados | Há tratamento de representantes identificados. Definir papéis, finalidades e bases por operação; transparência, direitos, conservação e segurança exigem evidências. [LGPD, arts. 6–10, 15–20, 37, 41 e 46](https://www2.camara.leg.br/legin/fed/lei/2018/lei-13709-14-agosto-2018-787077-normaatualizada-pl.html). |
| Pequeno porte/encarregado | Não presumir dispensa. Verificar elegibilidade e manter canal de comunicação mesmo quando houver dispensa de indicação. [Resolução ANPD 2/2022, arts. 3 e 11](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-2-de-27-de-janeiro-de-2022) e [guia do encarregado](https://www.gov.br/anpd/pt-br/assuntos/noticias/anpd-lanca-guia-sobre-atuacao-do-encarregado). |
| Transferências | Determinar destinos e contratos efetivos antes de selecionar mecanismo de transferência. Nome de fornecedor não prova país de tratamento. [Resolução ANPD 19/2024](https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-19-de-23-de-agosto-de-2024). |
| Registros de acesso | A obrigação de seis meses do art. 15 depende do provedor e da atividade descritos na norma. Logs de acesso a aplicações não se confundem com auditoria comercial. [Marco Civil, art. 15](https://www2.camara.leg.br/legin/fed/lei/2014/lei-12965-23-abril-2014-778630-publicacaooriginal-143980-pl.html). |
| Consumo e oferta eletrônica | Pessoa jurídica pode ser destinatária final; B2B não afasta automaticamente o CDC. O decreto abrange oferta ou conclusão de contrato de consumo, mesmo sem checkout. Confirmar relações e deveres aplicáveis. [CDC, arts. 2 e 3](https://consumidor.gov.br/pages/conteudo/publico/102) e [Decreto 7.962/2013, arts. 2, 4 e 5](https://www2.camara.leg.br/legin/fed/decret/2013/decreto-7962-15-marco-2013-775557-publicacaooriginal-139266-pe.html). |
| Compras públicas | Escola cliente não demonstra submissão de toda operação à Lei 14.133. Cotação pode ser insumo de pesquisa, sem substituir procedimento de contratação. Integrações de sistemas privados e PNCP exigem enquadramento específico. [Lei 14.133 atualizada, arts. 1, 23, 72 e 174–176](https://www2.camara.leg.br/legin/fed/lei/2021/lei-14133-1-abril-2021-791222-normaatualizada-pl.pdf). |
| Acessibilidade | Avaliar o sítio e o responsável no alcance da norma; inspeção estática não comprova acessibilidade. Considerar também o símbolo previsto no § 1º. [LBI, art. 63](https://www2.camara.leg.br/legin/fed/lei/2015/lei-13146-6-julho-2015-781174-normaatualizada-pl.pdf). |
| Crianças e adolescentes | Serviço declarado para representantes não dispensa avaliar acesso provável por menores. Cliente escolar não prova público infantil. Lei vigente desde 17/03/2026, com alcance a verificar. [ECA Digital, arts. 1 e 41-A](https://www2.camara.leg.br/legin/fed/lei/2025/lei-15211-17-setembro-2025-797997-normaatualizada-pl.pdf) e [Decreto 12.880/2026](https://www.gov.br/mj/pt-br/assuntos/arquivos-imprensa/sedigi/decretos-eca-digital.pdf). |
| Conteúdo de terceiros | Classificar chat sigiloso, eventual marketplace e outros conteúdos segundo suas funções. Não presumir que responsabilidade depende sempre de ordem judicial. [STF, tese final dos Temas 533/987, itens 3.4, 6–10](https://noticias-stf-wp-prd.s3.sa-east-1.amazonaws.com/wp-content/uploads/wpallimport/uploads/2026/06/17180658/MCI_tese.pdf) e [medidas estruturais](https://noticias.stf.jus.br/postsnoticias/plataformas-terao-60-dias-para-implementar-medidas-estruturais-decide-stf/). |
| Prova eletrônica | Aceite por clique e auditoria devem preservar autoria, conteúdo e integridade contextual. Outros meios podem ser aceitos; não há exigência universal de ICP-Brasil. [MP 2.200-2, art. 10, § 2º](https://www2.camara.leg.br/legin/fed/medpro/2001/medidaprovisoria-2200-2-24-agosto-2001-391394-normaatualizada-pe.html). |

## Achados e critérios de remediação

### LEG-01 — Identificação e canal do responsável — P1 — operacional

**Evidência:** `templates/accounts/privacy.html:61` e `terms.html:61` remetem ao
suporte, sem identificar razão social/CNPJ/endereço do responsável pelo serviço
ou contato direto. A identificação do controlador deve ser esclarecida conforme
[LGPD, art. 9, III e IV](https://www2.camara.leg.br/legin/fed/lei/2018/lei-13709-14-agosto-2018-787077-normaatualizada-pl.html).
Não inferir que a marca seja pessoa jurídica, nem inventar contato ou encarregado.

**Remediação e aceite:** operação e jurídico aprovam identificação, papéis e canal
público verificável; avaliam indicação de encarregado ou dispensa fundamentada.
Produto publica somente dados confirmados e testa o recebimento de uma solicitação.

### LEG-02 — Atendimento aos titulares sem acesso à conta — P1 — comprovado

**Evidência:** `templates/accounts/privacy.html:45` anuncia direitos e `:62` envia
ao suporte. `templates/accounts/support.html:45` exige login; o workspace exige
vínculo ativo em `bidxchange/views/workspace.py:17`. Não foi localizado protocolo
alternativo público, exportação/anonimização ou correção de nome/e-mail pessoal.
`accounts/forms.py:379` permite correção organizacional, com CNPJ protegido no perfil.

**Remediação e aceite:** atendimento e privacidade definem canal para titulares
sem conta, identidade proporcional, triagem, prazos, exceções e registro de resposta.
Validar acesso/correção e pedido de eliminação em cenário sem login. Atendimento
manual efetivo pode cumprir a jornada; não é obrigatório inferir botão de exportar
ou apagar. Toda eliminação deve respeitar justificativas de conservação.

### LEG-03 — Informação sobre preferências diverge da persistência — P1 — comprovado

**Evidência:** `templates/accounts/privacy.html:54` diz que preferências pessoais
“podem ficar apenas no navegador”, enquanto `:50` informa possível snapshot em
auditoria. `bidxchange/static/bidxchange/js/comparison.js:108` envia critérios e
`services/proposals.py:388-425` persiste preferências e snapshot. A descrição é
ambígua/desatualizada frente ao fluxo efetivo e não explicita o rascunho de cotação.

**Remediação e aceite:** produto e privacidade reconciliam texto com dados salvos,
visibilidade organizacional, finalidade e retenção; teste acompanha navegador,
requisição, persistência e auditoria. Descrever recomendação como apoio à escolha
humana, sem anunciar decisão automatizada inexistente no fluxo examinado.

### LEG-04 — Aceite e histórico variam entre formas de cadastro — P2 — comprovado

**Evidência:** `accounts/forms.py:224` exige aceite; `services/registration.py:12`
e `:57` registram versão, autor e IP no evento datado. Já `forms.py:489` e
`services/invitations.py:136-180` criam conta sem checkbox e sem versão dos textos
no evento. O Git mantém histórico dos textos, mas não foi localizado mapeamento
formal entre versão aceita e cópia/hash do documento efetivamente apresentado.

**Remediação e aceite:** jurídico e produto definem ciência/aceite em cada entrada,
incluindo convites e contas existentes. Preservar texto/versionamento, autoria,
data e integridade conforme a decisão aprovada; testar todas as jornadas.
Aceite contratual não equivale a consentimento LGPD para qualquer tratamento;
a base adequada deve ser determinada por finalidade, sem consentimento universal.

### LEG-05 — Retenção, descarte e registros de acesso incompletos — P1 — operacional

**Evidência:** `accounts/services/cleanup.py:25` remove pendentes após três dias,
com preservações. `accounts/tests/test_cleanup.py:41` espera auditoria com autor
nulo; `bidxchange/models/core.py:137` permite conservar alvo, metadados e IP.
`accounts/services/outbox.py:96-126` limpa corpos e elimina mensagens encerradas
após sete dias quando acionado. `vercel.json:4` agenda apenas limpeza de cadastros.
Não foi localizada tabela de retenção para dados ativos, logs, auditoria ou backups.

**Remediação e aceite:** privacidade, jurídico e infraestrutura aprovam matriz por
categoria/finalidade, gatilho, exceção, acesso e descarte, sem prazo único genérico.
Comprovar agendamento, expurgo e restauração segura. Avaliar art. 15 do Marco Civil,
incluindo cobertura de acesso/IP real, sem tratar eventos de domínio como prova
suficiente. Preservação de evidências exige justificativa e controles proporcionais.

### LEG-06 — Fornecedores e transferências sem evidência contratual — P1 — operacional

**Evidência:** Vercel/PostgreSQL em `docs/VERCEL_DEPLOY.md:3`; Gmail em
`config/settings.py:325`; Redis opcional em `:167`; ViaCEP em
`accounts/services/postal_codes.py:23`. `templates/accounts/privacy.html:34`
informa apenas categorias genéricas de provedores essenciais.

**Remediação e aceite:** operação e privacidade inventariam fornecedores efetivos,
dados transmitidos, regiões, subprocessadores, contratos, exclusão e controles.
Operação, privacidade e jurídico aprovam e mantêm atualizado o registro das
operações por finalidade, categoria de dados, papel, base legal, responsáveis
e compartilhamento, conforme o contexto de cada tratamento.
Confirmar transferências e mecanismo aplicável com jurídico. Aceite exige evidências
da contratação/configuração real; não atribuir país pelo nome do fornecedor.

### LEG-07 — Segurança e resposta a incidentes não comprovadas em operação — P1 — operacional

**Evidência:** cookies protegidos em `config/settings.py:262` e `:345`, CSP em
`:273`, rate limit com digest em `accounts/dtos.py:39`, isolamento por organização
e tokens com hash em `accounts/models.py:209`. São controles positivos, mas não
comprovam monitoração, acesso administrativo, treinamento ou resposta operacional.
`docs/DATABASE.md:67` recomenda backup sem registrar ensaio de restauração.

**Remediação e aceite:** segurança e operação mantêm inventário de acesso, plano
de incidente, responsáveis, avaliação de impacto, contatos e exercício documentado.
Considerar a [regra geral de três dias úteis para comunicação aplicável](https://www.gov.br/anpd/pt-br/canais_atendimento/agente-de-tratamento/comunicado-de-incidente-de-seguranca-cis)
e a [guarda de registros de incidentes por pelo menos cinco anos](https://www.gov.br/anpd/pt-br/assuntos/noticias/anpd-aprova-o-regulamento-de-comunicacao-de-incidente-de-seguranca).
Não automatizar comunicação sem avaliação e responsável definidos.

### LEG-08 — Acessibilidade precisa de validação real — P2 — operacional

**Evidência:** `templates/accounts/site_base.html:3` declara idioma e `:21` oferece
salto ao conteúdo. `static/ui/css/global.css:24` prevê foco visível e `:1491`
movimento reduzido. `accounts/tests/test_ui_forms.py:53` verifica associação
de feedback; isso não cobre todo o produto nem o símbolo previsto na LBI.

**Remediação e aceite:** frontend/QA validam teclado, leitor de tela, foco,
erros, contraste, zoom e fluxo completo em desktop/mobile, adotando critérios
WCAG pertinentes como referência técnica. Jurídico/produto avaliam identificação
de acessibilidade. Registrar resultados e corrigir barreiras com nova verificação.

### LEG-09 — Enquadramento comercial, público e etário pendente — P2 — condicional

**Evidência:** `templates/accounts/terms.html:33-38` atribui responsabilidades às
partes; `privacy.html:57` declara serviço para representantes, não crianças.
Seleção/chat existem em `bidxchange/services/proposals.py:397-425` e
`models/chat.py:36`; campos livres não impedem dados de menores ou conteúdo ilícito.
Não há evidência de classificação jurídica dos clientes ou de acesso provável infantil.

**Remediação e aceite:** negócio e jurídico registram perfis reais, uso público/
privado, consumo e provável acesso por menores; decidem requisitos da matriz.
Se aplicáveis, definir transparência comercial, atendimento, contratação pública,
proteção etária e tratamento de notificações de conteúdo. Testar canais e controles.
Não apresentar o produto como plataforma de licitação ou certificado para escolas
com base apenas no fluxo de cotação. Não coletar documento/idade sem necessidade avaliada.

### LEG-10 — Inventário de direitos e licenças de assets parcial — P3 — operacional

**Evidência:** `LICENSE:1` licencia o projeto sob MIT; licenças MIT de fornecedores
estão preservadas em `static/ui/vendor/bootstrap/LICENSE:1`
e `accounts/static/accounts/vendor/intl-tel-input/LICENSE:1`; README do segundo
identifica versão 29.2.3. `DESIGN.md:299` exige atribuição Storyset e
`templates/accounts/partials/footer.html:14` a apresenta condicionalmente.
Isso não demonstra a origem e permissão de todos os assets, marca ou fontes.

**Remediação e aceite:** design e manutenção inventariam origem, autor, licença,
versão e atribuição exigida de cada recurso distribuído; verificam páginas que
usam ilustrações e direitos sobre marca/ativos próprios. Aceite exige rastreabilidade
e atribuições compatíveis; ausência de inventário não comprova uso irregular.

## Evidências de testes existentes e validação

Foram localizados testes de aceite em `accounts/tests/test_signup.py:104`,
convite sem aceite em `bidxchange/tests/account/test_team_management.py:632`,
retenção em `accounts/tests/test_cleanup.py:41` e `test_email_outbox.py:35`,
documentos públicos/suporte privado em `bidxchange/tests/core/test_views.py:163`,
isolamento de chat em `bidxchange/tests/chat/test_views.py:149`, revogação realtime
em `bidxchange/tests/test_realtime.py:147` e critérios de decisão em
`bidxchange/tests/proposals/test_decision_criteria.py:173`.

O inventário foi estático. Não houve simulação de pedido LGPD, inspeção de
produção, auditoria WCAG ou teste de incidente. O estado dos gates `quick`/`full`
e suas limitações ambientais constam no [registro 063](agentes/tarefas/63.md).
Passagem de testes automatizados não certifica adequação legal.

## Reavaliação em 26/11/2026

A `origin/develop` em `34853e0` inclui a preparação da versão 2.0.0 (#88)
e os testes de cobertura de requisitos (#90) desde a base examinada. Nenhuma
das duas PRs modificou os fluxos referenciados nos achados. A #90 acrescentou
cobertura de isolamento entre organizações, auditoria do encerramento de
cotação e proteção de senhas, evidências automatizadas adicionais para LEG-07.

| Achado | Estado após a reavaliação |
| --- | --- |
| LEG-01 | Identificação pública e canal do responsável ainda dependem da operação. |
| LEG-02 | O fluxo para titulares sem acesso à conta ainda depende de definição de canal e triagem. |
| LEG-03 | A política pública passa a descrever os critérios salvos na cotação, o histórico de auditoria e o armazenamento de rascunho na aba. O evento de aceite no cadastro identifica a nova versão da política e a versão vigente dos termos. Finalidade, visibilidade e retenção ainda precisam de confirmação operacional. |
| LEG-04 | Continua pendente uma política de aceite que cubra todos os caminhos de cadastro e convite. |
| LEG-05 | Prazos, descarte e registros de acesso ainda precisam de definição e evidência operacional. |
| LEG-06 | Inventário de fornecedores e evidências contratuais e de transferências seguem pendentes. |
| LEG-07 | A cobertura automatizada foi ampliada. Evidências de produção e resposta a incidentes continuam pendentes. |
| LEG-08 | A validação real de acessibilidade continua pendente. |
| LEG-09 | A aplicabilidade ao público e às operações comerciais continua sujeita à confirmação. |
| LEG-10 | Inventário e atribuições de licenças continuam incompletos. |

## Próximas decisões

A operação deve atribuir responsáveis e produzir as evidências P1; jurídico deve
confirmar enquadramentos e textos; produto deve transformar remediações aprovadas
em cartões com critérios de aceite. As alterações futuras exigem implementação,
revisão e validação próprias. Este cartão entrega a verificação documental e
o ajuste de transparência registrado em LEG-03.

# Arquitetura Django

O BidXchange usa Django 6 server-rendered e possui somente dois apps de projeto,
ambos na raiz do repositório:

- `accounts`: experiência pública e pré-login, autenticação, cadastro, usuário e
  organizações;
- `bidxchange`: todo o ambiente após o login, incluindo perfil, equipe,
  cotações, propostas, conversas, notificações, suporte e auditoria.

`config/` contém apenas a configuração do site (`settings.py`, `urls.py`,
`asgi.py` e `wsgi.py`). Recursos do domínio autenticado são módulos internos de
`bidxchange`, não apps Django adicionais.

## Estrutura

```text
accounts/
├── migrations/
├── static/accounts/
│   ├── css/
│   ├── js/
│   ├── images/
│   └── vendor/
├── tests/
├── services/
├── models.py
├── selectors.py
├── urls.py
└── views.py
bidxchange/
├── forms/
├── migrations/
├── models/
├── policies/
├── selectors/
├── services/
├── static/bidxchange/
│   ├── css/
│   ├── js/
│   └── images/
├── tests/
├── institution_urls.py
├── supplier_urls.py
├── routing.py
└── views/
config/
└── settings.py
frontend/
├── build.mjs
└── ui/
    ├── _tokens.scss
    ├── bootstrap.scss
    └── bootstrap.js
static/ui/
├── css/
├── js/
└── vendor/bootstrap/
templates/
├── accounts/
├── ui/
└── bidxchange/
    ├── institution/
    ├── supplier/
    └── componentes compartilhados do domínio
```

Templates são fontes do projeto e ficam na pasta `templates/` raiz, separados
pelo app proprietário; `templates/ui/` contém elementos de apresentação
compartilhados, como widgets. Os estáticos usam namespaces para evitar colisões:
`accounts/static/accounts/`, `bidxchange/static/bidxchange/` e `static/ui/`.
A pasta compartilhada é incluída por `STATICFILES_DIRS`; as duas primeiras são
descobertas pelos apps instalados. Referências com `{% static %}` usam somente
os prefixos `accounts/`, `bidxchange/` e `ui/`.

O Bootstrap 5.3.8 é uma dependência local de apresentação. Tokens Sass em
`frontend/ui/_tokens.scss` alimentam seu tema e as variáveis CSS do projeto.
O build seleciona componentes, elimina seletores Bootstrap não utilizados e
inclui somente Alert e Offcanvas no JavaScript. Formulários, validação, regras
de domínio e autorização continuam sob responsabilidade do Django; Bootstrap
fornece apresentação e interações de interface.

A distribuição compilada em `static/ui/vendor/bootstrap/` e sua licença são
versionadas e verificadas pelo CI. `staticfiles/` permanece a saída descartável
de `collectstatic` e nunca deve ser editada manualmente. Os recursos não exigem
CDN nem afrouxamento da política CSP. E-mails transacionais mantêm sua camada
HTML/CSS inline separada do frontend web.

## Áreas autenticadas

O app `bidxchange` mantém duas árvores de apresentação independentes, sem criar
apps Django artificiais para os tipos de participante:

- instituições: namespace `institution`, prefixo `/instituicao/` e templates em
  `templates/bidxchange/institution/`;
- fornecedores: namespace `supplier`, prefixo `/fornecedor/` e templates em
  `templates/bidxchange/supplier/`.

As duas áreas compartilham modelos, formulários, selectors e serviços porque
participam do mesmo ciclo de cotação. Views reutilizáveis podem compartilhar a
lógica HTTP, mas cada rota seleciona um template pertencente ao seu perfil. O
decorador de `bidxchange/routing.py` valida no servidor que a organização ativa
corresponde ao namespace acessado. Links transversais usam `/acessar/` apenas
como redirecionador para a URL própria do perfil; ele não renderiza páginas de
trabalho.

As URLs históricas `/painel/`, `/cotacoes/`, `/propostas/` e `/mensagens/`
continuam disponíveis somente como redirecionadores de compatibilidade. Os
atalhos `/login/` e `/cadastro/` encaminham para as páginas públicas em
`/conta/`. Contas autenticadas sem organização ativa recebem uma página de
estado explícita e continuam podendo abrir os formulários de cadastro. O atributo
`is_staff` libera relatórios internos, mas não altera a seleção entre instituição
e fornecedor nem expõe o Django Admin por HTTP. Usuários staff com organização
ativa entram no workspace correspondente; sem organização ativa, recebem o mesmo
estado explicativo das demais contas.

## Atualizações em tempo real

O endpoint ASGI `/ws/atualizacoes/` usa Django Channels com a autenticação da
sessão. Cada conexão participa somente dos grupos do usuário, da organização
ativa e do tipo autorizado de organização. Serviços de domínio publicam eventos
com `transaction.on_commit()`, evitando anunciar alterações que ainda possam ser
revertidas. A rota WebSocket é montada somente em `production` quando
`ENABLE_REALTIME=true`; `development` e `preview` mantêm o recurso desativado e
rejeitam essa flag. A produção exige `channels-redis` e `REDIS_URL` com TLS no
esquema `rediss://`; uma configuração incompleta interrompe a inicialização em
vez de usar memória silenciosamente.

Ao desativar ou remover um vínculo, o serviço publica uma revogação privada após
o commit para encerrar as conexões abertas daquela organização. O consumidor
também confirma que o vínculo continua ativo antes de responder a heartbeats ou
entregar eventos, para que uma falha de entrega dessa revogação não preserve o
acesso.

O JavaScript atua como melhoria progressiva: notificações, contadores e regiões
de listas são atualizados sem recarregar a página. Regiões que contêm formulário
alterado não são substituídas, preservando o trabalho em andamento. A validação
do navegador antecipa restrições, mas os Django Forms continuam sendo a fonte
definitiva das regras e retornam erros por campo para envios assíncronos.

## Responsabilidades

- `models/`: persistência, restrições e invariantes locais;
- `forms/`: validação dos formulários server-rendered;
- `policies/`: autorização de domínio;
- `selectors/`: consultas complexas e reutilizáveis;
- `services/`: workflows transacionais e efeitos colaterais;
- `views/`: adaptação HTTP e seleção da resposta.

Em `accounts`, os serviços separam cadastro, autenticação, convites, tokens e
verificação de e-mail. As views validam os Django Forms e passam `cleaned_data`
para os workflows; senhas continuam sendo processadas com `set_password()`.
Leituras de vínculos ficam em `accounts/selectors.py`.

Em `bidxchange`, consultas de cotações, propostas, conversas, perfil e equipe
ficam em `selectors/`. Serviços executam alterações de estado, auditoria e
publicação de eventos após commit. Suporte e atualização do perfil usam
transações para que a gravação e sua auditoria sejam revertidas juntas em caso
de falha. A troca do e-mail organizacional exige confirmação antes de substituir
o endereço vigente.

Consultas simples não exigem um serviço intermediário. A autorização HTTP e as
policies continuam obrigatórias; a existência de um serviço não concede acesso.
Testes verificam rollback, estados inválidos, isolamento entre organizações e
efeitos após commit, sem impor a estrutura por inspeção sintática dos módulos.

## Banco e migrations

O cadastro de organizações mantém suas seções visíveis em uma única página,
com um Django Form e um POST transacional. Erros de senha aparecem em uma lista
compacta somente quando uma regra não é cumprida, sem a lista permanente de
orientações. Erros do servidor voltam em JSON para o envio assíncrono ou no
formulário HTML para o envio convencional, mantendo o cadastro sem JavaScript.
No desktop, a composição lateral ocupa a altura da janela e o formulário e seu
rodapé rolam em uma área independente à direita. Em janelas baixas, a composição
lateral fica mais compacta, mantendo as duas colunas. Somente telas estreitas,
inclusive com zoom, usam uma única coluna com rolagem normal da página.
A ilustração lateral ocupa o espaço livre com proporção preservada e alinhamento
central. O rodapé do cadastro usa logo e links compactos, mantendo o crédito da
ilustração sem acrescentar uma área extensa ao fim do formulário.

`accounts/address.py` concentra os componentes e a normalização do endereço.
`accounts/services/postal_codes.py` consulta somente a URL fixa HTTPS do ViaCEP,
com timeout de quatro segundos, resposta limitada e cache de um dia.
`accounts/address_views.py` adapta a consulta a JSON, limita requisições e
permite que o cadastro mantenha a CSP `connect-src 'self'`. Somente o CEP é
enviado ao provedor; nome, e-mail e demais dados do cadastro não são enviados.
A consulta é uma ajuda ao preenchimento e não substitui a validação dos Forms.

O app `accounts` preserva seu rótulo e histórico. Os antigos apps de produto
foram consolidados na migration inicial de `bidxchange`, mantendo os nomes
físicos das tabelas (`quotes_*`, `proposals_*`, `chat_*` e `core_*`).

- banco novo: execute `python manage.py migrate`;
- banco criado pela arquitetura antiga: no primeiro deploy desta mudança,
  execute `python manage.py migrate --fake-initial --noinput`.

O `--fake-initial` reconhece as tabelas preservadas e registra a nova migration
sem recriá-las. Faça backup antes de qualquer migration em produção.

## Validação

```powershell
python .agents/check.py full
```

O [harness](../.agents/README.md) descreve os perfis menores para validação
durante o desenvolvimento e usa no CI os mesmos comandos de frontend e backend.

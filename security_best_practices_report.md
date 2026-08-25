# Relatório de segurança — BidXchange

Data da auditoria: 23/08/2026  
Escopo: código Python/Django, templates, JavaScript, configuração, dependências declaradas, documentação de deploy e histórico Git local.

## Resumo executivo

As três correções priorizadas foram aplicadas: o seeding de demonstração é bloqueado em produção, eventos de auditoria são somente leitura no Admin e as rotas públicas não revelam o estado do banco. As verificações remanescentes são operacionais e devem ser confirmadas no ambiente publicado.

Não foram encontrados segredos reais versionados no checkout ou no histórico Git analisado. O arquivo local `.env` existe, mas está ignorado pelo Git; valores do ambiente não são entregues ao navegador. Tokens de confirmação e convite são aleatórios e só são persistidos como SHA-256. As rotas que acessam dados de organizações aplicam escopo no servidor.

## Alta severidade

### SEC-001 — Corrigido: contas de demonstração com credenciais previsíveis

- Regra: DJANGO-AUTH-001 / DJANGO-DEPLOY-001
- Severidade anterior: Alta
- Local corrigido: `docs/VERCEL_DEPLOY.md`; `apps/accounts/management/commands/bootstrap_test_account.py`
- Evidência original: a documentação de primeiro deploy mandava executar `python manage.py bootstrap_test_account`; o comando criava usuários ativos com senhas padrão para duas contas de demonstração:

  ```python
  parser.add_argument("--etec-password", default=...)
  parser.add_argument("--nestle-password", default=...)
  user.is_active = True
  user.set_password(password)
  ```

- Impacto anterior: se o comando fosse executado em produção, qualquer pessoa que conhecesse o repositório poderia autenticar-se nas contas de demonstração e agir com os privilégios das organizações criadas.
- Correção aplicada: a documentação não executa mais o comando; o comando falha com `DEBUG=False`; e todas as senhas de demonstração passaram a ser argumentos obrigatórios, sem valores padrão.
- Ação operacional: verifique se o comando foi executado antes desta correção em algum ambiente público; se foi, remova ou desative essas contas, invalide sessões e revise a auditoria.

## Média severidade

### SEC-002 — Corrigido: eventos de auditoria podem ser alterados ou excluídos pelo Django Admin

- Regra: DJANGO-AUTHZ-001 / DJANGO-LOG-001
- Severidade anterior: Média
- Local corrigido: `apps/core/admin.py`
- Evidência original:

  ```python
  class AuditEvent(models.Model):
      """Registro imutavel das acoes relevantes para rastreabilidade."""

  admin.site.register(AuditEvent)
  ```

- Impacto anterior: qualquer superusuário com acesso ao Admin podia editar ou apagar registros de auditoria, reduzindo a confiabilidade da trilha de investigação após um incidente.
- Correção aplicada: `AuditEventAdmin` torna todos os campos somente leitura e nega permissões de inclusão, alteração e exclusão. A criação continua limitada aos serviços de domínio.
- Defesa adicional recomendada: restrinja o acesso ao `/admin/` por rede/SSO. Para requisitos regulatórios fortes, envie eventos a armazenamento append-only externo.

## Baixa severidade

### SEC-003 — Corrigido: rotas públicas revelam disponibilidade do banco de dados

- Regra: DJANGO-LOG-001 (exposição de informação operacional)
- Severidade anterior: Baixa
- Local corrigido: `apps/core/urls.py`; `apps/core/views.py`
- Evidência original:

  ```python
  path("health/", views.health_check, name="health-check")
  path("status/", views.SystemStatusView.as_view(), name="system-status")
  ```

  Ambas consultam o banco e retornam/renderizam se ele está disponível sem autenticação.

- Impacto anterior: facilitava reconhecimento de indisponibilidades e confirmava a dependência de banco para qualquer visitante. Não expunha credenciais nem dados do banco.
- Correção aplicada: a rota pública `/status/` e seus links foram removidos. `/health/` permaneceu como liveness check mínimo, sem acessar ou reportar a disponibilidade do banco.

## Controles verificados

- Produção exige `DJANGO_SECRET_KEY`, hosts explícitos, `DATABASE_URL` com TLS e chave de envio de e-mail; `DEBUG` é fixado em `False`.
- CSRF, `SecurityMiddleware`, `XFrameOptionsMiddleware`, cookies `HttpOnly`/`SameSite=Lax`, cookies `Secure` em produção, redirecionamento HTTPS, HSTS e CSP estão configurados.
- CSP não permite scripts remotos, `unsafe-inline` ou `unsafe-eval`; os assets são locais.
- Não há `csrf_exempt`, SQL bruto, `shell=True`, upload de arquivos, `eval`, `postMessage`, armazenamento de sessão/token no Web Storage, nem injeção de HTML com dados do usuário identificados no escopo auditado.
- Os únicos usos de `innerHTML` analisados recebem marcação constante produzida pelo próprio código; dados de propostas são emitidos com `json_script` e exibidos por APIs seguras quando dinâmicos.
- Os redirecionamentos controlados por requisição em favoritos e notificações usam `url_has_allowed_host_and_scheme`.
- Rotas de cotação, proposta, votação, chat, equipe e notificação foram verificadas com filtragem por organização/membership no servidor; tokens de convite e confirmação usam `secrets.token_urlsafe(32)` e o banco guarda somente o hash.
- `.env` está ignorado; somente `.env.example` é versionado e contém valores de exemplo. A busca do checkout e do histórico Git não encontrou arquivo versionado de credenciais, chave privada ou segredo concreto.

## Verificações executadas e limites

- `python manage.py check`: aprovado, sem problemas.
- `ruff check .`: aprovado.
- `makemigrations --check --dry-run`: sem migrations pendentes; a conexão de auditoria TLS propositalmente não encontrou um PostgreSQL TLS local.
- `check --deploy` foi executado com valores sintéticos de auditoria. O único alerta era esperado, pois a chave sintética usada no teste não tem entropia de produção.
- A suíte `manage.py test` não foi concluída porque já existe um banco local `test_bidxchange` e o Django solicitou confirmação para apagá-lo. Nenhum banco existente foi removido ou alterado durante esta auditoria.
- Configuração de proxy/CDN, regras de firewall, segredos reais nos provedores e o comportamento do ambiente publicado não fazem parte deste repositório e devem ser verificados antes da publicação.

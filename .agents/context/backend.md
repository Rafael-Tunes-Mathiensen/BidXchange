# Backend e domínio

`accounts` cuida da experiência pública, identidade e organizações;
`bidxchange` contém o produto autenticado. O projeto usa Django 6 com templates
renderizados no servidor. Confirme detalhes na
[arquitetura](../../docs/ARCHITECTURE.md) e no [produto](../../PRODUCT.md).

| Assunto | Fontes | Testes |
| --- | --- | --- |
| Cadastro e login | `accounts/models.py`, `accounts/forms.py`, `accounts/services/` | `accounts/tests/` |
| Equipes e organizações | `accounts/membership.py`, `bidxchange/routing.py` | `bidxchange/tests/account/`, `bidxchange/tests/core/` |
| Cotações e propostas | `bidxchange/models/`, `forms/`, `policies/`, `selectors/`, `services/` | `bidxchange/tests/quotes/`, `proposals/` |
| Chat, notificações e auditoria | `bidxchange/consumers.py`, `services/`, `realtime.py` | `bidxchange/tests/chat/`, `core/` |

## Arquitetura

- Models: invariantes locais e persistência.
- Forms: validação de entrada server-rendered.
- Policies: autorização de domínio.
- Selectors: leituras complexas reutilizáveis.
- Services: workflows transacionais e efeitos colaterais.
- Views: adaptação HTTP e escolha da resposta.

Use `transaction.atomic()` em workflows de múltiplas escritas e
`transaction.on_commit()` para efeitos dependentes do commit. O servidor é a
fonte da verdade; autorização deve respeitar a organização ativa.

Preserve os dois apps, labels, migrations, namespaces de URLs, templates e nomes
de tabelas. Não crie outro app, mova módulos amplamente nem altere a identidade
de app sem aprovação explícita e plano de migration.

## Cobertura proporcional

- Models/banco: gere e inspecione migrations novas; teste invariantes,
  constraints e compatibilidade de dados. Não edite migrations aplicadas.
- Autorização/multitenancy: teste acesso permitido, negado e cruzamento entre
  organizações. Validação somente na interface não controla acesso.
- Services: teste transações, estados inválidos e efeitos colaterais.
- Views/forms: teste método, autenticação, autorização, validação, redirect,
  template e mensagens relevantes.
- JavaScript/tempo real: teste isolamento dos grupos e publicação após commit.

Comandos e sequência de validação estão no [workflow](../workflow.md).

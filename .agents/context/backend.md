# Backend e domínio

`accounts` cuida da experiência pública, identidade e organizações;
`bidxchange` contém o trabalho autenticado. Confirme detalhes na
[arquitetura](../../docs/ARCHITECTURE.md) e no [produto](../../PRODUCT.md).

| Assunto | Fontes | Testes |
| --- | --- | --- |
| Cadastro e login | `accounts/models.py`, `accounts/forms.py`, `accounts/services/` | `accounts/tests/` |
| Equipes e organizações | `accounts/membership.py`, `bidxchange/routing.py` | `bidxchange/tests/account/`, `bidxchange/tests/core/` |
| Cotações e propostas | `bidxchange/models/`, `forms/`, `policies/`, `selectors/`, `services/` | `bidxchange/tests/quotes/`, `proposals/` |
| Chat, notificações e auditoria | `bidxchange/consumers.py`, `services/`, `realtime.py` | `bidxchange/tests/chat/`, `core/` |

Autorização deve respeitar a organização ativa. Workflows com múltiplas escritas
são transacionais e eventos dependentes da gravação saem após o commit.

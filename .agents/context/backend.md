# Backend e domínio

O projeto tem dois apps: `accounts` para experiência pública, identidade e
organizações; `bidxchange` para o trabalho autenticado. Confirme detalhes na
[arquitetura](../../docs/ARCHITECTURE.md), no
[produto](../../PRODUCT.md) e nas [migrations](../../docs/DATABASE.md).

| Assunto | Fontes para inspecionar | Testes próximos |
| --- | --- | --- |
| Cadastro, login, convites e verificação | `accounts/models.py`, `accounts/forms.py`, `accounts/services/`, `accounts/policies.py` | `accounts/tests/` |
| Equipe e organização ativa | `accounts/membership.py`, `bidxchange/routing.py`, `bidxchange/services/team.py` | `bidxchange/tests/account/`, `bidxchange/tests/core/` |
| Cotações e propostas | `bidxchange/models/`, `bidxchange/forms/`, `bidxchange/policies/`, `bidxchange/selectors/`, `bidxchange/services/` | `bidxchange/tests/quotes/`, `bidxchange/tests/proposals/` |
| Chat, notificações e auditoria | `bidxchange/consumers.py`, `bidxchange/services/`, `bidxchange/realtime.py` | `bidxchange/tests/chat/`, `bidxchange/tests/core/`, `bidxchange/tests/test_realtime.py` |

Autorização deve ser aplicada no servidor e respeitar a organização ativa. O
tipo de organização seleciona os namespaces `institution` e `supplier`; não
presuma que uma view ou um serviço concede acesso sozinho. Workflows de múltiplas
escritas devem ser transacionais. Eventos em tempo real dependentes da gravação
devem ser publicados depois do commit. Confirme essas regras no código específico
antes de modificá-lo.

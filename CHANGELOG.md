# Histórico de versões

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

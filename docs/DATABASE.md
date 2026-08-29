# Banco de dados PostgreSQL

O BidXchange usa PostgreSQL 18. As migrations do Django sao a fonte oficial e
executavel do esquema.

## Modelo de dominio

- `accounts`: usuários, organizações e membros com papéis de solicitante,
  aprovador, administrador da organização ou membro. Usuários são identificados
  tecnicamente por UUID, autenticados por e-mail unico e exibidos por nome completo;
  não existe identificador público de usuário separado.
- `quotes`: categorias, cotações, fornecedores favoritos e votações internas.
- `proposals`: histórico de propostas, proposta ativa e avaliação do fornecedor
  vencedor.
- `chat`: conversa privada vinculada a proposta selecionada e suas mensagens.
- `core`: notificações, solicitações de suporte, eventos de auditoria, visão
  geral e relatórios calculados a partir dos domínios persistidos.

Todas as entidades de domínio usam UUID. Restrições de unicidade, verificações
de valores, chaves estrangeiras e indices para consultas por status, prazo e
participante sao mantidos nas migrations.

## Desenvolvimento local

```powershell
docker compose up -d --wait database
.\.venv\Scripts\python.exe manage.py migrate
```

A conexão local padrão é definida em `.env.example`. Ela não deve ser usada em
producao.

## Alteração do esquema

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

Não altere tabelas diretamente em produção. Toda alteração deve ser modelada
no ORM, revisada na migration e aplicada pelo processo de implantação.

## Backup

Defina e teste uma rotina de backup no provedor de banco de dados escolhido.
Quando necessário, use `pg_dump` com a URL de conexão da produção e armazene o
arquivo fora do repositório.

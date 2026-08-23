# Banco de dados PostgreSQL

O BidXchange usa PostgreSQL 18. As migrations do Django sao a fonte oficial e
executavel do esquema.

## Modelo de dominio

- `accounts`: usuarios, organizacoes e membros com papeis de solicitante,
  aprovador, administrador da organizacao ou membro. Usuarios sao identificados
  tecnicamente por UUID, autenticados por e-mail unico e exibidos por nome completo;
  nao existe identificador publico de usuario separado.
- `quotes`: categorias, cotacoes, fornecedores favoritos e votacoes internas.
- `proposals`: historico de propostas, proposta ativa e avaliacao do fornecedor
  vencedor.
- `chat`: conversa privada vinculada a proposta selecionada e suas mensagens.
- `core`: notificacoes, solicitacoes de suporte e eventos de auditoria.
- `core`: visão geral e relatórios calculados a partir dos domínios persistidos.

Todas as entidades de dominio usam UUID. Restricoes de unicidade, verificacoes
de valores, chaves estrangeiras e indices para consultas por status, prazo e
participante sao mantidos nas migrations.

## Desenvolvimento local

```powershell
docker compose up -d --wait database
.\.venv\Scripts\python.exe manage.py migrate
```

A conexao local padrao e definida em `.env.example`. Ela nao deve ser usada em
producao.

## Alteracao do esquema

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

Nao altere tabelas diretamente em produção. Toda alteracao deve ser modelada
no ORM, revisada na migration e aplicada pelo processo de implantação.

## Backup

Defina e teste uma rotina de backup no provedor de banco de dados escolhido.
Quando necessário, use `pg_dump` com a URL de conexão da produção e armazene o
arquivo fora do repositório.

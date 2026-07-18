# Banco de dados PostgreSQL

O BidXchange usa PostgreSQL 18 em desenvolvimento e no Render. As migrations
do Django sao a fonte oficial e executavel do esquema; o arquivo
`documentações/Banco de Dados/bidXchangeFisico.txt` e uma exportacao fisica para
consulta academica.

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
- `dashboard`: relatorios, filtros e resultados estruturados em JSON.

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

Nao altere tabelas diretamente no Render. Toda alteracao deve ser modelada no
ORM, revisada na migration e aplicada pelo build.

## Backup

O Render Postgres gratuito expira 30 dias apos a criacao e nao possui backup
gerenciado. Antes da expiracao, use a External Database URL localmente com
`pg_dump` e armazene o arquivo fora do repositorio. Bancos pagos possuem
recuperacao conforme o plano do workspace.

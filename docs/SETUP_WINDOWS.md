# Preparacao do ambiente Windows

Depois de clonar o repositorio em uma maquina Windows 10 ou 11, execute
`setup-dev.cmd` com duplo clique. O instalador:

- instala Python 3.14, Git, Visual Studio Code e Docker Desktop via `winget`
  quando faltarem;
- inicia um PostgreSQL 18 local pelo Docker Compose;
- cria o ambiente virtual `.venv`;
- instala as dependencias de `requirements/development.txt`;
- instala `requirements/graphify.txt` e registra o Graphify para o Codex;
- cria `.env` a partir de `.env.example`, quando necessario;
- aplica as migrations no PostgreSQL local;
- executa `check`, testes e as verificacoes do Ruff;
- abre a pasta do projeto no VS Code.

Ele requer conexao com a internet, virtualizacao habilitada e o `winget`
(Windows Package Manager). Se o `winget` nao existir, instale ou atualize o
**App Installer** pela Microsoft Store e execute novamente. A primeira
instalacao do Docker Desktop pode exigir reinicializacao do Windows e conclusao
da configuracao do WSL 2.

O instalador nao cria um administrador sem confirmacao. Para incluir essa
etapa, abra o PowerShell na pasta do projeto e execute:

```powershell
.\scripts\setup-dev.ps1 -CreateSuperuser
```

Para preparar o ambiente sem abrir o VS Code ou sem rodar testes:

```powershell
.\scripts\setup-dev.ps1 -SkipEditor -SkipTests
```

Para nao registrar o Graphify neste computador durante a preparacao:

```powershell
.\scripts\setup-dev.ps1 -SkipGraphify
```

Depois da preparacao, inicie a aplicacao com:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

O projeto usa somente PostgreSQL como banco relacional. SQLite e MySQL nao sao
utilizados. Consulte [DEVELOPMENT.md](DEVELOPMENT.md) para manutencao do banco,
testes e comandos de desenvolvimento.

Consulte tambem [GRAPHIFY.md](GRAPHIFY.md) para o fluxo oficial de analise da
estrutura do repositorio.

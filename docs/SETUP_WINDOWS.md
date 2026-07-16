# Preparacao do ambiente Windows

Depois de clonar o repositorio em uma maquina Windows 10 ou 11, execute
`setup-dev.cmd` com duplo clique. O instalador:

- instala Python 3.14, Git e Visual Studio Code via `winget` quando faltarem;
- cria o ambiente virtual `.venv`;
- instala as dependencias de `requirements/development.txt`;
- cria `.env` a partir de `.env.example`, quando necessario;
- aplica as migrations no SQLite local;
- executa `check`, testes e as verificacoes do Ruff;
- abre a pasta do projeto no VS Code.

Ele requer conexao com a internet e o `winget` (Windows Package Manager), que
vem com o App Installer no Windows 10/11. Se o `winget` nao existir, instale ou
atualize o **App Installer** pela Microsoft Store e execute novamente.

O instalador nao cria um administrador sem credenciais definidas. Para incluir
essa etapa, abra o PowerShell na pasta do projeto e execute:

```powershell
.\scripts\setup-dev.ps1 -CreateSuperuser
```

Para preparar o ambiente sem abrir o VS Code ou sem rodar testes:

```powershell
.\scripts\setup-dev.ps1 -SkipEditor -SkipTests
```

Depois da preparacao, inicie a aplicacao com:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

O projeto atual usa SQLite para desenvolvimento. Portanto, MySQL, Docker e
Node.js nao sao necessarios para executar a aplicacao localmente.

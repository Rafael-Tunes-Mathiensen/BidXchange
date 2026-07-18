<div align="center">

# 💼 BidXchange

### Plataforma Inteligente de Cotação Reversa para Instituições de Ensino

Transformando processos de compras em negociações mais rápidas, transparentes e competitivas.

![Status](https://img.shields.io/badge/status-MVP%20em%20desenvolvimento-blue)
![Version](https://img.shields.io/badge/version-0.1.0--MVP-purple)
![License](https://img.shields.io/badge/license-MIT-green)
![TCC](https://img.shields.io/badge/Projeto-TCC-orange)

</div>

---

# 📖 Sobre o Projeto

O **BidXchange** é uma plataforma web desenvolvida como **Trabalho de Conclusão de Curso (TCC)** que moderniza o processo de compras realizado por instituições de ensino através do conceito de **Cotação Reversa (Reverse Auction)**.

Ao invés de solicitar orçamentos manualmente por e-mail, telefone ou mensagens, as instituições publicam suas necessidades em uma plataforma centralizada, permitindo que fornecedores concorram oferecendo suas melhores propostas.

O resultado é um processo mais:

- 🚀 Ágil
- 🔒 Seguro
- 📊 Transparente
- 💰 Econômico
- 🤝 Competitivo

---

# 🎯 Objetivo

O BidXchange busca reduzir o tempo gasto nos processos de aquisição de produtos e serviços, oferecendo uma plataforma onde:

- Instituições criam cotações;
- Empresas enviam propostas;
- As melhores ofertas são comparadas em tempo real;
- A instituição escolhe o fornecedor ideal;
- Toda negociação ocorre de maneira organizada e documentada.

---

# 🚀 Principais Funcionalidades

## Para Instituições

- Cadastro e autenticação
- Gerenciamento de perfil
- Publicação de cotações
- Edição de cotações
- Encerramento de cotações
- Visualização das propostas recebidas
- Aprovação do fornecedor vencedor
- Sistema de favoritos
- Chat privado com fornecedor aprovado
- Histórico de compras

---

## Para Fornecedores

- Cadastro e autenticação
- Perfil empresarial
- Pesquisa de cotações abertas
- Envio de propostas
- Atualização de ofertas
- Visualização da posição na cotação
- Chat com instituição
- Histórico de propostas

---

## Administração

- Gestão de usuários
- Gestão de instituições
- Gestão de fornecedores
- Validação de empresas
- Controle de categorias
- Relatórios gerenciais
- Auditoria do sistema

---

# 🏗️ Como Funciona

```text
Instituição
      │
      ▼
Publica uma Cotação
      │
      ▼
Fornecedores Enviam Propostas
      │
      ▼
Instituição Analisa as Ofertas
      │
      ▼
Fornecedor é Selecionado
      │
      ▼
Chat Privado
      │
      ▼
Fechamento da Negociação
```

---

# 💡 Diferenciais

✔ Sistema de Cotação Reversa

✔ Processo totalmente digital

✔ Comunicação centralizada

✔ Ambiente seguro

✔ Transparência nas negociações

✔ Histórico completo das compras

✔ Interface moderna e intuitiva

✔ Plataforma voltada inicialmente para instituições de ensino

---

# 🛠️ Tecnologias

O BidXchange está sendo desenvolvido utilizando as seguintes tecnologias:

### Back-end

- Python
- Django

### Front-end

- HTML5
- CSS3
- JavaScript

### Banco de Dados

- PostgreSQL 18

### Ferramentas

- Git
- GitHub
- Visual Studio Code
- Graphify (mapa local de arquitetura para o fluxo de desenvolvimento)
---

## Preparação rápida no Windows

Em uma máquina nova, após clonar o repositório, execute `setup-dev.cmd` com
duplo clique. Ele instala as ferramentas necessárias, configura o ambiente
virtual, inicia o PostgreSQL local pelo Docker, aplica as migrations, valida o
projeto e abre a pasta no VS Code.

Veja os detalhes em [docs/SETUP_WINDOWS.md](docs/SETUP_WINDOWS.md).

## Dados de demonstração

Depois de preparar o ambiente, execute `carregar-dados-exemplo.cmd` com duplo
clique para incluir um cenário completo de demonstração. A carga é idempotente:
ela verifica e reutiliza e-mails, CNPJs, categorias, cotações e demais vínculos,
portanto pode ser executada novamente sem duplicar os registros.

As novas contas usam a senha local `BidXchange-Demo-2026!`. Para escolher outra
senha, defina antes a variável de ambiente `BIDXCHANGE_DEMO_PASSWORD`. Contas que
já existirem nunca têm sua senha alterada pela carga.

## Mapa de arquitetura com Graphify

O Graphify faz parte do fluxo de desenvolvimento do projeto. Ele gera localmente
um mapa navegavel das relacoes entre modulos, modelos, views, testes e
documentacao para apoiar analises de impacto antes de alteracoes maiores.

Depois de preparar o ambiente, use `/graphify .` no Codex para criar o mapa e
`/graphify . --update` depois de mudancas relevantes. Os arquivos gerados ficam
em `graphify-out/` e nao sao versionados. Consulte
[docs/GRAPHIFY.md](docs/GRAPHIFY.md) para regras de uso e privacidade.

---

## Deploy no Render

A configuração de produção, o Blueprint opcional e o passo a passo para o
Render estão em [docs/RENDER_DEPLOY.md](docs/RENDER_DEPLOY.md).

---

# 📂 Estrutura do Projeto

```text
BidXchange/
│
├── apps/
├── config/
├── docs/
├── documentações/
├── requirements/
├── assets/
├── static/
├── templates/
├── compose.yaml
├── manage.py
├── render.yaml
└── README.md
```

---

# 📌 Casos de Uso

Entre os principais casos de uso do sistema estão:

- Cadastro de usuários
- Login
- Recuperação de senha
- Cadastro de instituições
- Cadastro de fornecedores
- Criação de cotações
- Envio de propostas
- Aprovação de propostas
- Favoritar fornecedores
- Chat privado
- Administração do sistema

---

# 📈 Status do Projeto

O BidXchange está na fase de MVP funcional: cadastro, organizações, equipe,
cotações, propostas, seleção, mensagens e fluxos transversais utilizam dados
persistidos no PostgreSQL com permissões por organização.

| Funcionalidade | Situação | Observação |
|---|---|---|
| Estrutura Django, PostgreSQL e deploy | Implementado | Configurações locais e de produção documentadas. |
| Autenticação, recuperação e troca de senha | Implementado | Fluxos nativos do Django disponíveis. |
| Modelos e migrations do domínio | Implementado | Organizações, cotações, propostas, mensagens e auditoria. |
| Navegação, painel e telas de trabalho | Implementado | Indicadores e listas refletem os dados da organização autenticada. |
| Cadastro de organizações | Implementado | Cria usuário, organização e administrador em uma transação. |
| Criação e gestão de cotações | Implementado | Publicação, rascunho, prazos e encerramento persistidos. |
| Envio, comparação e seleção de propostas | Implementado | Histórico de ofertas, comparação e escolha transacional. |
| Chat de negociação | Implementado | Liberado automaticamente apenas para a proposta vencedora. |
| Testes automatizados e CI | Implementado | Cobertura dos modelos, permissões e fluxo principal do marketplace. |

---

# 📚 Documentação

A documentação do projeto inclui:

- Documento de Requisitos
- Casos de Uso
- Diagramas UML
- Modelo Entidade-Relacionamento
- Protótipos
- Manual Técnico
- Manual do Usuário

---

# 🎓 Trabalho de Conclusão de Curso

Este projeto está sendo desenvolvido como Trabalho de Conclusão de Curso (TCC), aplicando conceitos de:

- Engenharia de Software
- Análise de Sistemas
- Banco de Dados
- Desenvolvimento Web
- UX/UI
- Arquitetura de Software
- Gestão de Projetos

---

# 👨‍💻 Desenvolvedores

| Nome | Função |
|------|---------|
| **Rafael Tunes Mathiensen** | Desenvolvedor |
| **Matheus Henrique Vitalino** | Desenvolvedor |
---

# ⭐ Contribuições

Este repositório possui finalidade acadêmica.

Sugestões, melhorias e feedbacks são sempre bem-vindos.

---

<div align="center">

### ⭐ Se este projeto lhe interessou, deixe uma estrela no repositório!

**BidXchange — Tornando compras institucionais mais inteligentes.**

</div>

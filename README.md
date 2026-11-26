<div align="center">

# BidXchange

### Plataforma de Leilão Reverso para Instituições de Ensino

Transformando compras institucionais em decisões mais rápidas, com economia de
tempo e dinheiro.

![Status](https://img.shields.io/badge/status-oficial-green)
![Version](https://img.shields.io/badge/version-2.0.0-purple)
![License](https://img.shields.io/badge/license-MIT-green)

</div>

## Sobre

A v2.0.0 marca a primeira versão oficial do BidXchange. As versões 1.x ficam
preservadas como histórico de desenvolvimento anterior a esse lançamento.

O BidXchange centraliza compras de instituições de ensino em um fluxo digital de
leilão reverso. A instituição publica uma necessidade, fornecedores enviam e
atualizam propostas e a equipe compara as condições antes de registrar sua
escolha.

O produto reduz tarefas dispersas em e-mails, ligações e planilhas, organiza o
histórico da negociação e facilita a comparação de preço, prazo e condições.

## Fluxo principal

1. A instituição publica uma cotação.
2. Fornecedores enviam suas propostas.
3. A equipe compara as ofertas e pode realizar uma votação interna.
4. A instituição seleciona a proposta e continua a negociação em um chat privado.

## Funcionalidades

### Instituições

- Gestão de cotações, equipe e permissões.
- Comparação e seleção de propostas.
- Fornecedores favoritos, votações internas e avaliações.

### Fornecedores

- Consulta de oportunidades abertas.
- Envio e atualização de propostas.
- Acompanhamento das negociações e resultados.

### Recursos compartilhados

- Cadastro e autenticação por e-mail.
- Notificações, histórico e auditoria das ações relevantes.
- Chat privado liberado após a seleção da proposta.
- Relatórios internos restritos a contas autorizadas.

## Tecnologias

- Python 3.12–3.14 e Django 6.1.1.
- PostgreSQL; versão 18 no ambiente local e no CI.
- HTML, Sass, Bootstrap 5.3.8 e JavaScript.
- Django Channels e Redis para atualizações em tempo real na produção.

## Documentação

- [Produto](PRODUCT.md)
- [Design](DESIGN.md)
- [Arquitetura](docs/ARCHITECTURE.md)
- [Banco de dados](docs/DATABASE.md)
- [Desenvolvimento](docs/DEVELOPMENT.md)
- [Assistente de cotações](docs/QUOTE_WIZARD.md)
- [Implantação na Vercel](docs/VERCEL_DEPLOY.md)
- [Auditoria técnica de requisitos legais](docs/LEGAL_COMPLIANCE_REVIEW.md)
- [Histórico de versões](CHANGELOG.md)
- [Harness para agentes e validação](.agents/README.md)

## Projeto acadêmico

Desenvolvido como Trabalho de Conclusão de Curso por Rafael Tunes Mathiensen e
Matheus Henrique Vitalino.

Distribuído sob a [licença MIT](LICENSE).

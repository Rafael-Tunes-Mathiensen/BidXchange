---
name: BidXchange
description: Sistema editorial de decisão para cotações institucionais
colors:
  carvao-operacional: "#121416"
  carvao-sidebar: "#101214"
  grafite-superficie: "#191c20"
  grafite-elevado: "#22262c"
  papel-mineral: "#d4d2ca"
  cinza-documental: "#908f89"
  azul-decisao: "#3157a7"
  azul-acao: "#3d64b4"
  azul-referencia: "#7890c2"
  azul-profundo: "#1b315f"
  linha-mineral: "rgb(212 210 202 / 16%)"
  verde-validacao: "#8cae94"
  verde-base: "#1b2920"
  ambar-prazo: "#c8a86d"
  ambar-base: "#2b2519"
  vermelho-alerta: "#c47f82"
  vermelho-base: "#2c1d20"
  azul-informacao: "#91a7d2"
  azul-informacao-base: "#1a273c"
typography:
  display:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "clamp(2.8rem, 5vw, 5rem)"
    fontWeight: 400
    lineHeight: 0.98
    letterSpacing: "-0.04em"
  headline:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "clamp(2rem, 3.4vw, 3.2rem)"
    fontWeight: 400
    lineHeight: 1.02
    letterSpacing: "-0.04em"
  title:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "1.45rem"
    fontWeight: 400
    lineHeight: 1.15
    letterSpacing: "-0.035em"
  body:
    fontFamily: "Arial, Helvetica, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Arial, Helvetica, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 700
    lineHeight: 1.4
    letterSpacing: "0.17em"
rounded:
  sm: "0"
  md: "0"
  lg: "0"
components:
  button-primary:
    backgroundColor: "{colors.azul-decisao}"
    textColor: "#f3f2ed"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0.78rem 1.15rem"
    height: "3rem"
  button-primary-hover:
    backgroundColor: "{colors.azul-acao}"
    textColor: "#ffffff"
    rounded: "{rounded.sm}"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.papel-mineral}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0.78rem 1.15rem"
    height: "3rem"
  surface-card:
    backgroundColor: "{colors.grafite-superficie}"
    textColor: "{colors.papel-mineral}"
    rounded: "{rounded.md}"
    padding: "1.5rem"
  input:
    backgroundColor: "{colors.carvao-operacional}"
    textColor: "{colors.papel-mineral}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "0.8rem 1rem"
    height: "3.35rem"
  status-badge:
    backgroundColor: "{colors.grafite-elevado}"
    textColor: "{colors.cinza-documental}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0.38rem 0.65rem"
---

# Design System: BidXchange

## Overview

**Creative North Star: "A Mesa de Compras Editorial"**

O BidXchange deve parecer uma mesa de trabalho onde demandas, propostas e decisões estão organizadas com precisão. A base carvão, os textos de aparência mineral, o Azul Decisão e a combinação de títulos serifados com conteúdo sem serifa criam uma atmosfera sóbria, confiável, editorial e contemporânea.

A interface privilegia evidência, comparação e rastreabilidade. Densidade é aceita quando serve à operação, mas cada tela deve continuar legível e hierárquica. A identidade não depende de decoração abundante: documentos sobrepostos, linhas finas, grandes títulos e superfícies disciplinadas comunicam o produto.

O sistema deve evitar tanto o aspecto genérico de SaaS com néon, gradientes e transparências excessivas quanto a aparência burocrática de um portal governamental ultrapassado. Modernização significa tornar a mesa mais clara, responsiva e refinada, sem apagar seu caráter institucional.

**Key Characteristics:**

- Editorial e operacional, não promocional em excesso.
- Escuro, mineral e contido, com o azul usado como sinal de decisão.
- Tipografia de contraste: serifada para hierarquia e sem serifa para trabalho.
- Geometria quadrada, linhas finas e profundidade seletiva.
- Informação comparável, estados claros e movimento funcional.

### Limites de evolução

- **Preservar:** a base carvão, o contraste serifada/sem serifa, o Azul Decisão, a geometria quadrada, a assinatura de documentos sobrepostos e a atmosfera profissional.
- **Refinar:** legibilidade dos textos pequenos, consistência entre autenticação e área interna, ritmo de espaçamento, estados de foco e hierarquia em telas densas.
- **Experimentar:** uma tipografia local ou hospedada mais refinada e metricamente compatível, transições unificadas e arredondamento mínimo apenas em controles que precisem parecer mais acolhedores.
- **Mudança mais ousada:** aprofundar a metáfora de livro-caixa de compras com comparações visuais e superfícies documentais mais expressivas. Isso exige validação com usuários e não deve virar uma reformulação completa sem evidência.

### Evolução aplicada em agosto de 2026

- Os tokens globais passaram a definir borda, lavagem tonal, foco, corpo, texto auxiliar e metadados; estilos locais devem consumir esses tokens em vez de criar novos azuis ou escalas paralelas.
- O texto operacional essencial usa `1rem`; informações auxiliares usam `0.875rem`, reservando `0.75rem` para metadados e rótulos curtos. Títulos editoriais limitam a compressão a `-0.04em`.
- A landing page evita animações que alterem largura ou espaçamento e a navegação móvel respeita a largura disponível e as áreas seguras do dispositivo.
- A comparação de propostas assume a forma de livro-caixa auditável: critérios ponderados, limites objetivos pessoais, anatomia da pontuação e ordem recomendada aparecem antes da matriz completa.
- A matriz detalhada permanece fechada por padrão e abre sob demanda. Pesos e limites pertencem ao usuário e ficam no navegador; ao selecionar uma proposta, um retrato da análise, pontuações, ordem, usuário e horário é preservado no histórico de auditoria. A recomendação nunca substitui a decisão humana.

### Integração Bootstrap aplicada em setembro de 2026

- Bootstrap 5.3.8 fornece grades, formulários, botões, tabelas, badges, alertas e
  navegação, com a paleta definida em `frontend/ui/_tokens.scss`.
- O tema preserva carvão, papel mineral, Azul Decisão, serifa nos títulos e quinas
  retas. A adoção de componentes não deve introduzir cores, raios ou sombras do
  tema padrão que concorram com essa identidade.
- CSS autoral concentra-se na hierarquia editorial, pilha de documentos,
  comparações e composições do produto. Espaço, alinhamento e estados comuns usam
  componentes e utilitários compartilhados.
- Menus offcanvas e alertas dispensáveis mantêm foco e comportamento de teclado;
  instruções de campo e erros continuam renderizados pelo servidor.
- As ilustrações existentes e suas atribuições permanecem no contexto original.

## Colors

A paleta combina carvão e papel mineral com um azul institucional raro; cores semânticas são dessaturadas para informar sem competir com a decisão principal.

### Primary

- **Azul Decisão** (`{colors.azul-decisao}`): ação primária, seleção, progresso e pontos em que o usuário assume um compromisso.
- **Azul Ação** (`{colors.azul-acao}`): resposta de hover ou ênfase temporária, nunca um segundo acento concorrente.
- **Azul Referência** (`{colors.azul-referencia}`): foco, sobrancelhas editoriais, links discretos e orientação contextual.
- **Azul Profundo** (`{colors.azul-profundo}`): fundos tonais e seleções suaves.

### Neutral

- **Carvão Operacional** (`{colors.carvao-operacional}`): fundo principal da aplicação e da página pública.
- **Carvão da Barra Lateral** (`{colors.carvao-sidebar}`): delimita a navegação persistente sem criar outro universo visual.
- **Grafite de Superfície** (`{colors.grafite-superficie}`): cartões, formulários, tabelas e painéis.
- **Grafite Elevado** (`{colors.grafite-elevado}`): agrupamentos internos, cabeçalhos e estados discretamente destacados.
- **Papel Mineral** (`{colors.papel-mineral}`): texto principal e títulos.
- **Cinza Documental** (`{colors.cinza-documental}`): texto secundário, metadados e descrições.
- **Linha Mineral** (`{colors.linha-mineral}`): divisores e bordas de baixa intensidade.

### Semantic

- **Verde Validação** e **Verde Base**: conclusão, sucesso e ambiente regular.
- **Âmbar Prazo** e **Âmbar Base**: atenção temporal, pendência e decisão aguardada.
- **Vermelho Alerta** e **Vermelho Base**: erro, risco e ação destrutiva.
- **Azul Informação** e **Azul Informação Base**: informação neutra que não representa a ação principal.

### Named Rules

**The Uma Voz Azul Rule.** O Azul Decisão deve ser raro o suficiente para indicar ação e escolha; grandes áreas azuis ou múltiplos azuis concorrentes diluem seu significado.

**The Contraste Editorial Rule.** Texto principal deve manter contraste confortável sobre carvão; texto secundário nunca pode ficar tão apagado que prazos, condições ou responsabilidades se tornem difíceis de ler.

## Typography

**Display Font:** Georgia (com Times New Roman e serif como fallback)

**Body Font:** Arial (com Helvetica e sans-serif como fallback)

**Label Font:** Arial (com Helvetica e sans-serif como fallback)

**Character:** A serifa traz a autoridade tranquila de um documento bem composto; a sem serifa mantém dados, formulários e navegação objetivos. O contraste entre as famílias é uma assinatura reconhecível e deve sobreviver a qualquer futura troca de fontes.

### Hierarchy

- **Display** (`{typography.display}`): títulos de entrada, hero e cabeçalhos de páginas principais; frases curtas e quebra de linha controlada.
- **Headline** (`{typography.headline}`): títulos de seções, estados vazios e chamadas secundárias.
- **Title** (`{typography.title}`): títulos de cartões, grupos e itens importantes.
- **Body** (`{typography.body}`): instruções, descrições, valores e conteúdo operacional; limitar textos longos a aproximadamente 70 caracteres por linha.
- **Label** (`{typography.label}`): sobrancelhas, categorias, cabeçalhos de tabela e micro-rótulos; usar caixa alta apenas quando a função for estrutural.

### Named Rules

**The Documento antes do Ornamento Rule.** A serifa cria hierarquia, não decoração: ela não deve aparecer em botões, campos, tabelas densas ou textos utilitários.

### Evolução recomendada

Preservar a relação serifa/sem serifa, mas avaliar uma dupla profissional carregada localmente, com boa cobertura de português e métricas próximas às atuais. Antes da troca, comparar legibilidade, deslocamento de layout, desempenho e aparência em telas Windows. Elevar textos operacionais abaixo de 13 px quando forem essenciais para decisão.

## Layout

A experiência interna usa uma barra lateral persistente de 272 px, uma barra superior de 64 px e uma área de trabalho fluida com limite amplo. A landing page trabalha com composições assimétricas, grandes títulos e blocos documentais; telas operacionais usam grades, tabelas e agrupamentos alinhados.

O ritmo deve partir de espaços curtos dentro de controles, médios entre elementos relacionados e amplos entre seções. Bordas e alinhamento fazem parte da estrutura: métricas, formulários e tabelas devem compartilhar eixos, evitando cartões soltos sem relação espacial.

Grades e utilitários novos seguem os breakpoints do Bootstrap: 576, 768, 992,
1200 e 1400 px. A navegação pública e a navegação interna abrem em offcanvas
abaixo de 992 px. Composições autorais, como a pilha documental e a tela de
acesso, ainda podem manter ajustes específicos quando necessários para preservar
sua proporção. Em telas estreitas, colunas se empilham e ações permanecem junto
ao conteúdo que afetam; prioridade e sequência orientam a composição.

### Evolução recomendada

Consolidar os breakpoints em uma escala menor e documentada, revisar densidade em 320–390 px e padronizar o espaçamento entre cabeçalhos, filtros, resultados e ações. Experimentar `subgrid` ou grades compartilhadas nas comparações de propostas quando o suporte dos navegadores-alvo for adequado.

## Elevation & Depth

O sistema é estratificado por tonalidade e borda. Superfícies permanecem planas por padrão; sombras aparecem em documentos sobrepostos, elementos persistentes ou estados que realmente se elevam. A profundidade é ambientada, não cenográfica.

### Shadow Vocabulary

- **Elevação Ambiente** (`0 14px 40px rgb(0 0 0 / 18%)`): cabeçalhos persistentes, menus e respostas sutis de interação.
- **Elevação Documental** (`0 30px 90px rgb(0 0 0 / 28%)`): pilhas de documentos, diálogos e superfícies que interrompem o fluxo principal.

### Named Rules

**The Plano por Padrão Rule.** Cartões, tabelas e formulários ficam planos em repouso; sombra só aparece quando comunica sobreposição, persistência ou resposta de estado.

### Evolução recomendada

Remover sombras históricas que não obedecem à regra e reduzir o uso de transparência com desfoque a contextos persistentes, como a barra superior. Não introduzir vidro fosco como linguagem dominante.

## Shapes

Quinas retas são a forma normativa em botões, campos, cartões, tabelas, badges e painéis. Bordas finas separam materiais e a circularidade é reservada a avatares, indicadores, ícones de estado ou diagramas em que a forma tenha significado.

**The Quinas Intencionais Rule.** Não arredondar componentes por convenção; qualquer exceção deve melhorar reconhecimento, ergonomia ou hierarquia sem transformar a interface em um SaaS genérico.

Como experimento controlado, campos e diálogos podem testar raio mínimo em protótipos comparativos. A mudança só deve avançar se tornar a experiência mais acolhedora sem enfraquecer a personalidade editorial.

## Components

Os componentes são precisos e contidos: estado, hierarquia e consequência devem ser percebidos antes do ornamento.

### Buttons

- **Shape:** retangular, quinas retas e altura mínima confortável.
- **Primary:** Azul Decisão, texto claro, rótulo sem serifa de alto peso e espaço interno compacto.
- **Hover / Focus:** elevação vertical curta, Azul Ação e foco visível em Azul Referência; preservar suporte a movimento reduzido.
- **Secondary / Quiet:** fundo transparente, Linha Mineral e resposta tonal azul discreta.

### Status Badges

- **Style:** quinas retas, borda fina, rótulo compacto e combinação semântica de texto e fundo.
- **State:** cor sempre acompanha uma palavra clara; nunca depender apenas de verde, âmbar ou vermelho.

### Cards / Containers

- **Corner Style:** quinas retas.
- **Background:** Grafite de Superfície, com Grafite Elevado apenas para agrupamentos internos.
- **Shadow Strategy:** planos em repouso, conforme a regra de elevação.
- **Border:** Linha Mineral.
- **Internal Padding:** compacto em dados e mais generoso em formulários, vazios e conteúdo editorial.

### Inputs / Fields

- **Style:** fundo Carvão Operacional, borda fina, quinas retas, rótulo persistente e área de clique confortável.
- **Focus:** borda Azul Referência, anel sutil e foco visível por teclado.
- **Error / Disabled:** mensagem textual próxima ao campo; erro em Vermelho Alerta e desabilitado com contraste reduzido sem perder legibilidade.

### Navigation

A barra lateral usa Carvão da Barra Lateral, grupos rotulados e linhas de altura estável. O item ativo recebe marca vertical e fundo tonal; hover não deve deslocar o layout. Em telas pequenas, a navegação deve preservar contexto, foco, fechamento por teclado e retorno ao acionador.

### Summary Strip

Métricas compartilham uma superfície contínua, dividida por linhas finas. O valor domina, o rótulo explica e o estado de hover cria apenas uma ênfase linear. Evitar transformar cada métrica em um cartão independente.

### Document Stack

A pilha de documentos da landing page é o componente de assinatura. Ela representa demanda organizada, condições comparáveis e histórico preservado por meio de planos sobrepostos, pequenas rotações e sombra documental. Usar em momentos narrativos, não como decoração repetitiva na área operacional.

### Evolução recomendada

A autenticação e a área interna compartilham os controles Bootstrap temáticos,
com paleta editorial e quinas retas. Novos controles devem usar essa base e seus
utilitários antes de acrescentar CSS próprio. Manter movimentos curtos em
controles e reservar animação autoral à narrativa pública.

## Ilustrações externas e atribuição

- Ilustrações gratuitas do Storyset devem ser armazenadas localmente e manter a atribuição exigida pela licença.
- O crédito não deve competir visualmente com a ilustração. Ele aparece de forma discreta ao final somente das páginas que efetivamente renderizam um recurso Storyset.
- Nas páginas com rodapé público, sobrescrever o bloco Django `footer` e incluir `accounts/partials/footer.html` com `storyset_credit=True`. Páginas sem Storyset usam o footer padrão e não exibem o crédito.
- O texto padrão é “Ilustrações de tecnologia por Storyset”, com link para `https://storyset.com/technology`.
- Em páginas de trabalho sem rodapé público, como o assistente de nova cotação, exibir “Ilustrações por Storyset” discretamente ao final do conteúdo, com link para `https://storyset.com`, somente quando houver ilustrações Storyset na página.
- Uma licença Premium só dispensa a atribuição quando houver evidência de que o recurso foi baixado durante uma assinatura válida; documentar essa evidência antes de remover o crédito.

## Do's and Don'ts

### Do:

- **Do** preserve o contraste entre títulos serifados e conteúdo operacional sem serifa.
- **Do** use o Azul Decisão para ações e escolhas que realmente importam.
- **Do** organize informação densa por alinhamento, linhas, agrupamento e hierarquia tipográfica.
- **Do** mantenha foco visível, contraste de texto e suporte a movimento reduzido.
- **Do** valide refinamentos em landing page, autenticação, dashboard, tabelas e formulários antes de torná-los globais.

### Don't:

- **Don't** introduza néon, gradientes decorativos ou vidro fosco em grande escala.
- **Don't** reproduza a aparência burocrática e datada de portais governamentais antigos.
- **Don't** arredonde todos os componentes ou use sombras em toda superfície.
- **Don't** use textos pequenos e apagados para prazo, preço, condição ou responsabilidade.
- **Don't** transforme a origem acadêmica do projeto em linguagem visual ou promocional do produto.

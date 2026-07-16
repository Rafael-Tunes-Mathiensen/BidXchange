# Graphify no fluxo de desenvolvimento

O Graphify e a ferramenta oficial de mapeamento estrutural do BidXchange. Ele
gera um grafo local para apoiar investigacoes arquiteturais, analises de impacto
e revisoes de mudancas que atravessem mais de um modulo.

Ele nao faz parte da aplicacao Django, da imagem de producao ou do processo de
deploy. Seu uso e restrito ao ambiente de desenvolvimento.

## Preparacao

`setup-dev.cmd` instala `graphifyy` no ambiente virtual e registra a integracao
com o Codex. Para uma instalacao ja existente, execute:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements\graphify.txt
.\.venv\Scripts\python.exe -m graphify install --platform codex
```

## Fluxo oficial

1. Ao iniciar uma funcionalidade transversal, crie ou atualize o mapa no Codex:

   ```text
   /graphify .
   ```

   Em atualizacoes posteriores, prefira:

   ```text
   /graphify . --update
   ```

2. Antes de uma alteracao com impacto potencial em varios modulos, consulte o
   grafo para identificar chamadas, importacoes e testes relacionados.

3. Use as respostas do grafo como evidencia complementar, nunca como
   substituto dos testes, da revisao humana ou das verificacoes de seguranca.

4. Os artefatos gerados ficam em `graphify-out/` e sao ignorados pelo Git. Cada
desenvolvedor deve regenerar seu proprio mapa quando necessario.

## Privacidade e seguranca

- O mapeamento de codigo e local. Nao coloque `graphify-out/` sob versionamento,
  pois ele revela a estrutura interna do repositorio.
- Nao inclua arquivos `.env`, chaves, dumps de banco ou dados de clientes na
  analise.
- Nao use o modo profundo nem conecte um provedor de modelo externo para
  documentos sensiveis sem aprovacao explicita. Relacoes inferidas por modelo
  devem ser tratadas como hipoteses e revisadas.
- O servidor MCP do Graphify deve usar `stdio` local. Nao exponha o transporte
  HTTP na rede sem autenticacao e aprovacao de seguranca.

## Verificacao

Depois de criar o mapa, voce pode consultar relacoes pelo terminal:

```powershell
.\.venv\Scripts\python.exe -m graphify query "como a autenticacao chega aos modelos?"
.\.venv\Scripts\python.exe -m graphify explain "TeamView"
```

O Graphify nao e exigido pela CI: os artefatos sao locais e a CI continua sendo
a fonte de verdade para formatacao, migrations e testes automatizados.

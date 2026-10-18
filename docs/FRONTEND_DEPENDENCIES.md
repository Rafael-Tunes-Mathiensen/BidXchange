# Dependências frontend — revisão da tarefa 058

Revisão realizada em 17/10/2026. As ferramentas npm são `devDependencies`; o
servidor Django entrega a distribuição Bootstrap já compilada e os assets locais.
Os avisos abaixo não comprovam vulnerabilidades exploráveis pelos usuários do
site: a exposição identificada é no build, lint e testes de desenvolvimento.

## Atualizações compatíveis

O `package-lock.json` atualiza somente duas dependências transitivas, dentro das
faixas exigidas pelos seus consumidores. Nenhuma dependência direta mudou, e
nenhum `npm audit fix --force`, downgrade ou override incompatível foi utilizado.

| Pacote | Antes | Depois | Aviso |
| --- | --- | --- | --- |
| fast-uri | 3.1.7 | 3.1.8 | [GHSA-hrr3-gc8f-f4qj](https://github.com/advisories/GHSA-hrr3-gc8f-f4qj) |
| source-map-js | 1.2.1 | 1.2.2 | [GHSA-68fv-2mgg-jv7q](https://github.com/advisories/GHSA-68fv-2mgg-jv7q) |

O lockfile foi gerado pelo npm em uma pasta temporária e o diff revisado contém
somente versão, URL e integridade desses dois pacotes. Use `npm ci` para instalar
exatamente as versões registradas; editar o lockfile não atualiza uma instalação
preexistente de `node_modules`.

## Aviso residual: braces

O [GHSA-vfj7-8cjw-p6xm](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm)
atinge `braces <=3.0.3`, por recursão excessiva em padrões com chaves profundamente
aninhadas. Na data desta revisão, o aviso e o registro npm não ofereciam versão
corrigida. A cadeia remanescente passa por `micromatch`, `fast-glob` e `globby`,
consumidos por Stylelint/PurgeCSS. Não remover ou substituir essas ferramentas
automaticamente apenas para zerar a auditoria.

Mitigação temporária: manter os padrões de glob restritos às constantes revisadas
em `frontend/build.mjs` e `package.json`, e às configurações versionadas do lint.
Esses comandos não devem receber padrões dinâmicos de formulários, uploads,
parâmetros HTTP, arquivos de clientes ou outras entradas não confiáveis. Os
scripts atuais usam caminhos do próprio repositório e não recebem globs da
aplicação em execução. Revisar alterações desses padrões/configurações junto com
mudanças de dependências; não executar configuração não confiável com segredos
de produção.

Essa restrição reduz a exposição, mas não corrige o pacote. Permanece o risco de
negação de serviço do processo Node se um padrão malicioso chegar às ferramentas.
Reconsultar o aviso antes da próxima atualização frontend e substituir/atualizar
a cadeia quando houver correção compatível. Não ocultar esse alerta no CI.

## Auditoria e validação

Comandos para reproduzir:

```powershell
npm ci --ignore-scripts --no-audit
npm ls fast-uri source-map-js braces
npm audit --json
npm audit --omit=dev --json
npm run check:ui
npm run lint:styles
npm run test:ui
python .agents/check.py quick
python .agents/check.py full
```

Antes da atualização, `npm audit` apontou 18 pacotes afetados (15 high e 3
moderate), decorrentes de três avisos raiz. Após a atualização, a auditoria do
lockfile aponta 6 pacotes high, todos derivados do único aviso residual de
`braces`; nenhum moderate ou critical. `npm audit --omit=dev` aponta zero avisos.
Seis pacotes afetados não significam seis vulnerabilidades independentes no site.

`check:ui` recompila CSS e JavaScript em memória e compara com a distribuição
versionada, permitindo verificar que a atualização mantém os assets idênticos
sem reescrever arquivos gerados. A validação deve usar uma instalação feita pelo
lockfile atualizado, nunca apenas os pacotes antigos já presentes na máquina.

A validação da branch isolada utiliza as versões instaladas pelo lockfile,
PostgreSQL local e o harness completo, além das auditorias total e sem
dependências de desenvolvimento. Os resultados executados constam na PR.

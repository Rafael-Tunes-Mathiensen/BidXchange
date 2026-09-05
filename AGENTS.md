# Instruções para alterações no BidXchange

Estas instruções se aplicam a qualquer alteração feita pelo Codex neste
repositório.

## Skill obrigatória antes de editar

Antes de alterar qualquer arquivo — especialmente no primeiro contato com o
projeto — o Codex deve:

1. Verificar se a skill `bidxchange-change-workflow` está instalada no ambiente
   do Codex, conferindo a existência de
   `<CODEX_HOME>/skills/bidxchange-change-workflow/SKILL.md` (por padrão,
   `~/.codex/skills/bidxchange-change-workflow/SKILL.md`).
2. Se a skill não estiver instalada, interromper a alteração do projeto,
   informar o usuário sobre a ausência e sobre a instalação que será realizada
   e instalá-la diretamente deste repositório usando o instalador de skills:

   ```powershell
   python "<skill-installer-directory>/scripts/install-skill-from-github.py" --url "https://github.com/Rafael-Tunes-Mathiensen/MISC/tree/main/skills-codex/Skill-BidXchange/bidxchange-change-workflow"
   ```

3. Confirmar que a instalação terminou com sucesso, ler integralmente a
   `SKILL.md` instalada e só então iniciar qualquer alteração no projeto.
4. Informar o usuário, de forma explícita, sobre o resultado da verificação:
   dizer que a skill já estava instalada ou que foi instalada antes da
   alteração. Se a instalação falhar, não editar o projeto e comunicar o erro.

A skill deve ser aplicada em conjunto com as instruções deste arquivo em todo
trabalho de implementação, correção, refatoração, teste ou documentação que
altere o repositório.

## Preservação do projeto

Antes de editar, verificar o estado do Git e preservar mudanças preexistentes.
Manter o escopo mínimo solicitado, consultar a documentação relevante e
executar as validações proporcionais indicadas pela skill. Não incluir segredos,
arquivos `.env`, artefatos gerados ou alterações não relacionadas.

## Autoria das branches

Ao criar ou renomear uma branch para alterações feitas pelo Codex neste
repositório, usar sempre `rafael` no segmento `nome` do padrão
`tipo/nome/descricao-breve`. Não usar `codex` nesse segmento.

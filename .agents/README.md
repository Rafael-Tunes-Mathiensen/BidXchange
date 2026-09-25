# Harness de desenvolvimento

Este diretório reúne contexto, fluxo e verificações para agentes que trabalham no
BidXchange. Leia primeiro o [`AGENTS.md`](../AGENTS.md) e use o mapa para
selecionar somente o contexto relacionado ao pedido. Se estiver disponível,
carregue a skill `bidxchange-change-workflow` antes de editar; ela não é uma
dependência do repositório.

## Verificação

Execute na raiz do repositório:

```powershell
python .agents/check.py doctor
python .agents/check.py quick
python .agents/check.py frontend
python .agents/check.py backend
python .agents/check.py full
```

`doctor` verifica ferramentas sem imprimir valores de ambiente. `quick` cobre
integridade do diff, qualidade estática, frontend e os testes do harness.
`frontend`, `backend` e `full` adicionam as suítes correspondentes. Se algo não
rodar, relate o comando, a causa e o risco residual; não substitua uma falha
por uma suposição.

## Pull requests

Preencha o template sem inventar dados. **Evidências** é reservada a
screenshots/imagens que mostrem uma alteração visual:

- sem alteração visual, deixe a seção vazia;
- com alteração visual, capture desktop em 1440 × 900 e mobile em 390 × 844
  quando ambos forem aplicáveis, usando uma ferramenta disponível; se não houver
  ambiente apropriado, peça ao usuário para anexar as imagens manualmente;
- use nomes ou descrições que identifiquem a tela, estado e viewport;
- não invente links, anexos ou imagens. Testes, logs e comandos não pertencem a
  **Evidências**; registre-os na descrição da PR quando houver espaço apropriado,
  mesmo quando a validação for a razão para afirmar que não há evidência visual.

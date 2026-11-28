# Etapa 3 — walk-forward com os 2 blocos

Prompt principal (resumo):
> Acrescente o bloco B (ajuste até 31/03, validação de abril, evento F1) ao bloco A, com a mesma folga
> de 1 janela. Para cada candidato e bloco, meça a PR-AUC com as sementes 0 a 4 (média e mín–máx) e
> calcule a nota pelo pior bloco, como está no CRITERIO.md, já registrado. Quando o Random Forest não
> puder ser treinado (nenhuma falha no ajuste), use a PR-AUC do score constante nesse bloco.

Verificação: CRITERIO.md registrado (commit 985285a) antes da execução; 0 janelas sobrepostas nos dois
blocos; o bloco A com semente 42 reproduz a etapa 2; o score constante dá a prevalência de cada bloco.

## Correção (critério versão 2)
> Reponderar a PR-AUC de cada bloco para 1% (aula 5, seção 3) e incluir o candidato combinado (média dos
> ranks do Isolation Forest e do Random Forest; no bloco B, só o Isolation Forest), registrando o
> CRITERIO.md revisado antes de calcular.

Verificação: CRITERIO.md v2 no commit c7867e3, antes da execução; bloco A reponderado = bruto (1,00%);
score constante reponderado = 0,01 nos dois blocos.

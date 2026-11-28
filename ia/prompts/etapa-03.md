# Etapa 3 — walk-forward com os 2 blocos

Prompt principal (resumo):
> Acrescente o bloco B (ajuste até 31/03, validação de abril, evento F1) ao bloco A, com a mesma folga
> de 1 janela. Para cada candidato e bloco, meça a PR-AUC com as sementes 0 a 4 (média e mín–máx) e
> calcule a nota pelo pior bloco, como está no CRITERIO.md, já registrado. Quando o Random Forest não
> puder ser treinado (nenhuma falha no ajuste), use a PR-AUC do score constante nesse bloco.

Verificação: CRITERIO.md registrado (commit 985285a) antes da execução; 0 janelas sobrepostas nos dois
blocos; o bloco A com semente 42 reproduz a etapa 2; o score constante dá a prevalência de cada bloco.

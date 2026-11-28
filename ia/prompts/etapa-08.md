# Etapa 8 — generalização e explicabilidade, numa só história

Prompt principal (resumo):
> Com as execuções congeladas (sem retreinar nem trocar o modelo): auditoria da contaminação do sorteio e PR-AUC
> do sorteio × walk-forward; número local × número honesto, separando ordenação e decisão; teste de sanidade
> com rótulos embaralhados; z-scores das janelas de maior score no F4 e no F2 com o teste físico (carga e
> partidas do compressor); o alarme falso de 20/05; e as variantes no privado pelo critério da aula 5, seção
> 15. Cada frase aponta para um número calculado; cada figura responde se faz sentido físico ou é atalho.

Verificação: escolhas registradas antes (PLANO_ETAPA8.md); números do relatório conferidos contra
resultados/etapa8_generalizacao_explicacao/explicacao.json; figuras abertas e revisadas (dois problemas de
layout e um título errado corrigidos: o sorteio infla o Random Forest, não o Isolation Forest).

## Revisão: teste de sanidade da aula 5, seção 14
> Random Forest do bloco A real × treinado com rótulos embaralhados (MDI e permutação, 20 repetições);
> Isolation Forest real × detector "lixo" com cada coluna embaralhada (importância global no privado, z-scores
> e oclusão das 3 janelas). Relatar se as explicações ficarem parecidas. Redação do 20/05 como hipótese não
> confirmável; deixar explícito que os z-scores não usam rótulos.

Verificação: complemento registrado antes (a6e37bf); um erro da figura (eixo compartilhado cortando barras)
encontrado na revisão visual e registrado como correção em PLANO_ETAPA8.md.

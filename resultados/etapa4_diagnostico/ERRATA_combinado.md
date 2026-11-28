# Errata — variantes do combinado (mesmo vazamento da etapa 3)

Os arquivos `diagnostico.json` e `variante_sem_nivel_oleo.json` desta pasta já foram recalculados com o
combinado causal. As características suspeitas e as variantes do Isolation Forest ficaram idênticas.

PR-AUC reponderada para 1% no bloco A, média de 5 sementes [mín–máx] (o bloco B não muda):

| Variante | Causal (válido) | Ranks na validação |
|---|---|---|
| Combinado sem suspeitas | **0.3031 [0.224–0.404]** | ~~0.4110 [0.344–0.556]~~ vazado, descartado |
| Combinado sem nível do óleo | **0.4231 [0.345–0.488]** | ~~0.7537 [0.670–0.809]~~ vazado, descartado |

Como o vencedor é o Isolation Forest, as variantes congeladas são as do Isolation Forest, e nenhuma delas
usa ranks.

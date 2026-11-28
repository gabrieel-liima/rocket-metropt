# Errata — candidato combinado (vazamento do futuro encontrado na revisão da etapa 5)

Até a etapa 5, o combinado usava o rank de cada score **dentro de toda a validação**: cada janela era
comparada com janelas do futuro, o que não existe na operação. Na versão causal, cada score vira o
percentil em relação às janelas normais do ajuste (Isolation Forest: scores no ajuste; Random Forest:
out-of-bag). O `walkforward.json` desta pasta já foi recalculado com a versão causal.

PR-AUC reponderada para 1%, média de 5 sementes [mín–máx]:

| Candidato | Bloco A | Bloco B | Nota (pior bloco) |
|---|---|---|---|
| Combinado, **causal (válido)** | **0.4768 [0.384–0.605]** | 0.1944 [0.176–0.218] | 0.1944 |
| Combinado, ranks na validação | ~~0.7435 [0.633–0.849]~~ vazado, descartado | 0.1944 | 0.1944 |

**O vencedor não muda.**
- No bloco B, o combinado é o próprio Isolation Forest: ali não há Random Forest, e o Isolation Forest
  não usa ranks. O pior bloco e a nota (0.1944) são iguais nas duas versões.
- No bloco A, o Isolation Forest não usa ranks, então os números dele não mudaram.
- O empate entre o Isolation Forest e o combinado continua, e o desempate da etapa 5, que já usava a
  versão causal, continua dando o Isolation Forest (0,893 contra 3,035 alarmes falsos por dia).

Verificado: Isolation Forest, Random Forest e score constante idênticos antes e depois; o vencedor foi
recalculado a partir dos arquivos novos com a mesma lógica do congelamento.

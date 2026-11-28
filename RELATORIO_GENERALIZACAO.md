# Relatório de generalização — Equipe Rocket (MetroPT-3)

> Rascunho em construção. As 4 partes do `main.pdf`, seção 7.7, são completadas na etapa 9. Aqui já estão
> registrados os achados das etapas 1 a 5.

## 1. Auditoria

### Vazamento encontrado e corrigido: ranks do candidato combinado
- **O que era:** nas etapas 3 e 4, o candidato combinado (média dos ranks do Isolation Forest e do
  Random Forest) calculava o rank de cada janela **dentro de toda a validação**. Cada janela era comparada
  com janelas do futuro, o que não existe na operação.
- **Como foi encontrado:** ao implementar o limiar (etapa 5), o score do combinado precisou ser
  calculado janela a janela. A diferença apareceu, e a revisão do Gabriel classificou o caso como
  vazamento.
- **Efeito:** no bloco A, a PR-AUC reponderada do combinado caiu de 0.7435 (vazado, descartado) para
  0.4768 (causal). O "combinado sem suspeitas" caiu de 0.4110 para 0.3031, e o "combinado sem nível do
  óleo" de 0.7537 para 0.4231.
- **Correção:** commit `5c03f7c`. O rank causal é o percentil em relação às janelas normais do ajuste.
- **Vencedor:** não muda. No bloco B o combinado é o próprio Isolation Forest, e no bloco A o Isolation
  Forest não usa ranks.
- **Conferência dos outros scores:** nenhum outro score usa estatísticas do conjunto avaliado. O Isolation
  Forest padroniza só com a média e o desvio das janelas normais do ajuste; o limiar e os z-scores usam só
  a referência do ajuste. A submissão usa o score bruto, sem normalizar pelo mínimo e pelo máximo do
  teste.

### Reprodutibilidade entre máquinas
Byte a byte vale na mesma máquina. Entre máquinas, valem os scores idênticos: no Colab, a reprodução teve o mesmo
vencedor, os mesmos limiares e as mesmas métricas, com o sha256 dos modelos diferente. A causa (investigada numa CPU
simulada, sem AVX2/AVX-512) são os últimos bits da média e do desvio guardados no modelo, que mudam com as
instruções vetoriais da CPU. A maior diferença de score nas 20989 janelas dos testes foi 1,11e-16, medida no
Colab e também numa CPU simulada (`resultados/reprodutibilidade/INVESTIGACAO_HASH.md`).

## 4. O que tentar e limitações encontradas

- **PSI só nas janelas normais.** Na etapa 4, o PSI semanal foi calculado sobre todas as janelas de cada
  semana. As semanas de maior PSI continham o próprio evento de falha (25/05: F2; 13/04: F1) ou dias
  atípicos (18/05: o dia 20/05). Assim a regra confundiu a deriva causada pela falha com deriva sazonal, e
  as características "suspeitas" eram sinal do vazamento. O que tentar: calcular o PSI só nas janelas
  normais da validação. Não foi feito, para não mudar a regra depois de ver o resultado.
- **Limiar medido nas janelas do próprio ajuste.** O limiar do Isolation Forest é o quantil 99,9% dos
  scores das janelas normais usadas para treiná-lo, porque o Isolation Forest não tem *out-of-bag*. Isso
  tende a dar um limiar um pouco baixo, com mais alarmes do que o previsto na operação.
- **O desempate favorece o modelo mais conservador.** Por alarmes falsos por dia, o Isolation Forest
  venceu (0,893 contra 3,035), mas na validação do bloco A o combinado detectava 71,2 das 81 janelas de
  falha, contra 38,6 do Isolation Forest. A regra prioriza poucos alarmes falsos, uma escolha de
  operação, não uma verdade.

## 3. Domain shift: a queda está na decisão, não na ordenação (resultados da etapa 6, execução única)

- **Ordenação:** a PR-AUC do modelo principal foi 0.9561 no público (em 1 evento, F3, 579 janelas) e
  0.2848 no privado (em 1 evento, F4, 56 janelas), contra 0,093 / 0,004 do score constante e 0,432 / 0,062
  do Random Forest de referência (`main.pdf`, tabela C.4). Reponderada para 1%: 0.7080 e 0.5006, contra
  0.194 (pior bloco) e 0.304 na validação. A ordenação se manteve no evento de julho (em 1 evento, 56
  janelas).
- **Decisão:** o limiar congelado (0,637955, com persistência 3 de 4) não disparou em nenhum dos dois
  eventos (em 1 evento cada): matriz de confusão VN 5624 · FP 1 · FN 579 · VP 0 no público e VN 14729 ·
  FP 0 · FN 56 · VP 0 no privado. A acurácia ficou igual à de "sempre normal" (0.9065 × 0.9067 e
  0.9962 × 0.9962). Essa é a queda a relatar.

### Teste da hipótese do limiar — POSTERIOR AO TESTE, não usado para escolher nada
Regra e lista de dias atípicos registradas antes de calcular (commit `86b6854`, `DIAGNOSTICO_LIMIAR.md`).
Hipótese: o limiar foi inflado pelos dias atípicos do treino (12/03, 29/03, 12/04, 13/05, 20/05; mais
18/04, o F1) e/ou bloqueado pela persistência. Limiar sem os dias atípicos: 0,628181 (27901 janelas
normais de referência, contra 29200).

| Configuração | Público (F3, em 1 evento): detectou? / janelas de falha com alarme / atraso do 1º alarme / alarmes falsos por dia | Privado (F4, em 1 evento): detectou? / janelas com alarme / alarmes falsos por dia |
|---|---|---|
| Limiar congelado, com persistência (oficial) | não / 0 de 579 / — / 0,04 | não / 0 de 56 / 0 |
| Limiar congelado, sem persistência | sim / 28 / 10,1 h depois do início / 0,12 | não / 0 / 0,05 |
| Sem dias atípicos, com persistência | sim / 31 / 16,3 h depois / 0,04 | não / 0 / 0 |
| Sem dias atípicos, sem persistência | sim / 127 / 9,0 h depois / 0,15 | não / 0 / 0,11 |

Leitura:
- No público, as duas causas contribuem. Qualquer uma das correções faria detectar o F3, mas só 9 a 16 h
  depois do início documentado, embora o score suba exatamente no início (figura do evento).
- No privado, a hipótese **não** se confirma: nenhuma configuração detecta o F4. O maior score dentro do
  evento é 0,6225, abaixo até do limiar sem dias atípicos. O vazamento de julho, no verão, afasta o
  compressor do normal menos do que os de junho e maio: o score sobe de ~0,45 para ~0,55–0,62.
- Conclusão: um limiar fixo, escolhido no treino, não transfere entre eventos. Isso confirma o
  `main.pdf`, seção 8.4.1 ("ordenar bem e escolher o limiar são dois problemas"). O que tentar: recalibrar
  o limiar com um período de referência recente (seção 7.5.5) ou limpar a referência de dias atípicos
  antes do congelamento.

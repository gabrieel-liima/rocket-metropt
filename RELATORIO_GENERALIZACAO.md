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

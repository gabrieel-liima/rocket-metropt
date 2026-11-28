# Diagnóstico do limiar — POSTERIOR AO TESTE, não usado para escolher nada

Registrado no git **antes** de calcular qualquer número deste diagnóstico nos testes, mas **depois** da
execução única da etapa 6, que mostrou o limiar congelado sem disparo nos dois eventos. O limiar
congelado (0,637955) e os resultados da etapa 6 **não mudam**. Este diagnóstico só testa uma hipótese
sobre a falha do limiar e entra no relatório como achado.

## Hipótese
O limiar congelado é o quantil 99,9% dos scores das janelas normais do treino inteiro. Essas janelas
incluem dias de carga contínua sem falha documentada, que têm scores de nível de falha e empurram o
quantil para cima. Uma segunda causa possível é a persistência "3 de 4": no público, 26 janelas passaram do
limiar, mas nunca 3 em 4 seguidas.

## Regra de "dia atípico" (calculada só no treino oficial)
- Ciclo de trabalho diário = fração das leituras do dia com `Motor_current` > 5 A (compressor em carga),
  como no exercício 5 do complementar 01 e na seção 1 do complementar 03.
- Só dias com pelo menos 1000 leituras (de 8640 num dia completo).
- **Dia atípico** = ciclo de trabalho diário acima de 40%.

Lista produzida (treino oficial, 119 dias com ≥ 1000 leituras):

| Dia | Ciclo de trabalho | Leituras | Falha documentada no dia |
|---|---|---|---|
| 12/03/2020 | 0.564 | 8202 | não |
| 29/03/2020 | 1.000 | 7199 | não |
| 12/04/2020 | 0.637 | 7125 | não |
| 18/04/2020 | 0.989 | 8663 | sim (F1) |
| 13/05/2020 | 0.439 | 8716 | não |
| 20/05/2020 | 0.964 | 7462 | não |

É a mesma lista da seção 1 do complementar 03. As janelas do dia 18/04 já estavam fora da referência,
porque são janelas de falha.

## Limiar alternativo
- Mesmo modelo principal congelado (sem retreinar), mesmo quantil 99,9%.
- Referência = scores das janelas normais do treino oficial, **excluídas** as janelas que começam ou
  terminam num dia atípico.

## O que se mede (público e privado, com os scores gravados na execução única)
Para cada configuração: evento detectado (sim/não), janelas de falha com alarme, antecedência do primeiro
alarme em relação ao início documentado, alarmes falsos por dia e episódios falsos por dia.

1. Limiar congelado COM persistência 3 de 4 (o resultado oficial da etapa 6, para comparação).
2. Limiar congelado SEM persistência.
3. Limiar sem os dias atípicos COM persistência 3 de 4.
4. Limiar sem os dias atípicos SEM persistência.

O resultado vai para o `RELATORIO_GENERALIZACAO.md` como "teste da hipótese, posterior ao teste, não usado
para escolher nada", funcione ou não.

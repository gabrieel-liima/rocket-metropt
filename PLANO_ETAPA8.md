# Etapa 8 — generalização e explicabilidade (escolhas registradas antes de calcular)

Análise das execuções congeladas: nenhum modelo é retreinado para substituir o principal, nenhum limiar muda.
Os únicos modelos treinados aqui servem para medir (auditoria do sorteio, teste de sanidade, o modelo do
bloco A já usado na etapa 4).

## 1. Auditoria: sorteio × walk-forward (só o treino oficial)
- Sorteio: 80% das janelas do treino para ajuste e 20% para validação, sementes 0 a 4.
- Contaminação: fração das janelas de validação que têm uma vizinha (janela anterior ou seguinte, que
  compartilha 30 leituras) no ajuste. Esperado ≈ 1 − 0,2² = 96% (aula 5, seção 6).
- PR-AUC do Isolation Forest e do Random Forest no sorteio × no bloco A do walk-forward, reponderada para 1%,
  média de 5 sementes.

## 2. Número local × número honesto
Dos arquivos já gravados: walk-forward (etapa 3) × público e privado (etapa 6, em 1 evento cada), separando
a ordenação (PR-AUC) da decisão (evento detectado no limiar congelado).

## 3. Explicação de janelas concretas (modelo principal congelado)
- **F4 (privado) e F2 (treino, maio):** a janela de maior score dentro do intervalo documentado, entre as
  janelas com duração ≤ 15 min (sem buraco dentro).
- **z-score** = a característica padronizada exatamente como o modelo a vê: (valor − média) ÷ desvio das
  janelas normais do treino, guardados no modelo congelado. As 10 maiores em |z|.
- **Teste físico:** ciclo de trabalho (fração das leituras com `Motor_current` > 5 A) e número de partidas do
  compressor (passagens de ≤ 5 A para > 5 A) na janela e nas 2 h anteriores, comparados com a mediana das
  janelas normais do treino. Vazamento esperado: carga contínua, quase sem partidas.

## 4. Um alarme falso explicado: 20/05 (dia atípico, sem falha registrada)
- Modelo do bloco A (ajuste até 30/04, semente 42), o mesmo da evidência da etapa 4, para quem 20/05 está
  fora da amostra.
- A janela normal de maior score em 20/05; z-scores contra as janelas normais do ajuste do bloco A; o mesmo
  teste físico.

## 5. Teste de sanidade
- Importância por permutação do principal congelado no **privado** (queda da PR-AUC, 5 repetições), com os
  rótulos verdadeiros e com os rótulos **embaralhados** (semente 0).
- A explicação passa no teste se, com rótulos embaralhados, as quedas ficam perto de zero e a ordem das
  características muda (correlação de Spearman entre as duas listas).

## 6. As variantes no privado
Dos arquivos da etapa 6: principal × sem suspeitas × sem nível do óleo, lidos pelo critério da aula 5,
seção 15 ("se no teste novo sobe, era atalho").

Cada figura responde: faz sentido físico ou é atalho? Cada frase da explicação aponta para um número
calculado e gravado em `resultados/etapa8_generalizacao_explicacao/`.

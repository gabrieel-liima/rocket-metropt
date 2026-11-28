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

## Complemento pedido na revisão da etapa 8 (registrado antes de calcular)
O teste da seção 5 acima mede outra coisa: **a importância medida depende dos rótulos de avaliação** (mesmo
modelo, rótulos embaralhados só na hora de medir). O teste de sanidade do curso (aula 5, seção 14) é "treine o
mesmo modelo com os rótulos embaralhados e compare": uma explicação só vale se muda quando o **modelo** muda.

### 7a. Random Forest do bloco A (exatamente o teste da aula)
- Modelo real: Random Forest do bloco A (ajuste até 30/04, semente 42). Modelo lixo: o mesmo, treinado com
  `y` do ajuste embaralhado (semente 0).
- Importância por permutação dos dois na validação do bloco A (queda da PR-AUC, 5 repetições); PR-AUC dos dois.
- Comparação dos perfis: Spearman entre as listas e quantas das 10 maiores coincidem.

### 7b. Isolation Forest (não usa rótulos)
- Detector lixo: as janelas normais de referência com **cada coluna embaralhada independentemente**
  (semente 0), o que destrói a estrutura conjunta e mantém a distribuição de cada característica. Mesmos
  hiperparâmetros e semente 42. Dois pares: (i) treino oficial inteiro, para o F4 e o F2 (o real é o principal
  congelado); (ii) ajuste do bloco A, para o 20/05 (o real é o modelo do bloco A da seção 4).
- **Esperado por construção:** os z-scores serão idênticos, porque usam só a média e o desvio de cada
  característica, que o embaralhamento por coluna preserva. Por isso a comparação das 3 janelas inclui uma
  **importância local por oclusão**: queda do score da janela quando cada característica é trocada pela
  mediana das janelas normais de referência. As 10 maiores quedas do real × do lixo, por janela.
- PR-AUC dos dois no privado (o real é o principal congelado) e importância por permutação global dos dois no
  privado (5 repetições), com Spearman e as 10 maiores em comum.
- Se as explicações do real e do lixo ficarem parecidas, isso é relatado.

### Ajuste do 7a, antes de rodar de novo
Para seguir exatamente a aula 5, seção 14: o Random Forest real e o lixo são comparados pela **MDI**
(`feature_importances_`) e pela **permutação com 20 repetições** (e não 5). Motivo: na primeira execução, com 5
repetições, as 10 maiores quedas do Random Forest real saíram todas iguais (~0,0011), porque, com 84
características correlacionadas, embaralhar uma só quase não muda a ordenação. O 7b não muda.

### Correção do motivo acima (registrada depois da nova execução)
O motivo escrito no ajuste do 7a estava errado. As 10 barras "iguais (~0,0011)" do Random Forest real eram um
**erro da figura**: o eixo x do painel do modelo real foi compartilhado com o do modelo lixo e cortou as barras
no limite daquele painel. Na nova execução, as quedas do Random Forest real são de ~0,35 (`DV_pressure_pico_a_pico`
0,3548). A mudança para MDI e 20 repetições continua valendo, porque é o que a aula 5, seção 14, faz; a figura foi
corrigida (cada linha agora usa o maior dos dois limites).

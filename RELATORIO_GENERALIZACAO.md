# Relatório de generalização — Equipe Rocket (MetroPT-3)

Estrutura do `main.pdf`, seção 7.7: (1) auditoria, (2) sorteio × walk-forward, (3) *domain shift* e
hipóteses, (4) o que tentar. Todo número do teste vale para **1 evento** (F3 no público, F4 no privado).
Cada número aponta para um arquivo em `resultados/`.

**Resumo em uma frase:** a ordenação se manteve no evento de julho (em 1 evento, 56 janelas), mas a decisão
falhou: o limiar congelado não disparou em nenhum dos dois eventos de teste.

## 1. Auditoria

### Divisão e janelas
- Divisão oficial por data (treino < 05/06, público 05–30/06, privado ≥ 01/07); janelas formadas dentro de cada
  conjunto. Nenhuma janela atravessa a divisão (testes em `tests/`).
- Validação dentro do treino por walk-forward, com folga de 1 janela entre ajuste e validação: 0 janelas
  compartilham leituras (etapas 2 e 3).
- Características só da própria janela; padronização, limiar e z-scores aprendidos só com as janelas normais
  do ajuste; submissão com o score bruto, sem normalizar pelo teste.
- Teste avaliado **uma única vez**, depois do congelamento (`CONGELADO.json`, log com hashes em
  `resultados/etapa6_teste/log_execucao.txt`).

### Vazamento encontrado e corrigido: ranks do candidato combinado
- **O que era:** nas etapas 3 e 4, o candidato combinado calculava o rank de cada janela dentro de toda a
  validação, comparando cada janela com o futuro.
- **Como foi encontrado:** ao implementar o limiar (etapa 5), o score precisou ser calculado janela a janela;
  a revisão do Gabriel classificou a diferença como vazamento.
- **Efeito:** no bloco A, a PR-AUC reponderada do combinado caiu de 0.7435 (vazado, descartado) para 0.4768
  (causal); o "combinado sem suspeitas", de 0.4110 para 0.3031; o "combinado sem nível do óleo", de 0.7537
  para 0.4231.
- **Correção:** commit `5c03f7c`, com o percentil em relação às janelas normais do ajuste. O vencedor não muda:
  no bloco B o combinado é o próprio Isolation Forest, e no bloco A o Isolation Forest não usa ranks.

### Reprodutibilidade entre máquinas
Byte a byte vale na mesma máquina. Entre máquinas, valem os scores idênticos. No Colab, a reprodução teve o
mesmo vencedor, os mesmos limiares e as mesmas métricas, com o sha256 dos modelos diferente. A causa são os
últimos bits da média e do desvio guardados no modelo, que mudam com as instruções vetoriais da CPU (testado
numa CPU simulada, sem AVX2/AVX-512). A maior diferença de score nas 20989 janelas dos testes foi 1,11e-16,
medida no Colab e também na simulação (`resultados/reprodutibilidade/INVESTIGACAO_HASH.md`).

## 2. Sorteio × walk-forward
Fonte: `resultados/etapa8_generalizacao_explicacao/explicacao.json`, figura `auditoria_sorteio_x_walkforward.png`.

- **Contaminação do sorteio:** com 80% das janelas do treino sorteadas para ajuste, **95,8%** das janelas de
  validação têm uma vizinha (que compartilha 30 leituras) no ajuste (média de 5 sementes). O esperado era
  1 − 0,2² = 96% (aula 5, seção 6).
- **PR-AUC reponderada para 1%, média de 5 sementes:**

| Modelo | Sorteio de janelas (vazado) | Walk-forward, bloco A (maio) | Walk-forward, pior bloco |
|---|---|---|---|
| Random Forest | 0.9854 [0.980–1.000] | 0.8940 [0.863–0.907] | 0.0100 (abril: não existe antes da 1ª falha) |
| Isolation Forest | 0.2257 [0.193–0.267] | 0.3036 [0.232–0.431] | 0.1944 (abril) |

- **Leitura:** o sorteio infla o modelo **supervisionado**: com a vizinha da janela de falha no ajuste, o Random
  Forest "reconhece" a mesma falha (0.985 contra 0.894). O Isolation Forest não usa rótulos e não ganha com o
  sorteio (0.226 contra 0.304). A maior queda do Random Forest, porém, não é a do sorteio: é a do pior bloco,
  porque antes da primeira falha ele não existe.

## 3. Domain shift: a ordenação se manteve, a decisão falhou

### Número local × número honesto
Figura `local_x_honesto.png`.

| | Validação abril (F1) | Validação maio (F2) | Teste público (F3, em 1 evento) | Teste privado (F4, em 1 evento) |
|---|---|---|---|---|
| PR-AUC reponderada para 1% | 0.194 (média de 5 sementes) | 0.304 (média de 5 sementes) | 0.708 | 0.501 |
| PR-AUC bruta | — | — | 0.9561 | 0.2848 |
| Alarme no evento (limiar + 3 de 4) | 3 de 5 sementes | 5 de 5 sementes | **não** | **não** |

- **Ordenação:** no privado, 0.2848 (em 1 evento, 56 janelas), contra 0,004 do score constante e 0,062 do Random
  Forest de referência (`main.pdf`, tabela C.4). A ordenação se manteve no evento de julho.
- **Decisão:** o limiar congelado (0,637955, com persistência 3 de 4) não disparou em nenhum dos dois eventos:
  VN 5624 · FP 1 · FN 579 · VP 0 no público e VN 14729 · FP 0 · FN 56 · VP 0 no privado. A acurácia ficou igual à
  de "sempre normal" (0.9065 × 0.9067 e 0.9962 × 0.9962). **Essa é a queda a relatar.**

### Teste da hipótese do limiar — POSTERIOR AO TESTE, não usado para escolher nada
Regra e lista de dias atípicos registradas antes de calcular (commit `86b6854`, `DIAGNOSTICO_LIMIAR.md`).
Hipótese: o limiar foi inflado pelos dias atípicos do treino (12/03, 29/03, 12/04, 13/05, 20/05; mais 18/04, o
F1) e/ou bloqueado pela persistência. Limiar sem os dias atípicos: 0,628181 (27901 janelas normais de
referência, contra 29200).

| Configuração | Público (F3, em 1 evento): detectou? / janelas de falha com alarme / atraso do 1º alarme / alarmes falsos por dia | Privado (F4, em 1 evento): detectou? / janelas com alarme / alarmes falsos por dia |
|---|---|---|
| Limiar congelado, com persistência (oficial) | não / 0 de 579 / — / 0,04 | não / 0 de 56 / 0 |
| Limiar congelado, sem persistência | sim / 28 / 10,1 h depois do início / 0,12 | não / 0 / 0,05 |
| Sem dias atípicos, com persistência | sim / 31 / 16,3 h depois / 0,04 | não / 0 / 0 |
| Sem dias atípicos, sem persistência | sim / 127 / 9,0 h depois / 0,15 | não / 0 / 0,11 |

- No público, as duas causas contribuem: qualquer correção faria detectar o F3, mas só 9 a 16 h depois do
  início documentado, embora o score suba exatamente no início (figura `evento_0605_publico.png`).
- No privado, a hipótese **não** se confirma: o maior score dentro do F4 é 0,6225, abaixo até do limiar sem dias
  atípicos. O vazamento de julho afasta o compressor do normal menos do que o de maio (maior score 0,6471 no F2).

### A explicação usada para questionar o modelo (uma só história, tópicos 4 e 5)
Figuras `zscores_janelas.png`, `fisica_corrente_motor.png` e `sanidade_importancia.png`.

1. **O que o modelo usa.** Antes de congelar (etapa 4), a importância por permutação na validação apontou
   características que também tinham deriva semanal (PSI acima do teto do ajuste): eram suspeitas de atalho.
   O nível do óleo (`Oil_temperature_media`, PSI 3,578 contra teto 2,669) ficou em 11º lugar.
2. **A hipótese.** Atalho sazonal: o modelo estaria usando o que muda com a estação, e não o vazamento (aula 5,
   seção 15: "óleo quente = falha").
3. **O teste.** Removemos as características e medimos de novo, com as variantes congeladas junto com o
   principal. Critério da aula 5, seção 15: "se no teste novo sobe, era atalho".

| PR-AUC (em 1 evento por teste) | Principal | Sem suspeitas | Sem nível do óleo |
|---|---|---|---|
| Validação, pior bloco (reponderada, média de 5 sementes) | 0.1944 | 0.1698 | 0.2133 |
| Teste público (F3) | 0.9561 | 0.9506 | 0.9444 |
| Teste privado (F4) | **0.2848** | 0.1717 | 0.2474 |

   **No teste novo, as duas variantes desceram.** Pelo critério da aula 5, nem as "suspeitas" nem o nível do
   óleo eram atalho. Pela regra anti-troca, o principal não mudaria de qualquer forma.
4. **Por que eram sinal: a explicação de janelas concretas.** Para a janela de maior score dentro de cada
   evento (sem buraco nos dados), os z-scores mostram o que se afastou do normal:
   - **F4 (julho, privado, 15/07 17:44, score 0,6225):** centroide espectral do óleo (z = 9,39), do TP3 (5,62) e
     dos reservatórios (5,44); cruzamentos do óleo (4,95); H1 com rms e média baixos (−4,57 e −4,06).
   - **F2 (maio, 30/05 04:24, score 0,6471):** frequência dominante do H1 (11,25), centroide do óleo (9,08),
     cruzamentos do óleo (7,46), centroide do H1 (7,44).
   - **O nível do óleo não está entre as 10 maiores** em nenhuma das duas janelas.
   - **Física:** nas duas janelas, o compressor ficou em carga 100% do tempo, com 0 partidas (F2) e 2 partidas
     (F4) nas 2 h anteriores. Na mediana das janelas normais do treino, a carga é 0% na janela e 7,9% nas 2 h,
     com 5 partidas. Um vazamento obriga o compressor a trabalhar sem parar. Sem o ciclo liga-desliga de ~25
     min, os sinais de pressão e temperatura perdem a oscilação lenta: a energia sobe para frequências mais
     altas (centroide e frequência dominante maiores) e o sinal cruza a própria média mais vezes. **Faz sentido
     físico; não é atalho.**
5. **Um alarme falso explicado: 20/05.** Com o modelo do bloco A (para o qual 20/05 está fora da amostra), a
   janela de 20/05 02:32 teve score 0,6632, a 4ª maior entre 8022 janelas normais da validação. Ela tem o mesmo
   perfil físico de um vazamento: 100% em carga na janela e 99,4% nas 2 h anteriores, com 4 partidas. Os maiores
   z-scores são a frequência dominante do H1 (13,72) e a pressão DV (10,84). Hipótese: vazamento não registrado,
   **não confirmável sem o registro da empresa**.
6. **O que sustenta cada tipo de explicação.**
   - **Os z-scores das janelas não usam rótulos:** são o quanto cada característica da janela se afasta da média
     das janelas normais, com a média e o desvio guardados no modelo. As explicações locais se sustentam pelo
     **teste físico** (ciclo de trabalho e partidas do compressor), não pelo teste de sanidade.
   - **O teste de sanidade vale para a importância global.**

### Teste de sanidade (aula 5, seção 14: "treine o mesmo modelo com os rótulos embaralhados e compare")
Fonte: `resultados/etapa8_generalizacao_explicacao/sanidade_modelo.json`, figura `sanidade_modelo_real_x_lixo.png`.
Escolhas registradas antes de calcular (`PLANO_ETAPA8.md`, complemento).

O teste do Random Forest foi **rodado de novo** depois de ajustado para o formato da aula 5, seção 14: comparação pela MDI (`feature_importances_`) e pela permutação com 20 repetições, em vez de 5. O ajuste foi registrado em `PLANO_ETAPA8.md` antes da nova execução (commit 9ade0b1); os números abaixo são os dessa nova execução. O motivo escrito no ajuste estava errado (era um erro de eixo na figura, não quedas degeneradas), e a correção também está registrada em `PLANO_ETAPA8.md`.

| | Modelo real | Modelo "lixo" | Comparação dos perfis |
|---|---|---|---|
| Random Forest, bloco A (lixo: rótulos do ajuste embaralhados), PR-AUC na validação de maio | 0.8982 | 0.0074 (acaso 0.0100) | MDI: Spearman 0,001, 0 das 10 maiores em comum; permutação (20 repetições): Spearman 0,012, 2 em comum |
| Isolation Forest (lixo: cada coluna das janelas normais embaralhada), PR-AUC no privado (em 1 evento) | 0.2848 | 0.2718 | permutação: Spearman 0,832, 7 das 10 maiores em comum |

- **Random Forest: passa.** Sem rótulos verdadeiros, ele não aprende nada, e a explicação muda por completo: o
  real usa a pressão DV, o TP2 e o H1 (rms e média); o lixo espalha a importância por características sem relação.
- **Isolation Forest: não passa no sentido forte, e isso é relatado.** O detector lixo, que só conhece a
  distribuição de cada característica isolada, quase empata (0.2718 contra 0.2848) e tem uma importância global
  parecida. As 10 maiores quedas na oclusão das 3 janelas coincidem em 5 (F4), 5 (F2) e 8 (20/05) de 10.
  Leitura: as janelas de vazamento são extremas **em cada característica isolada**, e o que o Isolation Forest
  aproveita é sobretudo isso, não a estrutura conjunta entre os sensores. A importância global do Isolation
  Forest descreve **quais características ficam extremas no vazamento** (uma propriedade dos dados), mais do que
  algo específico aprendido pelo modelo. Isso é coerente com o complementar 03, seção 3.2, em que o ciclo de
  trabalho sozinho (0.4365) superou o Isolation Forest com 85 características (0.3362).
- **Teste complementar (não é o do curso):** com o mesmo modelo congelado, a importância por permutação no
  privado foi medida com os rótulos verdadeiros e com os rótulos de avaliação embaralhados. A maior queda vai de
  0,0403 para 0,0014: **a importância medida depende dos rótulos de avaliação.** Esse teste passa quase sempre e
  prova pouco; por isso não é apresentado como o teste de sanidade (figura `sanidade_importancia.png`).

## 4. O que tentar e limitações encontradas
- **Recalibrar a decisão, não a ordenação.** O ranqueamento transferiu; o limiar fixo não. Tentar recalibrar o
  limiar com um período de referência recente (`main.pdf`, seção 7.5.5) ou limpar a referência de dias atípicos
  antes do congelamento.
- **PSI só nas janelas normais.** Na etapa 4, as semanas de maior PSI continham o próprio evento de falha (25/05:
  F2; 13/04: F1) ou dias atípicos (18/05: o dia 20/05). A regra confundiu deriva causada pela falha com deriva
  sazonal. Tentar o PSI só nas janelas normais. Não foi feito, para não mudar a regra depois de ver o resultado.
- **Limiar medido nas janelas do próprio ajuste.** O Isolation Forest não tem *out-of-bag*; o quantil 99,9% foi
  calculado sobre as mesmas janelas usadas no treino.
- **O desempate favorece o modelo mais conservador.** Por alarmes falsos por dia, o Isolation Forest venceu
  (0,893 contra 3,035), mas na validação do bloco A o combinado detectava 71,2 das 81 janelas de falha, contra
  38,6 do Isolation Forest.
- **Rótulos imperfeitos.** O F1 está anotado como o dia inteiro, e o modelo alarmou em só 2 das 290 janelas; os
  dias de carga contínua sem registro (como 20/05) parecem vazamentos não documentados.
- **Poucos eventos.** Cada número de teste vem de 1 evento. Nenhuma conclusão aqui vale como estimativa estável
  de desempenho.

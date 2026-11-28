# Guia de estudo para a banca — Equipe Rocket (MetroPT-3)

Apresentação em 30/11/2026: 5 min de fala e 2 min de perguntas. Este guia tem quatro partes:
1. cada decisão do pipeline, em 2–3 frases;
2. as perguntas prováveis, com resposta curta;
3. as perguntas difíceis que os slides vão provocar;
4. um roteiro cronometrado (até ~50 s) para cada um dos 5 objetivos, que somam menos de 5 min.

No fim há uma "cola" com os números e a fonte de cada um.

Regra de ouro ao responder: **todo número de teste vem com "em 1 evento".** O teste público tem só o F3 e o
privado só o F4. Se não souber, diga o que mediram e onde está (`RELATORIO_GENERALIZACAO.md`).

---

## 1. As decisões, uma a uma

**Rótulo.** O CSV do MetroPT-3 não tem coluna de falha. O rótulo vem dos 4 intervalos de vazamento de ar
documentados: F1 (18/04), F2 (29–30/05), F3 (05–07/06) e F4 (15/07). Cada janela que toca um intervalo é
"falha" (rótulo "qualquer", como no janelamento oficial).

**Divisão.** Usamos a divisão oficial por data:
- treino até 04/06, com F1 e F2;
- teste público de 05/06 a 30/06, com F3;
- teste privado a partir de 01/07, com F4.

Por data, e não por sorteio, porque janelas vizinhas são quase iguais. Um sorteio põe o mesmo trecho no
treino e na validação.

**Preparação.** Não interpolamos nem preenchemos buracos com o valor seguinte (bfill), porque isso usa o
futuro. Os buracos ficam marcados. A padronização usa só estatísticas do treino.

**Janelas.** 60 leituras (~10 min, uma leitura a cada ~10 s) com passo de 30, como no janelamento oficial.
Assim os ids das nossas janelas são comparáveis com os do curso e do placar. A janela é causal: só olha para
trás.

**Características.** 84 = 7 sensores × 12 medidas de tempo e de frequência (média, RMS, pico a pico,
centroide espectral etc.), as mesmas da aula 5, seção 12. Com elas, os números de referência do curso se
reproduzem no mesmo ambiente.

**Validação.** Walk-forward com 2 blocos dentro do treino, um por evento:
- bloco A: ajuste até 30/04, validação em maio, com F2;
- bloco B: ajuste até 31/03, validação em abril, com F1.

A folga de 1 janela entre ajuste e validação deixa 0% de janelas contaminadas. No sorteio seriam 95,8%. Usamos
5 sementes (0 a 4).

**Reponderação para 1%.** Os blocos têm prevalências diferentes (1,00% e 4,38%), e a PR-AUC depende da
prevalência. Então damos peso às janelas normais para que a prevalência efetiva seja 1% nos dois (aula 5,
seção 3). Só assim dá para comparar os blocos.

**Critério de escolha.** Registrado em `CRITERIO.md` antes do walk-forward (commit 985285a): **vence a melhor
nota no pior bloco**. Um modelo que não pode ser treinado num bloco leva a nota do score constante, porque na
operação ele não existiria. Em caso de empate, vence quem dá menos alarmes falsos por dia.

**Algoritmo.** Isolation Forest com 300 árvores, treinado só com janelas normais. Ele aprende o normal e não
precisa de falhas anteriores. Ganhou pelo pior bloco: 0,19 contra 0,01 do Random Forest, que não existe em
abril. Empatou com o combinado e venceu no desempate: 0,893 contra 3,035 alarmes falsos por dia.

**Limiar.** Quantil 99,9% dos scores das janelas normais do treino, mais persistência: alarme só com 3 de 4
janelas seguidas acima. Tudo só com o treino. Na validação, deu cerca de 1 episódio falso a cada 4 dias.

**Congelamento.** `CONGELADO.json` guarda o sha256 dos modelos e o limiar (0,637955). Antes do teste, uma
trava confere três coisas:
- os hashes;
- o código de 10 funções;
- a configuração.

O teste roda uma única vez (`resultados/etapa6_teste/EXECUCAO_UNICA.json`).

**Variantes "sem atalho".** Na etapa 4, uma regra escrita antes marcou 16 características suspeitas de atalho,
pela importância e pelo PSI. A variante sem o nível do óleo veio depois, declarada. As duas foram congeladas
junto e pioraram no privado (0,172 e 0,247 contra 0,285, em 1 evento): as características eram sinal.

**Explicabilidade.** Para a janela mais suspeita do F4, usamos z-scores contra o normal do treino (sem
rótulos), oclusão e o teste físico: fração do tempo em carga (corrente do motor > 5 A) e número de
partidas. O teste de sanidade da aula 5, seção 14, compara cada modelo com um modelo "lixo".

**Reprodutibilidade.** Um comando, com versões fixadas, roda tudo. A reprodução é medida em dois níveis:
- scores iguais: no Colab, a maior diferença foi 1,11e-16;
- arquivo idêntico: só na mesma máquina, porque outra CPU muda os últimos bits das somas.

---

## 2. Perguntas prováveis (resposta curta)

1. **Por que detecção de anomalias e não classificação?**
   Só há 2 eventos de falha no treino. Um classificador decora as falhas que viu, e antes da 1ª falha ele nem
   existe. O detector aprende o normal e não depende de a próxima falha se parecer com as anteriores.

2. **Como vocês sabem que não há vazamento?**
   - A divisão é por data.
   - As janelas são causais e há folga de 1 janela: 0% de janelas contaminadas, contra 95,8% no sorteio.
   - A normalização usa só o treino.
   - O teste rodou uma vez, depois de congelar, com hashes no log.

   E pegamos um vazamento nosso: os ranks do combinado usavam o futuro (0,744 → 0,477), e corrigimos.

3. **O que é o score constante na tabela?**
   É dar a mesma nota para todas as janelas. A PR-AUC dele é a prevalência: 0,093 no público e 0,004 no
   privado. É o "acaso", a linha que qualquer modelo tem que superar.

4. **Por que o público deu 0,956 e o privado só 0,285?**
   O F3 tem 579 janelas de falha num conjunto com 9,3% de falhas. O F4 tem 56 janelas, com 0,38%. A PR-AUC
   cai com a prevalência, e o F4 é um vazamento mais fraco. Reponderados para 1%: 0,71 e 0,50. Cada número
   é de 1 evento.

5. **O que a matriz de confusão mostra?**
   No limiar congelado houve 0 verdadeiros positivos nos dois testes. No público houve 1 alarme falso em 26
   dias, e no privado nenhum. O limiar ficou conservador demais.

6. **Por que 3 de 4 janelas?**
   Para não alarmar por um pico isolado: reduz os alarmes falsos. O custo é atraso e, aqui, eventos perdidos.
   Mostramos isso no diagnóstico posterior.

7. **O que o PSI mediu?**
   Quanto a distribuição de cada característica muda por semana, contra o normal do ajuste (aula 5,
   seção 17). Nós o usamos para marcar características suspeitas. Lição aprendida: o PSI deve ser medido só
   nas janelas normais, senão a própria falha conta como "deriva".

8. **Qual a diferença entre ordenação e decisão?**
   Ordenação é se as janelas de falha recebem score maior que as normais (PR-AUC). Decisão é se o score passa
   do limiar. A primeira se manteve no evento novo; a segunda falhou.

9. **Os números de vocês batem com os do curso?**
   No nosso ambiente, o próprio código da aula 4 dá 0,284 e 0,900, iguais aos nossos. Os publicados (0,302 e
   0,851) vêm de outras versões das bibliotecas. No teste, nosso privado dá 0,285, e o Isolation Forest da
   aula 5 dá 0,292 (mesmo método, versões diferentes).

10. **Como a IA foi usada?**
    Código e textos com apoio de IA. Cada etapa foi conferida e aprovada pelo Gabriel antes da seguinte
    (`APROVACOES.md`). Cada commit diz o que teve IA e como foi verificado, e os prompts estão em
    `ia/prompts/`. Erro da IA pego na revisão: o vazamento do futuro nos ranks do combinado.

---

## 3. Perguntas difíceis que os slides vão provocar

**"Se o limiar não disparou, o modelo serve para quê?"**
Como foi entregue, congelado, ele não teria avisado nem no F3 nem no F4. Isso é honesto e está no slide.
Mas o score ordena bem: no privado, as janelas do F4 ficam acima de quase todas as normais (PR-AUC 0,285,
75× o acaso; ROC-AUC 0,983; em 1 evento). Ou seja, o problema está no limiar, não no score. Com um limiar
recalibrado com referência recente, ou usando o score como fila de inspeção, ele serve. É o próximo passo, e
não dá para prometer antes de testar em outro evento.

**"Por que não baixaram o limiar depois de ver o teste?"**
Porque aí o teste vira treino. Um limiar escolhido olhando o teste dá um número inalcançável na operação,
onde não se conhece a falha antes. O protocolo foi: congelar e avaliar uma vez. Fizemos um diagnóstico
posterior, declarado, sem mudar nada. Sem os dias atípicos, o limiar cai para 0,628: o F3 seria detectado com
9–16 h de atraso, mas o F4 continuaria sem alarme (máximo 0,6225). Nem baixando o limiar "olhando" ele
resolveria o F4.

**"O IF 'lixo' quase empata: a explicação vale alguma coisa?"**
Vale, mas pelo motivo certo. O detector lixo só conhece cada característica isolada e chega a 0,272 contra
0,285, com 7 das 10 maiores importâncias em comum. Então o Isolation Forest aponta o que é **extremo nos
dados**, não algo sutil que só ele aprendeu. Quem sustenta a explicação é o teste físico: 100% do tempo em
carga e 2 partidas em 2 h, contra 6% e 5 partidas numa janela normal. É exatamente o que um vazamento faz: o
compressor não consegue encher e não desliga. Os z-scores não usam rótulo. O Random Forest passa no teste
(0,898 contra 0,007).

**"Por que o Random Forest perdeu, se era melhor em maio?"**
Em maio (bloco A) ele é muito melhor: 0,894 contra 0,304. Mas em abril (bloco B) não há nenhuma falha antes,
então não existe Random Forest para treinar. Na operação, o sistema ficaria sem detector, o mesmo que o score
constante (0,01). A regra era o pior bloco, escrita antes de rodar. E o teste confirmou o risco: o Random
Forest do professor fica com 0,062 no privado, muito abaixo do nosso 0,285 (o acaso é 0,004; em 1 evento).

**"Vocês já sabiam pela aula 5 que o IF ganhava. Como garantem que não escolheram por isso?"**
Sabíamos, e a aula 5 até revela a PR-AUC de teste do Isolation Forest. Não dá para "esquecer" isso, então
mostramos que a escolha seguiu uma regra escrita antes e que podia ter dado outro resultado:
- o critério está em `CRITERIO.md`, commit 985285a, antes do walk-forward;
- a regra do pior bloco tem um motivo estrutural (não existe classificador antes da 1ª falha), e não o
  teste;
- o combinado empatou com o Isolation Forest, e quem decidiu foi o desempate por alarmes falsos, também
  escrito antes;
- as mudanças posteriores estão datadas e explicadas;
- nenhum número de teste entrou em nenhuma escolha, e o teste rodou uma vez;
- o que não sabíamos, e mostramos, é que o limiar não dispararia.

**"O que é PR-AUC reponderada e por que não usar acurácia?"**
A PR-AUC é a área sob a curva precisão × revocação. Ela só olha a classe rara. Reponderar é dar peso às
janelas normais para que a prevalência efetiva seja 1%, e assim comparar blocos com prevalências diferentes
(1% e 4,38%; aula 5, seção 3). A acurácia não serve: com 0,38% de falhas, dizer sempre "normal" dá 0,9962, e a
nossa acurácia no limiar é exatamente essa. A ROC-AUC também fica alta (0,983) sem dizer muito, porque os
normais dominam. Por isso ela aparece como secundária.

Outras que podem surgir:
- **"E o alarme de 20/05?"** É uma hipótese que não dá para confirmar: a janela tem o padrão físico de
  vazamento (100% em carga), mas não há registro de falha nesse dia.
- **"Por que o F4 é mais fraco?"** Hipótese: o vazamento de julho, no verão, afasta menos o compressor do
  normal. O score máximo do F4 foi 0,6225.
- **"Por que o Colab dá sha256 diferente?"** Outra CPU soma em outra ordem e muda os últimos bits. Os scores
  diferem em no máximo 1,11e-16, e as métricas e os limiares são iguais.

---

## 4. Roteiros cronometrados (fala total de 5 min)

Tempo estimado a ~140 palavras por minuto, ritmo de fala calmo. Cada roteiro tem no máximo ~120 palavras.

**Objetivo 1 — Problema e decisão inicial (slide 2)** — ~40 s (93 palavras)

"Trabalhamos na trilha difícil, o MetroPT-3: o compressor de ar de um trem do Metrô do Porto. A falha é
vazamento de ar. O dado não tem rótulo: ele vem de 4 intervalos documentados, 2 no treino, 1 em cada teste. O
número que decidiu: 1,25% das janelas do treino são falha, 371 em 29.571, mas de só 2 eventos. Com 2 eventos,
um classificador decora as falhas que viu, e antes da primeira falha ele nem existe. Por isso escolhemos
detecção de anomalias, com Isolation Forest, que aprende só o comportamento normal."

**Objetivo 2 — Pipeline e métodos (slides 3 e 4)** — ~47 s (109 palavras)

"Um comando faz tudo: baixa os dados, divide por data, cria janelas de cerca de 10 minutos, extrai 84
características, treina, congela, avalia e explica. Nada usa o futuro: as janelas olham só para trás e a
padronização usa só o treino. Escrevemos o critério antes de rodar: vence a melhor nota no pior bloco de um
walk-forward com abril e maio. O Random Forest vence em maio, mas em abril não existe, porque não há falha
antes. O Isolation Forest venceu e, no empate com o combinado, deu três vezes menos alarmes falsos. O limiar é
o quantil 99,9% dos normais do treino, com 3 de 4 janelas."

**Objetivo 3 — Resultados (slide 5)** — ~38 s (88 palavras)

"O teste rodou uma única vez, depois de congelar o modelo. Na ordenação, o resultado é bom: PR-AUC de 0,285 no
privado, 75 vezes o acaso e 4,6 vezes o Random Forest do professor; 0,956 no público. Cada teste tem um evento
só. A PR-AUC é a métrica principal porque, com 0,38% de falhas, a ROC-AUC e a acurácia ficam altas sem dizer
muito. A matriz mostra o limite: no limiar congelado não houve nenhum alarme nos eventos, e a acurácia é igual
à de dizer sempre normal."

**Objetivo 4 — Generalização (slide 6)** — ~39 s (90 palavras)

"A ordenação se manteve no evento novo: reponderada, 0,50 no privado contra 0,19 a 0,30 na validação. A
decisão, não, e por motivos diferentes. No F3, dias atípicos do treino inflaram o limiar: sem eles, num teste
feito depois e declarado, o F3 seria detectado com 9 a 16 horas de atraso. No F4, isso não explica: o score
máximo fica abaixo até desse limiar menor. A hipótese é que o vazamento de julho afasta menos o compressor do
normal. Tirar as características suspeitas de atalho piorou: elas eram sinal."

**Objetivo 5 — Explicabilidade (slide 7)** — ~41 s (95 palavras)

"Esta é a janela mais suspeita do F4, e ela não alarmou: score 0,622, abaixo do limiar de 0,638. As
características mais afastadas do normal são os centroides espectrais do óleo, do TP3 e dos reservatórios. O
gráfico mostra o porquê: no normal, o compressor liga e desliga; no vazamento, fica 100% do tempo em carga,
com 2 partidas em 2 horas. No teste de sanidade, o Random Forest passa; no Isolation Forest, um detector lixo
quase empata. Ele aponta o que é extremo nos dados, e quem sustenta a explicação é o teste físico."

**Fechamento (slide 8)** — ~11 s (26 palavras)

"Em resumo: ordenamos bem a falha nova de julho, mas o limiar fixo não disparou. Ordenar e decidir são dois problemas. Próximo passo: recalibrar o limiar."

**Soma: ~216 s (3 min 36 s).** A folga até 5 min cobre a capa e as trocas de slide e de
apresentador. Se o tempo apertar, corte a última frase de cada roteiro.

---

## 5. Cola de números (com a fonte)

| Número | O que é | Fonte |
|---|---|---|
| 1,25% (371 / 29.571) | janelas de falha no treino | `resultados/etapa1_dados` |
| 0,19 (abril) · 0,30 (maio) | Isolation Forest na validação, reponderada 1%, 5 sementes | `resultados/etapa3_walkforward/walkforward.json` |
| 0,894 (maio) · 0,01 (abril) | Random Forest na validação (em abril vale o constante) | idem |
| 0,893 × 3,035 | alarmes falsos/dia: Isolation Forest × combinado (desempate) | `resultados/etapa5_limiar`, `ERRATA_combinado.md` |
| 0,637955 | limiar congelado | `CONGELADO.json` |
| 0,956 · 0,285 | PR-AUC público · privado, **em 1 evento** | `resultados/etapa6_teste/metricas_teste.json` |
| 0,71 · 0,50 | os mesmos, reponderados para 1% | `RELATORIO_GENERALIZACAO.md` |
| 0,998 · 0,983 | ROC-AUC público · privado (secundária) | `metricas_teste.json` |
| 0,9065 / 0,9067 · 0,9962 / 0,9962 | acurácia no limiar / "sempre normal", público · privado | idem |
| 0,093 · 0,004 | score constante (= prevalência) | idem |
| 0,432 · 0,062 | Random Forest do professor | `main.pdf`, C.4 |
| 0 VP | verdadeiros positivos nos dois testes, no limiar congelado | matrizes, slide 5 |
| 0,172 · 0,247 | privado sem as 16 suspeitas · sem o nível do óleo | `metricas_teste.json` |
| 0,628181 | limiar sem dias atípicos (posterior, só diagnóstico) | `diagnostico_limiar.json` |
| 9–16 h | atraso do F3 com limiares posteriores | idem |
| 0,6225 | score máximo do F4 (15/07 17:44) | `explicacao.json` |
| 100%, 2 · 6%, 5 | em carga e partidas nas 2 h até a janela: F4 · normal da figura (16/03; 6,5%, arredondado para 6% no slide) | `explicacao.json` |
| 0,898 → 0,007 | sanidade do Random Forest (real → lixo) | `sanidade_modelo.json` |
| 0,285 × 0,272 | sanidade do Isolation Forest (real × lixo), em 1 evento | idem |
| 95,8% | janelas contaminadas no sorteio | `explicacao.json` |
| 1,11e-16 | maior diferença de score Colab × oficial | `APROVACOES.md` (etapa 7) |

## 6. Pontos para a banca, por etapa (resumo)
1. **Dados:** rótulo dos 4 intervalos; divisão oficial por data; contagens conferidas com a aula 2.
2. **Validação:** folga de 1 janela; constante, Isolation Forest e Random Forest no bloco A; código da aula 4
   reproduzido no nosso ambiente.
3. **Walk-forward:** critério escrito antes; pior bloco; 5 sementes; reponderação para 1%.
4. **Diagnóstico:** regra das suspeitas escrita antes; variantes congeladas junto.
5. **Limiar:** só com o treino; desempate por alarmes falsos; congelamento com hashes; vazamento do combinado
   pego e corrigido.
6. **Teste:** execução única; ordenação boa, decisão sem disparo; diagnóstico posterior declarado.
7. **Reprodução:** um comando; Colab com diferença de 1,11e-16; sha256 só se repete na mesma máquina.
8. **Generalização e explicação:** auditoria do sorteio; teste físico; teste de sanidade da aula 5, seção 14.
9. **Relatório:** tudo o que foi tentado, com as limitações.
10. **Slides:** matriz principal no limiar congelado; acurácia ao lado da de "sempre normal".

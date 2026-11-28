# Critério de escolha do modelo

Nenhum número dos testes público ou privado entra na escolha. Eles são calculados uma única vez,
depois do congelamento (etapa 6).

Histórico deste arquivo:
- **Versão 1** (commit 985285a): registrada antes da etapa 3.
- **Versão 2**: registrada **depois de vermos a etapa 3** e antes de calcular qualquer número
  novo, a pedido da revisão do Gabriel. Mudanças: (a) a PR-AUC de cada bloco passa a ser reponderada para
  uma prevalência comum; (b) entra o candidato combinado (média dos ranks), seguindo a aula 5, seção 18.1,
  lição 1 ("combine scores"), e o exercício 12. O público e o privado continuam intocados.
- **Versão 3**: registrada depois da tabela do critério v2 e antes da etapa 4, a pedido da
  revisão do Gabriel. Detalha a medida do desempate (alarmes falsos por dia; na prática, o bloco A decide) e
  para qual modelo a variante é construída.
- **Adendo após a etapa 4** (seção no fim): variante "sem nível do óleo" e regra anti-troca, registradas
  depois de ver a etapa 4 e antes de calcular a variante nova.

## Candidatos
- score constante (linha de base trivial);
- Isolation Forest, ajustado só com as janelas normais do ajuste;
- Random Forest com `class_weight="balanced"`;
- **combinado** (incluído na versão 2): média dos ranks percentuais do Isolation Forest e do Random Forest,
  com a mesma semente para os dois. No bloco A usa os dois. No bloco B, onde o Random Forest não pode
  existir, usa só o Isolation Forest, como seria na operação.
  **Correção após a etapa 5 (vazamento encontrado na revisão):** o "rank" calculado dentro de toda a
  validação compara cada janela com o futuro. O rank válido é **causal**: o percentil de cada score em
  relação às janelas normais do ajuste (Isolation Forest: scores no ajuste; Random Forest: out-of-bag). No
  bloco A, o combinado causal tem 0.4768 [0.384–0.605]; o ~~0.7435~~ anterior está vazado e foi
  descartado. O vencedor não muda: no bloco B o combinado é o próprio Isolation Forest, e no bloco A o
  Isolation Forest não usa ranks (resultados/etapa3_walkforward/ERRATA_combinado.md);
- a variante sem as características suspeitas, definida na etapa 4 pela regra abaixo.

## Blocos de validação (walk-forward, dentro do treino oficial, folga de 1 janela)
- Bloco A: ajuste até 30/04, validação de 01/05 a 04/06 (evento F2), prevalência 1,00%.
- Bloco B: ajuste até 31/03, validação de 01/04 a 30/04 (evento F1), prevalência 4,38%.

## Medida
1. Em cada bloco, a PR-AUC de cada candidato é medida com 5 sementes (0 a 4). Registram-se a média e a
   faixa mínimo–máximo.
2. **Prevalência comum (versão 2).** Como os blocos têm prevalências diferentes, a PR-AUC de cada bloco
   é **reponderada para 1%**: os exemplos normais recebem peso para que a prevalência efetiva seja 1%, como
   na aula 5, seção 3. Escolhemos a reponderação, e não o lift (PR-AUC ÷ prevalência), porque a aula 5,
   seção 3, diz que "nem a razão PR-AUC/prevalência nem a precisão numa revocação fixa resolvem: as duas
   também mudam com a prevalência". O valor de 1% é a prevalência do bloco A, então nele a reponderação
   não muda nada. O lift e a PR-AUC bruta são mostrados só como referência.
3. Nota do candidato = a **menor** média reponderada entre os dois blocos (o pior bloco).
4. **Modelo que não pode ser treinado num bloco.** Antes da primeira falha não existe classificador: no
   bloco B não há nenhuma janela de falha antes de abril, e um modelo supervisionado não tem o que
   aprender. Na operação, em abril, ele não existiria, e o sistema ficaria sem detector, o mesmo que dar
   um score constante. Nesse bloco, o candidato recebe a PR-AUC do score constante (1% depois de
   reponderado). Não se inventa outro modelo para ocupar o lugar. O resultado de cada candidato só no
   bloco A é mostrado à parte, para não esconder o ponto forte do Random Forest.

## Escolha
- Vence o candidato de maior nota (pior bloco, reponderado).
- **Empate:** as faixas mínimo–máximo do pior bloco dos dois candidatos se sobrepõem. Nesse caso vence o
  que dispara menos alarmes falsos na validação com o limiar da etapa 5 (quantil 99,9% dos scores normais
  de referência).
- **Como se mede o desempate (versão 3):** alarmes falsos **por dia** (janelas normais acima do limiar ÷
  dias da validação), em cada um dos dois blocos, média de 5 sementes; vale a média dos dois blocos. No
  empate entre o Isolation Forest e o combinado, os dois são idênticos no bloco B. **Na prática, o bloco A
  decide.**
- Se nenhum candidato superar o score constante no pior bloco, isso é relatado como resultado, e o
  candidato de maior média entre os blocos é o escolhido.

## Regra das características suspeitas (etapa 4, registrada antes de rodar)
Só dados do treino oficial; nada dos testes.
1. **Modelos diagnosticados:** o Isolation Forest, nos blocos A e B, e o Random Forest, só no bloco A
   (o único em que ele existe). Os dois são treinados com a semente 42 e o ajuste de cada bloco. Como o
   desempate só acontece na etapa 5, os dois diagnósticos são feitos agora (versão 3).
2. **Importância por permutação** na validação de cada bloco: queda da PR-AUC ao embaralhar cada uma das
   84 características, 5 repetições. "Importante" = queda média maior que 2 desvios das repetições e entre
   as 10 maiores do bloco.
3. **PSI semanal** de cada característica, comparando cada semana completa da validação com as janelas
   normais do ajuste do mesmo bloco (como na aula 5, seção 17). O **teto** de cada característica é o
   maior PSI semanal dela dentro do próprio período de ajuste. "Deriva" = alguma semana da validação acima
   desse teto.
4. **Suspeita** = importante **e** com deriva, em pelo menos um dos blocos.
5. **Variante** = o modelo sem as características suspeitas e sem as que têm correlação absoluta acima
   de 0,95 com elas, nas janelas normais do ajuste do bloco A (senão, uma cópia quase idêntica
   substituiria a que foi removida).
   **Para qual modelo (versão 3):** a variante é construída para o modelo que vencer o desempate da
   etapa 5.
   - Se vencer o Isolation Forest, as características saem dele.
   - Se vencer o combinado, saem do Isolation Forest dentro dele, e também do Random Forest dentro dele se
     a regra as apontar no Random Forest.

   Para não precisar calcular nada depois do desempate, as duas variantes possíveis (Isolation Forest sem
   as suspeitas, e combinado sem as suspeitas) são medidas na etapa 4, pelo mesmo walk-forward. Na etapa 5,
   só a do vencedor segue adiante.
6. Os z-scores dos alarmes falsos de maio servem de evidência complementar, descrita no relatório; não
   entram na regra.
7. Se nenhuma característica for suspeita, isso é relatado, e não há variante.
8. A variante é medida pelo mesmo critério e congelada junto com o principal. (O texto anterior deste
   item dizia que o principal seria "o de maior nota entre o vencedor e a variante"; ele foi substituído
   pela regra anti-troca abaixo, decidida na revisão da etapa 4, antes de qualquer número da etapa 5.)

## Adendo após a etapa 4 (registrado antes de calcular a variante nova)
Decidido pelo Gabriel na revisão da etapa 4, depois de ver os resultados da etapa 4. A regra das
características suspeitas fica como está (sem versão nova); a ideia de calcular o PSI só nas janelas
normais vai para o relatório de generalização, como limitação encontrada.

### Variante "sem nível do óleo" (incluída depois da etapa 4)
- **Por quê:**
  - a aula 5, seção 15, cita "óleo quente = falha" como o atalho típico do MetroPT-3;
  - o método da mesma seção é "remova a suspeita e compare: se o desempenho no treino cai pouco e no
    teste novo sobe, era atalho";
  - o nosso número: na etapa 4, `Oil_temperature_media` teve PSI semanal máximo de 3,578 na validação do
    bloco A, contra um teto de 2,669 no ajuste, e ficou em 11º lugar na importância do Isolation Forest,
    uma posição fora do corte da regra.
- **O que sai:** `Oil_temperature_media` e as suas quase cópias, isto é, as características com
  correlação absoluta acima de 0,95 com ela, calculada só nas janelas normais do ajuste do bloco A.
- **Para qual modelo:** como a variante "sem suspeitas", é construída para o modelo que vencer o
  desempate da etapa 5 (do Isolation Forest e, no combinado, também do Random Forest dentro dele). As
  duas versões possíveis são medidas agora, para não calcular nada depois do desempate.
- O resultado na validação (blocos A e B) é mostrado na mesma tabela das outras variantes.

### Regra anti-troca
- O **modelo principal** é o escolhido por este critério entre os candidatos de base (score constante,
  Isolation Forest, Random Forest, combinado), na validação.
- As variantes ("sem suspeitas" e "sem nível do óleo") servem **só para testar hipóteses**. Elas são
  congeladas junto com o principal e medidas no público e no privado uma única vez.
- Mesmo que uma variante vá melhor no privado, ela **não substitui** o principal: isso entra no relatório
  e no slide como achado.

## Modelo final
- O candidato escolhido é retreinado com todo o treino oficial e com a semente fixada na configuração
  (42), e só então pontua o público e o privado.
- A configuração principal e a variante são congeladas juntas (etapa 5), com o hash registrado em
  `CONGELADO.json`.

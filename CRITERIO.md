# Critério de escolha do modelo

Nenhum número dos testes público ou privado entra na escolha. Eles são calculados uma única vez,
depois do congelamento (etapa 6).

Histórico deste arquivo:
- **Versão 1** (commit 985285a): registrada antes da etapa 3.
- **Versão 2** (este texto): registrada **depois de vermos a etapa 3** e antes de calcular qualquer número
  novo, a pedido da revisão do Gabriel. Mudanças: (a) a PR-AUC de cada bloco passa a ser reponderada para
  uma prevalência comum; (b) entra o candidato combinado (média dos ranks), seguindo a aula 5, seção 18.1,
  lição 1 ("combine scores"), e o exercício 12. O público e o privado continuam intocados.

## Candidatos
- score constante (linha de base trivial);
- Isolation Forest, ajustado só com as janelas normais do ajuste;
- Random Forest com `class_weight="balanced"`;
- **combinado** (incluído na versão 2): média dos ranks percentuais do Isolation Forest e do Random Forest,
  com a mesma semente para os dois. No bloco A usa os dois. No bloco B, onde o Random Forest não pode
  existir, usa só o Isolation Forest, como seria na operação;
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
  que dispara menos alarmes falsos na validação (média dos dois blocos) com o limiar da etapa 5 (quantil
  99,9% dos scores normais de referência).
- Se nenhum candidato superar o score constante no pior bloco, isso é relatado como resultado, e o
  candidato de maior média entre os blocos é o escolhido.

## Regra das características suspeitas (etapa 4, registrada antes de rodar)
Só dados do treino oficial; nada dos testes.
1. **Modelo diagnosticado:** o componente do candidato vencedor que existe nos dois blocos, o Isolation
   Forest (se o vencedor for o Random Forest, o próprio Random Forest, no bloco A). Treinado com a semente
   42 e o ajuste de cada bloco.
2. **Importância por permutação** na validação de cada bloco: queda da PR-AUC ao embaralhar cada uma das
   84 características, 5 repetições. "Importante" = queda média maior que 2 desvios das repetições e entre
   as 10 maiores do bloco.
3. **PSI semanal** de cada característica, comparando cada semana completa da validação com as janelas
   normais do ajuste do mesmo bloco (como na aula 5, seção 17). O **teto** de cada característica é o
   maior PSI semanal dela dentro do próprio período de ajuste. "Deriva" = alguma semana da validação acima
   desse teto.
4. **Suspeita** = importante **e** com deriva, em pelo menos um dos blocos.
5. **Variante** = o candidato vencedor sem as características suspeitas e sem as que têm correlação
   absoluta acima de 0,95 com elas nas janelas normais do ajuste (senão, uma cópia quase idêntica
   substituiria a que foi removida).
6. Os z-scores dos alarmes falsos de maio servem de evidência complementar, descrita no relatório; não
   entram na regra.
7. Se nenhuma característica for suspeita, isso é relatado, e não há variante.
8. A variante é medida pelo mesmo critério. Na etapa 5, o principal é o de maior nota entre o vencedor e a
   variante; os dois são congelados juntos.

## Modelo final
- O candidato escolhido é retreinado com todo o treino oficial e com a semente fixada na configuração
  (42), e só então pontua o público e o privado.
- A configuração principal e a variante são congeladas juntas (etapa 5), com o hash registrado em
  `CONGELADO.json`.

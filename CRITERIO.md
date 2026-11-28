# Critério de escolha do modelo (escrito e versionado ANTES de rodar o walk-forward)

Este arquivo foi registrado no git antes da execução da etapa 3. Nenhum número dos testes público
ou privado entra na escolha. Eles são calculados uma única vez, depois do congelamento (etapa 6).

## Candidatos
- score constante (linha de base trivial);
- Isolation Forest, ajustado só com as janelas normais do ajuste;
- Random Forest com `class_weight="balanced"`;
- a variante sem as características suspeitas definida na etapa 4, pelos mesmos critérios.

## Blocos de validação (walk-forward, dentro do treino oficial, folga de 1 janela)
- Bloco A: ajuste até 30/04, validação de 01/05 a 04/06 (evento F2).
- Bloco B: ajuste até 31/03, validação de 01/04 a 30/04 (evento F1).

## Medida
1. Em cada bloco, a PR-AUC de cada candidato é medida com 5 sementes (0 a 4). Registram-se a média e a
   faixa mínimo–máximo.
2. Nota do candidato = a **menor** média entre os dois blocos (o pior bloco).
3. **Modelo que não pode ser treinado num bloco.** No bloco B não há nenhuma janela de falha antes de
   abril, então um classificador supervisionado não tem o que aprender. Na operação, em abril, esse
   modelo simplesmente não existiria, e o sistema ficaria sem detector, o mesmo que dar um score
   constante. Por isso, nesse bloco, o candidato recebe a PR-AUC do score constante (a prevalência do
   bloco). Não se inventa outro modelo para ocupar o lugar.

## Escolha
- Vence o candidato de maior nota (pior bloco).
- **Empate:** as faixas mínimo–máximo do pior bloco dos dois candidatos se sobrepõem. Nesse caso
  vence o que dispara menos alarmes falsos na validação (média dos dois blocos) com o limiar da
  etapa 5 (quantil 99,9% dos scores normais de referência).
- Se nenhum candidato superar o score constante no pior bloco, isso é relatado como resultado, e o
  candidato de maior média entre os blocos é o escolhido.

## Modelo final
- O algoritmo escolhido é retreinado com todo o treino oficial e com a semente fixada na configuração
  (42), e só então pontua o público e o privado.
- A configuração principal e a variante da etapa 4 são congeladas juntas (etapa 5), com o hash
  registrado em `CONGELADO.json`.

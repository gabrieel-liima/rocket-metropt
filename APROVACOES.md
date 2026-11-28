# Registro de aprovações

Cada etapa só avança depois da revisão e da aprovação do Gabriel. O texto de cada aprovação é o que ele ditou
(a grafia do nome foi padronizada a pedido dele na etapa 7).

Etapa 1 — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026. Conferido: tabela de contagens comparada com as
saídas dos notebooks das aulas 1 a 3. A comparação dos números foi feita com apoio de um segundo
assistente de IA, usado como revisor; eu li o resultado e os pontos de explicação antes de aprovar.

Etapa 2 — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026. Conferido: tamanhos do ajuste e da validação
(21468/290 e 8103/81) e acaso (0,010), iguais à aula 4, seção 7; diferença do Random Forest
explicada pela versão do scikit-learn (main.pdf B.4). Comparação feita com apoio de um segundo
assistente de IA, usado como revisor; li o resultado e a explicação antes de aprovar.

Etapa 3 — revisada por Gabriel Vitorio Lima e Lima em 28/11/2026. Conferido: blocos e contagens; decisão de manter o
scikit-learn 1.9.1 (Colab sem reinício). Pedidas correções no critério: prevalência e modelo
combinado. Revisão feita com apoio de um segundo assistente de IA; li e decidi.

Etapa 3 (critério v2) — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026. Conferido: reponderação para 1%
conforme a aula 5, seção 3 (a sugestão do revisor de usar o lift estava errada e foi corrigida);
empate estrutural entre Isolation Forest e combinado; regra mantida sem favorecer nenhum dos dois.
Revisão feita com apoio de um segundo assistente de IA; li e decidi.

Etapa 4 — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026. Conferido: regra registrada antes dos resultados;
tabela com o número que tornou cada característica suspeita; a piora das variantes e a explicação
(PSI medido em semanas com falha). Decisões: manter a regra; incluir a variante 'sem nível do
óleo', declarada como posterior à etapa 4. Revisão feita com apoio de um segundo assistente de
IA; li e decidi.

Etapa 5 — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026. Conferido: limiar só com o treino; desempate pela
regra v3 (0,893 × 3,035 alarmes falsos/dia); CONGELADO.json com os hashes. Identificado vazamento
do futuro nos ranks do combinado nas etapas 3 e 4 (corrigido nos documentos; não afeta o
vencedor). Revisão feita com apoio de um segundo assistente de IA; li e decidi.

Etapa 6 — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026. Conferido: log da execução única com hashes; PR-AUC
0,956 (público) e 0,285 (privado) contra as linhas de base do main.pdf C.4; matriz de confusão;
limiar sem disparo nos dois eventos. Revisão feita com apoio de um segundo assistente de IA; li e
decidi.

Etapa 7 — execução no Colab feita por Gabriel Vitorio Lima e Lima em 28/11/2026: sem erros; métricas e limiares iguais aos oficiais; sha256 dos modelos diferente
(investigado no item 1). Revisão com apoio de um segundo assistente de IA; li e decidi.

Etapa 7 — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026. Execução final no Colab clonando do GitHub: 0 erros; modelos equivalentes (maior diferença de
score 1,11e-16, medida no Colab); sha256 diferente entre máquinas, como investigado. Revisão
feita com apoio de um segundo assistente de IA; li e decidi.

Etapa 8 — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026, com
ajustes no teste de sanidade (versão da aula 5, seção 14) e na redação do 20/05. Revisão feita com
apoio de um segundo assistente de IA; li e decidi.

Etapas 9 e 10 — aprovadas por Gabriel Vitorio Lima e Lima em 28/11/2026, com ajustes nos slides 5, 6 e 7. Revisão feita com apoio de um segundo assistente de IA; li e decidi.

Etapa 11 — aprovada por Gabriel Vitorio Lima e Lima em 28/11/2026, com correção de um número no guia (acaso do privado = 0,004) e roteiros ajustados ao tempo. Revisão feita com apoio de um segundo assistente de IA; li e decidi.

Entrega final — notebook executado no Colab por Gabriel Vitorio Lima e Lima em 28/11/2026 (commit 955f1f5): 0 erros, modelos equivalentes (1,11e-16). Revisão feita com apoio de um segundo assistente de IA; li e decidi.

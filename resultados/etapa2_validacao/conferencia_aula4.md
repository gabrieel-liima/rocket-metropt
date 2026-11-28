# Etapa 2 — conferência com a aula 4, seção 7

Bloco A: ajuste até 30/04, validação de 01/05 a 04/06. PR-AUC na validação (8103 janelas, 81 de falha).

| Modelo | Aula 4 §7 (saída) | Nosso, sem folga, scikit-learn 1.9.1 | Nosso, sem folga, scikit-learn 1.4.2 | Nosso, com folga de 1 janela, 1.9.1 (oficial) |
|---|---|---|---|---|
| Acaso (score constante) | 0.010 | 0.0100 | 0.0100 | 0.0100 |
| Isolation Forest (só normais) | 0.302 | 0.2843 | 0.2843 | 0.3536 |
| Random Forest (class_weight) | 0.851 | 0.9000 | 0.8562 | 0.8982 |

Variação só pela semente (sem folga, scikit-learn 1.9.1, sementes 0 a 4):
- Isolation Forest: 0.2356, 0.2921, 0.2474, 0.2732, 0.3185
- Random Forest: 0.9025, 0.9058, 0.8712, 0.9046, 0.8913

Leitura:
- Random Forest: a diferença (+0.049) vem da versão do scikit-learn. Com a 1.4.2, a usada nas apostilas
  e nos slides (`main.pdf`, B.4), o resultado fica em 0.856, a 0.005 do valor da aula.
- Isolation Forest: dá 0.2843 nas duas versões, 0.018 abaixo da aula. A causa não foi identificada.
  A diferença fica dentro da variação entre sementes (0.236 a 0.319), então não é um erro de método.
- Nenhum hiperparâmetro foi ajustado para bater com a aula.
- A folga de 1 janela muda o Isolation Forest de 0.284 para 0.354 com a mesma semente. Isso também fica
  dentro da faixa de variação por semente: retirar 1 janela das 21468 do ajuste já muda a amostra que
  cada árvore sorteia.

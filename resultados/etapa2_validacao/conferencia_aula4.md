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

## Conferência adicional (pedido da revisão da etapa 2)

O próprio código da aula 4 (células de leitura e janelamento e a seção 7, só a linha do XGBoost
removida) foi executado sem alterações sobre o mesmo arquivo da UCI:

| Ambiente | Isolation Forest (aula) | Isolation Forest (nosso) | Random Forest (aula) | Random Forest (nosso) |
|---|---|---|---|---|
| scikit-learn 1.9.1, numpy 2.5.3 | 0.2843 | 0.2843 | 0.9000 | 0.9000 |
| scikit-learn 1.4.2, numpy 2.5.5 | 0.2843 | 0.2843 | 0.8486 | 0.8486 |
| scikit-learn 1.4.2, numpy 1.26.4 | — | 0.2843 | — | 0.8562 |

Parâmetros comparados um a um, iguais: `IsolationForest(n_estimators=300, random_state=42, n_jobs=-1)`;
padronização com `normal.mean()` e `normal.std().replace(0, 1)` (pandas, ddof=1); mesma ordem das 84
colunas; janelas em float32 convertidas para float64 nas características.

Conclusão: o nosso código e o da aula são equivalentes; com o mesmo ambiente dão o mesmo número. O 0.302
e o 0.851 publicados vêm de um ambiente diferente dos testados aqui, e a diferença é das versões das
bibliotecas (main.pdf, B.4), não do método.

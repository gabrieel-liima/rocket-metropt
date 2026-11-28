# Por que o sha256 dos modelos mudou no Colab (etapa 7)

**O que aconteceu.** No Colab (Python 3.12.3, mesmas versões do `requirements.txt`), a reprodução teve o mesmo
vencedor, os mesmos limiares e as mesmas métricas no público e no privado. Só o sha256 dos três modelos foi
diferente (principal c0173764… → d41c7c35…; sem suspeitas a1748393… → 5d45f9c7…; sem nível do óleo
b69b976d… → e41f9036…). Numa cópia limpa nesta mesma máquina, com Python 3.12.3, os hashes tinham sido
idênticos.

**Hipóteses.** (a) O pickle/joblib não é determinístico entre máquinas. (b) Os números guardados no modelo
mudam nos últimos bits por causa da CPU.

**Teste.** Simulamos outra CPU nesta máquina: o numpy limitado ao conjunto básico de instruções
(`NPY_ENABLE_CPU_FEATURES="SSE SSE2 SSE3 SSSE3 SSE41 POPCNT SSE42"`, sem AVX2 nem AVX-512) e o OpenBLAS
como Haswell (`OPENBLAS_CORETYPE=Haswell`). Depois repetimos o congelamento e a etapa 6 numa pasta separada.

| Medida (CPU simulada × execução oficial) | Principal | Sem suspeitas | Sem nível do óleo |
|---|---|---|---|
| sha256 do arquivo igual? | não | não | não |
| Maior diferença na média da padronização | 1,14e-06 | 1,14e-06 | 1,14e-06 |
| Maior diferença no desvio da padronização | 4,44e-07 | 4,44e-07 | 4,44e-07 |
| Diferença no limiar | 0 | 0 | 0 |
| Maior \|Δscore\| dos dois modelos nas mesmas janelas (20989 janelas dos testes) | 0 | 0 | 0 |
| Maior \|Δscore\| das submissões, ponta a ponta (características calculadas em cada CPU) | 1,11e-16 | 1,11e-16 | 1,11e-16 |
| Janelas com \|Δscore\| > 1e-9 | 0 | 0 | 0 |

Controle: na mesma CPU, sem a restrição, o congelamento repetido gera arquivos idênticos aos oficiais (sha256
iguais e |Δ| = 0 em tudo). A diferença só aparece quando as instruções vetoriais usadas mudam. (Uma primeira
tentativa de simulação, com `NPY_DISABLE_CPU_FEATURES`, não teve efeito, porque os nomes das instruções não
valiam para esta versão do numpy, e foi descartada.)

**Conclusão.** Vale a hipótese (b). Em outra CPU, as somas em ponto flutuante (média, desvio e
características) são feitas em outra ordem pelas instruções vetoriais. Os últimos bits da média e do desvio
guardados no modelo mudam, e por isso os pontos de corte das árvores e o arquivo mudam. Os scores, não: o
Isolation Forest pontua pelo comprimento do caminho nas árvores, e diferenças dessa ordem não mudam o lado de
nenhum corte nas janelas avaliadas. A maior diferença de score medida foi 1,11e-16, o último bit de um
número de ponto flutuante.

**Consequência.** "Byte a byte" vale na mesma máquina. Entre máquinas, o que define a reprodução são os scores
idênticos janela a janela (|Δ| ≤ 1e-9), os limiares e as métricas: é o nível 1 da comparação do notebook. A
diferença máxima no Colab real foi medida na execução final (Gabriel, 28/11/2026, clonando do GitHub no commit
`b96b21c`, `notebooks/rocket_metropt_entregue.ipynb`): **1,11e-16** nas submissões e **0** com os dois modelos
pontuando as mesmas janelas, o mesmo resultado da simulação. Nível 1 (modelos equivalentes): True. Nível 2
(byte a byte): False, como esperado.

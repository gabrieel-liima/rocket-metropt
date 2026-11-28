# Etapa 7 (revisão) — hash diferente no Colab e comparação em dois níveis

Prompt principal (resumo):
> No Colab só o sha256 dos modelos diferiu. Investigue se é o pickle ou se os scores mudam: compare os scores
> de todas as janelas do público e do privado entre o modelo oficial e o reproduzido e informe a diferença
> máxima. Mude a comparação para dois níveis (modelos equivalentes, que define a reprodução; arquivo byte a
> byte, com a explicação) e ajuste os textos que dizem "byte a byte". Notebook clonando de REPO_URL, com o zip
> como alternativa.

Verificação: CPU simulada (numpy sem AVX2/AVX-512, OpenBLAS Haswell) reproduziu o sha256 diferente com
|Δscore| máximo de 1,11e-16 nas 20989 janelas; controle na mesma CPU com tudo idêntico.

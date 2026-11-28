# Etapa 1 — dados, janelas e esqueleto do pipeline

Prompt principal (resumo):
> Monte o esqueleto de `pipeline.py` com configuração em YAML: baixar o MetroPT-3 da UCI, rotular
> pelos 4 intervalos de falha do curso, aplicar a divisão oficial (treino < 05/06, público até 30/06,
> privado a partir de 01/07), gerar as janelas oficiais (7 sensores analógicos, 60 leituras, passo 30,
> rótulo "qualquer") e as 84 características da aula 5, seção 12. Confira as contagens com a aula 2,
> seção 9, e escreva testes só para os ids das janelas e o formato da submissão.

Verificação: contagens comparadas com a aula 2 §9 e a aula 1 §8; primeiras linhas de características
comparadas com a saída da aula 3 §8.1; `pytest` com 6 testes.

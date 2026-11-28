# Etapa 6 — avaliação única no público e no privado

Prompt principal (resumo):
> Antes de pontuar, confira os hashes dos modelos congelados, que as funções de pontuação são idênticas às
> do commit do congelamento e que a configuração não mudou; recuse rodar duas vezes. Score da submissão =
> score bruto do Isolation Forest (−score_samples), em [0, 1], sem normalizar pelo teste; PR-AUC e curva PR
> com ele; persistência 3 de 4 só nos alarmes e na matriz de confusão. Por evento: detectou? com quanta
> antecedência? Alarmes e episódios falsos por dia, para o principal e as duas variantes.

Verificação: simulação no bloco A da validação reproduz 0,3536 (etapa 2); a trava recusa hash alterado e
função alterada; validar_submissao da aula 5 em cada arquivo.

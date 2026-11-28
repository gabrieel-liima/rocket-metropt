# Etapa 2 — três modelos na validação oficial (bloco A)

Prompt principal (resumo):
> Separe o treino oficial em ajuste (até 30/04) e validação (01/05 a 04/06) por data, com folga de
> 1 janela. Treine o score constante, o Isolation Forest só com as janelas normais do ajuste
> (padronização aprendida no ajuste) e o Random Forest com class_weight, com os hiperparâmetros da
> aula 4, seção 7. Reproduza 0.302 / 0.851 / 0.010; se não bater, informe versões e diferença, sem
> ajustar até bater.

Verificação: tamanhos 21468/290 e 8103/81 iguais à aula 4 §7; o mesmo código rodado com o
scikit-learn 1.4.2 num ambiente separado; variação por semente medida (0 a 4).

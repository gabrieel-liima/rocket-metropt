# Equipe Rocket — diagnóstico de falhas no MetroPT-3 (trilha difícil)

Pipeline de um comando: do CSV bruto do MetroPT-3 (UCI nº 791) a um score de falha por janela oficial.

```
pip install -r requirements.txt
python pipeline.py --config config/rocket.yaml --etapa dados
```

(As demais etapas são documentadas à medida que entram no projeto.)

## Versões das bibliotecas e diferença com o curso

O `requirements.txt` fixa as versões exatas de scikit-learn, numpy, scipy e pandas, porque as duas primeiras
mudam os números: a mesma semente produz florestas diferentes em versões diferentes (`main.pdf`, B.4).

Na validação da aula 4, seção 7 (ajuste até 30/04, validação de 01/05 a 04/06), as saídas publicadas são
0,302 (Isolation Forest) e 0,851 (Random Forest). No nosso ambiente (scikit-learn 1.9.1, numpy 2.5.3), com o
mesmo método, dão 0,284 e 0,900. Rodamos o próprio código da aula 4, sem alterações, no nosso ambiente: ele
dá os mesmos 0,284 e 0,900. A diferença é das versões, não do método. Detalhes em
`resultados/etapa2_validacao/conferencia_aula4.md`.

Mantivemos o scikit-learn 1.9.1, e não a 1.4.2 do curso, porque a 1.4.2 exige numpy < 2: num Colab novo,
isso obrigaria a reiniciar a sessão no meio da execução. Mesmo com ela, o 0,851 não se reproduz exatamente.

## Uso de IA

O código foi gerado com apoio de um assistente de IA, sempre conferido contra o material do curso, os
testes e a revisão do Gabriel, que aprovou cada etapa antes da seguinte (`APROVACOES.md`). Cada commit
diz o que teve apoio de IA e como foi verificado, e os prompts principais estão em `ia/prompts/`.
Um erro da IA pego na revisão: o candidato combinado calculava os ranks sobre toda a validação, ou seja,
usava o futuro. O número vazado (0,744 no bloco A) caiu para 0,477 na versão causal (commit `5c03f7c`).
Também foram corrigidos um erro de arredondamento que fazia o combinado diferir do Isolation Forest no
bloco B e uma tentativa de registrar uma aprovação que ainda não tinha acontecido, bloqueada antes do
commit. Validamos tudo com dados reais: contagens comparadas com as saídas dos notebooks, o próprio
código da aula 4 rodado para comparação, e o congelamento reproduzido byte a byte.

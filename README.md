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

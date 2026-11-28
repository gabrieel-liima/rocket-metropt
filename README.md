# Equipe Rocket — diagnóstico de falhas no MetroPT-3 (trilha difícil)

Pipeline de um comando: do CSV bruto do MetroPT-3 (UCI nº 791) a um score de falha por janela oficial.

## Como rodar

**No Google Colab (o notebook avaliado):** envie `notebooks/rocket_metropt.ipynb` ao Colab, a primeira célula
clona https://github.com/gabrieel-liima/rocket-metropt (`REPO_URL`; vazio = enviar `rocket-metropt.zip`) e use "Executar tudo". O notebook cria um ambiente com as versões exatas
(sem reiniciar o Colab), roda os testes e o pipeline inteiro, e compara com a execução oficial (~25 min: o pipeline em ~20 min, mais a instalação; 1230 s na execução final).

**Localmente:**
```
pip install -r requirements.txt
ROCKET_SAIDA=resultados_reproducao python pipeline.py --config config/rocket.yaml --etapa tudo
ROCKET_SAIDA=resultados_reproducao python pipeline.py --etapa comparar_reproducao
pytest -q tests/
```
Sem `ROCKET_SAIDA`, o comando recusa rodar de novo, porque a execução oficial (pasta `resultados/`,
`CONGELADO.json`, avaliação única nos testes no commit `2db81ff`) já existe. Etapas avulsas: `--etapa dados`,
`validacao`, `walkforward`, `diagnostico`, `variante_oleo`, `limiar`, `congelar`, `teste`, `explicacao`,
`sanidade_modelo`.

**Reprodutibilidade, em dois níveis** (`--etapa comparar_reproducao`):
1. *Modelos equivalentes* (define a reprodução): mesmo vencedor, limiares iguais, scores iguais janela a janela
   (diferença ≤ 1e-9) e métricas iguais.
2. *Arquivo byte a byte* (sha256 dos modelos): só se repete na mesma máquina. Em outra CPU, a ordem das somas em
   ponto flutuante muda os últimos bits da média e do desvio guardados no modelo. O arquivo muda, os scores não:
   na execução final no Colab (clonando do GitHub, commit `b96b21c`), a maior diferença de score nas 20989
   janelas dos testes foi **1,11e-16**, e 0 com os dois modelos pontuando as mesmas janelas, com métricas e
   limiares iguais e sha256 diferente. O notebook executado no Colab entra como
`notebooks/rocket_metropt_entregue.ipynb` depois da execução final, que inclui a etapa 8. A simulação de outra CPU
   tinha dado o mesmo número (`resultados/reprodutibilidade/INVESTIGACAO_HASH.md`).

Validação do notebook do zero, num ambiente limpo nesta máquina (Python 3.12): sem erros, e reprodução igual à
oficial também byte a byte (`notebooks/rocket_metropt_executado_validacao_local.ipynb`).

## Resultado em resumo

Modelo principal: Isolation Forest (300 árvores, só janelas normais), escolhido pela melhor nota no pior
bloco do walk-forward, critério escrito antes (`CRITERIO.md`). Teste avaliado uma única vez após o
congelamento; cada teste tem **1 evento**:

| | Público (F3, em 1 evento) | Privado (F4, em 1 evento) |
|---|---|---|
| PR-AUC (principal) | 0,956 | 0,285 |
| Score constante (acaso) | 0,093 | 0,004 |
| Random Forest do professor (`main.pdf`, C.4) | 0,432 | 0,062 |
| ROC-AUC (secundária) | 0,998 | 0,983 |
| Acurácia no limiar / "sempre normal" | 0,9065 / 0,9067 | 0,9962 / 0,9962 |
| Verdadeiros positivos no limiar congelado | 0 | 0 |

A ordenação se manteve no evento novo, mas o limiar congelado não disparou em nenhum dos dois eventos. A
análise está em `RELATORIO_GENERALIZACAO.md`.

## Mapa do repositório

- **Código e configuração:** `pipeline.py` (todas as etapas) e `config/rocket.yaml`.
- **Notebooks:** `notebooks/` (o notebook do Colab e as execuções validadas).
- **Testes:** `tests/`.
- **Decisões registradas antes de calcular:** `CRITERIO.md`, `PLANO_ETAPA8.md` e `DIAGNOSTICO_LIMIAR.md`.
- **Modelo congelado:** `CONGELADO.json` (hashes e limiar).
- **Resultados:** `resultados/` (uma pasta por etapa; o teste único fica em `resultados/etapa6_teste/`).
- **Relatório:** `RELATORIO_GENERALIZACAO.md` (generalização, explicabilidade e limitações).
- **Apresentação:** `slides/rocket_apresentacao_final.pptx`, gerada por `ferramentas/figuras_slides.py` e
  `ferramentas/preenche_slides.py`.
- **Preparação para a banca:** `GUIA_DE_ESTUDO.md` (decisões, perguntas com resposta e roteiros).
- **Processo:** `APROVACOES.md` (a revisão de cada etapa) e `ia/prompts/` (os prompts principais).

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
código da aula 4 rodado para comparação, e a reprodução do pipeline inteiro: byte a byte na mesma máquina; no Colab, com os mesmos scores janela a janela (maior diferença medida no Colab: 1,11e-16), os mesmos limiares e as mesmas métricas.

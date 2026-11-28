import json, sys
celulas = []
def md(t): celulas.append({"cell_type": "markdown", "metadata": {}, "source": t.strip("\n")})
def code(t): celulas.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.strip("\n")})

md("""
# Equipe Rocket — Diagnóstico de falhas no MetroPT-3 (trilha difícil)

**Pipeline de um comando: do CSV bruto do compressor do Metrô do Porto ao score de falha por janela, com validação temporal, explicação e avaliação honesta.**

Integrantes: Gabriel Vitorio Lima e Lima, Danilo Cunha e James Sousa · Séries Temporais e Orquestração de Dados · 30/11/2026

### Como rodar (Google Colab)
1. Envie este notebook ao Colab e use **Ambiente de execução → Executar tudo**.
2. A primeira célula clona o repositório da equipe (**REPO_URL**, já preenchido: https://github.com/gabrieel-liima/rocket-metropt). Alternativa: deixe vazio e envie o arquivo `rocket-metropt.zip` quando a célula pedir.
3. A execução completa leva cerca de 25 minutos (o pipeline em ~20 min, mais a instalação): cria um ambiente com as versões exatas das bibliotecas (sem reiniciar o Colab), baixa os dados da UCI, roda os testes e o pipeline inteiro, e compara com a execução oficial.

### O que este notebook é, e o que não é
- **Reprodução:** o pipeline roda inteiro, do zero, na pasta `resultados_reproducao/`.
- **A avaliação oficial nos testes foi feita uma única vez**, no commit `2db81ff`, depois do congelamento (`CONGELADO.json`). Os números oficiais estão em `resultados/`. Aqui eles são reproduzidos e comparados, não escolhidos de novo.
- Cada decisão foi registrada antes dos resultados: `CRITERIO.md`, `DIAGNOSTICO_LIMIAR.md` e `APROVACOES.md`.
""")

code(r'''
# @title 1. Projeto: clonar do GitHub (REPO_URL) ou, como alternativa, enviar o zip
REPO_URL = "https://github.com/gabrieel-liima/rocket-metropt"  # @param {type:"string"}
# Repositório público da equipe. Vazio = enviar rocket-metropt.zip.
import os, sys, subprocess, zipfile, json
from pathlib import Path

EM_COLAB = "google.colab" in sys.modules

def achar_raiz():
    for p in [Path.cwd(), *Path.cwd().parents, Path("/content/rocket-metropt")]:
        if (p / "pipeline.py").exists() and (p / "CONGELADO.json").exists():
            return p
    return None

RAIZ = achar_raiz()
if RAIZ is None and REPO_URL.strip():
    destino = "/content/rocket-metropt" if EM_COLAB else str(Path.cwd() / "rocket-metropt")
    subprocess.run(["git", "clone", "-q", REPO_URL.strip(), destino], check=True)
    RAIZ = achar_raiz() or Path(destino)
if RAIZ is None and EM_COLAB:
    from google.colab import files
    print("REPO_URL vazio: envie o arquivo rocket-metropt.zip")
    enviado = files.upload()
    with zipfile.ZipFile(next(iter(enviado))) as z:
        z.extractall("/content")
    RAIZ = achar_raiz()
if RAIZ is None or not (RAIZ / "pipeline.py").exists():
    raise SystemExit("Projeto não encontrado: preencha REPO_URL, envie o zip ou rode dentro do projeto.")
os.chdir(RAIZ)
print("Projeto em:", RAIZ)
print("Commit atual:", subprocess.run(["git", "log", "--oneline", "-1"], capture_output=True, text=True).stdout.strip())
''')

code(r'''
# @title 2. Ambiente com as versões EXATAS do requirements.txt (num ambiente virtual: o Colab não precisa reiniciar)
VENV = RAIZ / "venv"
PY = VENV / "bin" / "python"
if not PY.exists():
    import shutil
    if shutil.which("uv"):
        UV = [shutil.which("uv")]
    else:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "uv"], check=True)
        UV = [sys.executable, "-m", "uv"]
    subprocess.run([*UV, "venv", "-q", "--python", "3.12", str(VENV)], check=True)
    subprocess.run([*UV, "pip", "install", "-q", "-p", str(PY), "-r", "requirements.txt"], check=True)
print(subprocess.run([str(PY), "-c", "import platform, numpy, pandas, scipy, sklearn; "
                      "print('python', platform.python_version(), '| numpy', numpy.__version__, '| pandas', pandas.__version__, "
                      "'| scipy', scipy.__version__, '| scikit-learn', sklearn.__version__)"],
                     capture_output=True, text=True).stdout)


def rodar(*args, ambiente=None):
    """Roda um comando com o Python do ambiente e mostra a saída enquanto ele roda."""
    env = {**os.environ, **(ambiente or {})}
    env.pop("MPLBACKEND", None)        # o backend do notebook não existe no ambiente do pipeline
    proc = subprocess.Popen([str(PY), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    for linha in proc.stdout:
        print(linha, end="")
    if proc.wait() != 0:
        raise RuntimeError(f"o comando falhou: {' '.join(args)}")
''')

md("""
## 3. Testes
Conferem os ids das janelas oficiais (29571 / 6204 / 14785, aula 2, seção 9), que o rótulo não entra nas características e o formato da submissão.
""")
code(r'''rodar("-m", "pytest", "-q", "tests/", "-p", "no:cacheprovider")''')

md("""
## 4. O pipeline inteiro, num comando
```
ROCKET_SAIDA=resultados_reproducao python pipeline.py --config config/rocket.yaml --etapa tudo
```
Etapas: dados → validação (bloco A) → walk-forward (blocos A e B, 5 sementes) → diagnóstico das características suspeitas → variante sem nível do óleo → limiar e desempate → congelamento → avaliação nos testes (com conferência dos hashes) → generalização e explicabilidade.
""")
code(r'''rodar("-W", "ignore", "pipeline.py", "--config", "config/rocket.yaml", "--etapa", "tudo",
      ambiente={"ROCKET_SAIDA": "resultados_reproducao"})''')

md("""
## 5. A reprodução bate com a execução oficial? Dois níveis
- **Nível 1, modelos equivalentes (é o que define a reprodução):** mesmo vencedor; limiares iguais; scores iguais janela a janela (diferença ≤ 1e-9) nas submissões e com os dois modelos pontuando as mesmas janelas; métricas iguais.
- **Nível 2, arquivo byte a byte:** o sha256 dos modelos. Ele só se repete **na mesma máquina**: em outra CPU, a ordem das somas em ponto flutuante muda os últimos bits da média e do desvio guardados no modelo. O arquivo muda, os scores não (`resultados/reprodutibilidade/INVESTIGACAO_HASH.md`).
""")
code(r'''
rodar("-W", "ignore", "pipeline.py", "--etapa", "comparar_reproducao", ambiente={"ROCKET_SAIDA": "resultados_reproducao"})
import pandas as pd
from IPython.display import Image, Markdown, display
pd.set_option("display.width", 200); pd.set_option("display.max_colwidth", 70)
comp = json.loads((RAIZ / "resultados_reproducao/comparacao_com_oficial.json").read_text(encoding="utf-8"))
display(Markdown(f"**Nível 1, modelos equivalentes: {comp['modelos_equivalentes']}** "
                 f"(maior diferença de score: {comp['maior_diferenca_de_score']:.2e}; tolerância {comp['tolerancia']:g})  \n"
                 f"**Nível 2, arquivo byte a byte: {comp['arquivos_byte_a_byte']}** — {comp['explicacao_byte_a_byte']}"))
display(pd.DataFrame(comp["nivel_1_modelos_equivalentes"]))
display(pd.DataFrame(comp["nivel_2_arquivo_byte_a_byte"]))
''')

md("""
---
# Os resultados oficiais, etapa por etapa
Daqui em diante, as tabelas e figuras vêm de `resultados/` (a execução oficial registrada no git).

## Etapa 1 — Problema e dados
O MetroPT-3 não tem rótulo: ele é construído com os 4 intervalos de vazamento de ar documentados (F1 e F2 no treino, F3 no teste público, F4 no privado). Cada janela tem 60 leituras (~10 min), passo 30, e é "falha" se tocar qualquer leitura de falha. **O número que decidiu o cenário:** 371 janelas de falha em 29571 (1,25%), mas vindas de **só 2 eventos**. Por isso, detecção de anomalias.
""")
code(r'''
r1 = json.loads((RAIZ / "resultados/etapa1_dados/resumo_dados.json").read_text(encoding="utf-8"))
print("Leituras:", r1["leituras_total"], "| período:", r1["periodo"], "| fração em falha:", r1["fracao_leituras_falha"])
display(pd.DataFrame(r1["conjuntos"]).T)
''')

md("""
## Etapa 2 — Conferência com a aula 4, seção 7
Ajuste até 30/04, validação de 01/05 a 04/06, com folga de 1 janela entre os dois (as janelas se sobrepõem pela metade).
""")
code(r'''display(Markdown((RAIZ / "resultados/etapa2_validacao/conferencia_aula4.md").read_text(encoding="utf-8")))''')

md("""
## Etapa 3 — Walk-forward e critério (pior bloco, reponderado para 1%)
Bloco A: ajuste fev–abr, validação maio (F2). Bloco B: ajuste fev–mar, validação abril (F1). Média de 5 sementes. Antes da primeira falha não existe classificador: no bloco B, o Random Forest vale o score constante.
""")
code(r'''
wf = json.loads((RAIZ / "resultados/etapa3_walkforward/walkforward.json").read_text(encoding="utf-8"))["resultados"]
linhas = []
for alg, v in wf.items():
    for b in ("A", "B"):
        x = v[b]
        linhas.append({"candidato": alg, "bloco": b, "bruta": x["bruta"]["media"],
                       "reponderada 1% (média)": x["reponderada"]["media"],
                       "mín–máx": f'{x["reponderada"]["min"]}–{x["reponderada"]["max"]}', "observação": x["observacao"]})
    linhas.append({"candidato": alg, "bloco": "NOTA (pior)", "reponderada 1% (média)": v["nota_pior_bloco"]["media"]})
display(pd.DataFrame(linhas).fillna(""))
display(Markdown((RAIZ / "resultados/etapa3_walkforward/ERRATA_combinado.md").read_text(encoding="utf-8")))
''')

md("""
## Etapa 4 — Explicação antes de congelar: características suspeitas
Regra registrada antes de rodar: suspeita = entre as 10 mais importantes (queda da PR-AUC ao embaralhar) **e** com PSI semanal acima do teto do próprio ajuste. Resultado: tirá-las **piorou** o modelo — eram sinal do vazamento, não atalho.
""")
code(r'''
import glob
t = pd.concat(pd.read_csv(f) for f in sorted(glob.glob(str(RAIZ / "resultados/etapa4_diagnostico/importancia_psi_*.csv"))))
display(t[t.suspeita][["modelo", "bloco", "caracteristica", "posicao", "queda_media", "desvio",
                       "max_psi_validacao", "semana_max", "teto_psi_ajuste"]].round(3))
dg = json.loads((RAIZ / "resultados/etapa4_diagnostico/diagnostico.json").read_text(encoding="utf-8"))
ol = json.loads((RAIZ / "resultados/etapa4_diagnostico/variante_sem_nivel_oleo.json").read_text(encoding="utf-8"))
var = {"Isolation Forest (84)": wf["isolation_forest"], "sem suspeitas": dg["variantes"]["isolation_forest_sem_suspeitas"],
       "sem nível do óleo": ol["isolation_forest_sem_nivel_oleo"]}
display(pd.DataFrame({k: {"bloco A": v["A"]["reponderada"]["media"], "bloco B": v["B"]["reponderada"]["media"],
                          "nota": v["nota_pior_bloco"]["media"]} for k, v in var.items()}).T)
''')

md("""
## Etapa 5 — Limiar, desempate e congelamento
Limiar = quantil 99,9% dos scores normais do treino, com persistência de 3 das últimas 4 janelas. Isolation Forest e combinado empataram na nota; pela regra, vence quem dá menos alarmes falsos por dia.
""")
code(r'''
cg = json.loads((RAIZ / "CONGELADO.json").read_text(encoding="utf-8"))
print("Vencedor:", cg["vencedor"], "| empatados:", cg["empatados"], "| desempate (alarmes falsos/dia):", cg["desempate_alarmes_falsos_por_dia"])
display(pd.DataFrame(cg["modelos"]).T[["limiar", "n_caracteristicas_if", "sha256"]])
print("Congelado no commit", cg["congelado_em"]["commit"][:7])
''')

md("""
## Etapa 6 — Avaliação única nos testes (oficial)
Executada uma vez, depois de conferir os hashes. **Todo número do teste vale para 1 evento** (F3 no público, F4 no privado).
""")
code(r'''
print((RAIZ / "resultados/etapa6_teste/log_execucao.txt").read_text(encoding="utf-8"))
mt = json.loads((RAIZ / "resultados/etapa6_teste/metricas_teste.json").read_text(encoding="utf-8"))["conjuntos"]
linhas = []
for cj, v in mt.items():
    for nome, x in v["modelos"].items():
        linhas.append({"teste (1 evento)": cj, "modelo": nome, "PR-AUC": x["pr_auc"], "reponderada 1%": x["pr_auc_reponderada_1pct"],
                       "ROC-AUC": x["roc_auc"], "evento detectado": x["eventos"][0]["detectado"],
                       "alarmes falsos/dia": x["alarmes_falsos_por_dia"], "matriz (VN, FP, FN, VP)": tuple(x["matriz_confusao"].values()),
                       "acurácia × sempre normal": f'{x["acuracia_no_limiar"]} × {x["acuracia_sempre_normal"]}'})
display(pd.DataFrame(linhas))
print("Linhas de base (main.pdf, tabela C.4):", {cj: v["linhas_de_base_main_pdf_C4"] for cj, v in mt.items()})
for f in ("curva_pr_publico.png", "curva_pr_privado.png", "matriz_confusao_publico.png", "matriz_confusao_privado.png",
          "evento_0605_publico.png", "evento_0715_privado.png"):
    display(Image(filename=str(RAIZ / "resultados/etapa6_teste" / f), width=760))
''')

md("""
**Leitura:** a ordenação se manteve no evento de julho (em 1 evento, 56 janelas): PR-AUC 0,285 contra 0,004 do score constante e 0,062 do Random Forest de referência. A **decisão** falhou: o limiar congelado não disparou em nenhum dos dois eventos. O score sobe exatamente no início documentado, mas fica logo abaixo do limiar.

## Diagnóstico do limiar — posterior ao teste, não usado para escolher nada
""")
code(r'''
dl = json.loads((RAIZ / "resultados/diagnostico_limiar_posterior/diagnostico_limiar.json").read_text(encoding="utf-8"))
print(dl["aviso"]); print("Dias atípicos (só treino):", dl["dias_atipicos"]); print("Limiares:", dl["limiares"])
display(pd.DataFrame({(cj, k): {c: x[c] for c in ("evento_detectado", "janelas_de_falha_detectadas", "antecedencia_min",
                                                  "alarmes_falsos_por_dia", "episodios_falsos_por_dia")}
                      for cj, v in dl["conjuntos"].items() for k, x in v.items()}).T)
''')

md("""
## Etapa 8 — Generalização e explicabilidade (análise das execuções congeladas)
**Uma só história:** a explicação apontou características suspeitas de atalho sazonal → removemos e medimos no teste novo → as variantes **desceram** (aula 5, seção 15: "se no teste novo sobe, era atalho") → os z-scores das janelas de maior score mostram o porquê: compressor em carga contínua, sem o ciclo liga-desliga. **Faz sentido físico.** O teste de sanidade da aula 5, seção 14, passa no Random Forest; no Isolation Forest, um detector "lixo" (colunas embaralhadas) quase empata, e isso é relatado.
""")
code(r'''
e8 = RAIZ / "resultados/etapa8_generalizacao_explicacao"
ex = json.loads((e8 / "explicacao.json").read_text(encoding="utf-8"))
a = ex["auditoria"]
print(f"Contaminação do sorteio: {a['contaminacao_media']:.1%} das janelas de validação têm vizinha no ajuste")
display(pd.DataFrame({k: {"sorteio (vazado)": a["sorteio_reponderada"][k]["media"],
                          "walk-forward bloco A": a["walkforward_bloco_A_reponderada"][k]["media"],
                          "walk-forward pior bloco": a["walkforward_nota_pior_bloco"][k]["media"]}
                      for k in ("random_forest", "isolation_forest")}).T)
display(pd.DataFrame(ex["variantes"]).T)
linhas = []
for k, v in ex["janelas"].items():
    f = v["fisica"]
    linhas.append({"janela": k, "início": v["inicio"], "score": v["score"], "em carga na janela": f["janela"]["ciclo_de_trabalho"],
                   "em carga 2 h antes": f["2h_antes"]["ciclo_de_trabalho"], "partidas 2 h antes": f["2h_antes"]["partidas"],
                   "3 maiores z": ", ".join(f"{c} ({z})" for c, z in list(v.get("zscores_top10", {}).items())[:3])})
display(pd.DataFrame(linhas))
print("Os z-scores das janelas não usam rótulos: as explicações locais se sustentam pelo teste físico (carga e partidas).")
sm = json.loads((e8 / "sanidade_modelo.json").read_text(encoding="utf-8"))
rf_s, if_s = sm["random_forest_bloco_A"], sm["isolation_forest_privado"]
print(f"Teste de sanidade (aula 5, seção 14) — Random Forest: PR-AUC real {rf_s['pr_auc_validacao']['real']} x lixo "
      f"{rf_s['pr_auc_validacao']['lixo']}; MDI Spearman {rf_s['mdi']['spearman']} (passa). Isolation Forest: real "
      f"{if_s['pr_auc_privado']['real_congelado']} x lixo {if_s['pr_auc_privado']['lixo']}; Spearman {if_s['spearman']} "
      f"(o detector lixo quase empata: relatado)")
for f in ("auditoria_sorteio_x_walkforward.png", "local_x_honesto.png", "zscores_janelas.png",
          "fisica_corrente_motor.png", "sanidade_modelo_real_x_lixo.png", "sanidade_importancia.png"):
    display(Image(filename=str(e8 / f), width=900))
''')

md("""
## Documentos
- `CRITERIO.md` — o critério de escolha, com o histórico das versões
- `RELATORIO_GENERALIZACAO.md` — auditoria, número local × número honesto, hipóteses e o que tentar
- `APROVACOES.md` — a revisão e a aprovação de cada etapa
- `README.md` — como rodar e o uso de IA
""")

nb = {"cells": celulas, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}, "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 5}
for i, c in enumerate(nb["cells"]):
    c["id"] = f"c{i:02d}"
json.dump(nb, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok", len(celulas), "células")

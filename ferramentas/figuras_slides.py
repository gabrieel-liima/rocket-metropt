"""Figuras dos slides, no tamanho exato dos quadros do template, a partir dos resultados gravados.

Não recalcula nenhum modelo: lê metricas_teste.json, explicacao.json e as leituras brutas.
Uso:  python ferramentas/figuras_slides.py
"""
import json
import os
import sys
from pathlib import Path

os.environ["MPLBACKEND"] = "Agg"
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import pipeline as pl  # noqa: E402

AZUL, LARANJA, AQUA, CINZA, CRITICO, TINTA = "#2a78d6", "#eb6834", "#1baf7a", "#898781", "#d03b3b", "#1f2a33"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False,
                     "font.size": 11, "axes.titlesize": 11.5, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "text.color": TINTA, "axes.labelcolor": TINTA})
SAIDA = RAIZ / "resultados" / "slides"
SAIDA.mkdir(parents=True, exist_ok=True)
mt = json.loads((RAIZ / "resultados/etapa6_teste/metricas_teste.json").read_text(encoding="utf-8"))["conjuntos"]
ex = json.loads((RAIZ / "resultados/etapa8_generalizacao_explicacao/explicacao.json").read_text(encoding="utf-8"))
cong = json.loads((RAIZ / "CONGELADO.json").read_text(encoding="utf-8"))

# slide 6: matrizes de confusão no limiar congelado (6,35 x 4,2 pol.)
fig, axs = plt.subplots(1, 2, figsize=(6.35, 4.2))
for ax, cj, nome in ((axs[0], "publico", "Teste público (F3)"), (axs[1], "privado", "Teste privado (F4)")):
    m = mt[cj]["modelos"]["principal"]["matriz_confusao"]
    mat = np.array([[m["VN"], m["FP"]], [m["FN"], m["VP"]]])
    cores = np.array([["#e6eef9", "#fbe3da"], ["#fbe3da", "#e6eef9"]])
    for (i, j), v in np.ndenumerate(mat):
        ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor=cores[i, j], edgecolor="white", lw=3))
        ax.text(j, i - 0.12, [["VN", "FP"], ["FN", "VP"]][i][j], ha="center", va="center", fontsize=10, color=CINZA)
        ax.text(j, i + 0.14, f"{v:,}".replace(",", "."), ha="center", va="center", fontsize=17, fontweight="bold",
                color=CRITICO if (i, j) == (1, 1) else TINTA)
    ax.set_xlim(-0.5, 1.5); ax.set_ylim(1.5, -0.5)
    ax.set_xticks([0, 1], ["normal", "alarme"]); ax.set_yticks([0, 1], ["normal", "falha"])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(f"{nome}\n1 evento · {mt[cj]['janelas_falha']} janelas de falha", fontsize=10)
    ax.set_xlabel("previsto", fontsize=10)
axs[0].set_ylabel("real", fontsize=10)
lim_txt = f"{cong['modelos']['principal']['limiar']:.3f}".replace(".", ",")
acc_txt = f"{mt['privado']['modelos']['principal']['acuracia_no_limiar']:.4f}".replace(".", ",")
fig.text(0.02, 0.03, f"Limiar congelado {lim_txt} + 3 de 4 janelas: nenhum alarme nos eventos.\n"
         f"Acurácia no privado = a de \"sempre normal\" ({acc_txt}).", fontsize=9, color=TINTA)
fig.subplots_adjust(left=0.13, right=0.98, top=0.84, bottom=0.2, wspace=0.35)
fig.savefig(SAIDA / "slide6_matrizes_confusao.png", dpi=220); plt.close(fig)

# slide 7: local x honesto (6,65 x 2,5 pol.)
lh = ex["local_x_honesto"]
nomes = ["validação\nabril (F1)", "validação\nmaio (F2)", "teste público\njunho (F3)", "teste privado\njulho (F4)"]
vals = [lh["validacao_bloco_B"]["pr_auc_reponderada"], lh["validacao_bloco_A"]["pr_auc_reponderada"],
        lh["teste_publico"]["pr_auc_reponderada"], lh["teste_privado"]["pr_auc_reponderada"]]
det = [f"alarme: {lh['validacao_bloco_B']['evento_detectado_sementes']}/5", f"alarme: {lh['validacao_bloco_A']['evento_detectado_sementes']}/5",
       "alarme: não", "alarme: não"]
fig, ax = plt.subplots(figsize=(6.65, 2.5))
ax.bar(range(4), vals, 0.55, color=[AZUL, AZUL, LARANJA, LARANJA])
for i, v in enumerate(vals):
    ax.text(i, v + 0.03, f"{v:.2f}".replace(".", ","), ha="center", fontsize=11, fontweight="bold")
    ax.text(i + 0.33, 0.04, det[i], ha="left", va="bottom", fontsize=9, rotation=90,
            color=CRITICO if "não" in det[i] else TINTA)
ax.set_xticks(range(4), nomes, fontsize=9.5)
ax.set_ylim(0, 0.9); ax.set_yticks([0, 0.4, 0.8], ["0", "0,4", "0,8"])
ax.set_ylabel("PR-AUC\n(reponderada 1%)", fontsize=9.5)
ax.set_title("Ordenação se manteve; decisão no limiar congelado falhou", fontsize=11)
ax.tick_params(axis="x", length=0)
fig.subplots_adjust(left=0.14, right=0.99, top=0.86, bottom=0.27)
fig.savefig(SAIDA / "slide7_local_x_honesto.png", dpi=220); plt.close(fig)

# slide 8: corrente do motor, normal típica x F4 (6,6 x 4,2 pol.)
d = pl._dados_rotulados(str(RAIZ / "config/rocket.yaml"))
js = ex["janelas"]
fig, axs = plt.subplots(2, 1, figsize=(6.6, 4.2), sharey=True)
for ax, chave, tit in ((axs[0], "normal_tipica", "Normal (16/03)"), (axs[1], "F4_privado", "F4, a janela explicada (15/07)")):
    fim, ini = pd.Timestamp(js[chave]["fim"]), pd.Timestamp(js[chave]["inicio"])
    t = d[(d["timestamp"] >= fim - pd.Timedelta("3h")) & (d["timestamp"] <= fim)]
    ax.plot(t["timestamp"], t["Motor_current"], color=AZUL, lw=1)
    ax.axvspan(ini, fim, color=AQUA, alpha=0.25, lw=0)
    ax.axhline(5, color=CINZA, ls="--", lw=0.9)
    f = js[chave]["fisica"]["2h_antes"]
    ax.set_title(f"{tit}: em carga {f['ciclo_de_trabalho']:.0%} das 2 h, {f['partidas']} partidas", fontsize=10.5)
    ax.set_ylabel("corrente (A)", fontsize=9.5)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.tick_params(labelsize=9)
axs[1].text(0.01, 0.3, "faixa verde = a janela · tracejado = 5 A (em carga)", transform=axs[1].transAxes, ha="left",
            fontsize=8.5, color=CINZA)
fig.tight_layout(h_pad=0.8)
fig.savefig(SAIDA / "slide8_corrente_motor.png", dpi=220); plt.close(fig)
print("ok", sorted(p.name for p in SAIDA.glob("*.png")))

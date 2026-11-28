"""Pipeline da Equipe Rocket: diagnóstico de falhas no MetroPT-3, do CSV bruto ao score, num comando.

Uso:
    python pipeline.py --config config/rocket.yaml --etapa dados

Etapa 1 (esta versão): download, rótulo, divisão oficial, janelas oficiais e as 84 características
do curso (7 sensores x 12 características, aula 3 / aula 5 seção 12).
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
import warnings
import zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yaml
from numpy.lib.stride_tricks import sliding_window_view
from scipy.stats import kurtosis, skew

RAIZ = Path(__file__).resolve().parent


# ------------------------------------------------------------------ configuração
def carregar_config(caminho: str | Path) -> dict:
    caminho = Path(caminho)
    if not caminho.exists():
        raise SystemExit(f"Arquivo de configuração não encontrado: {caminho}")
    with open(caminho, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    for chave in ("dados", "falhas", "divisao", "janelas", "semente", "saida"):
        if chave not in cfg:
            raise SystemExit(f"Configuração incompleta: falta a chave '{chave}' em {caminho}")
    return cfg


def pasta_dados(cfg: dict) -> Path:
    pasta = Path(os.environ.get("DADOS_ROCKET", cfg["dados"]["pasta"]))
    if not pasta.is_absolute():
        pasta = RAIZ / pasta
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


# ------------------------------------------------------------------ dados
def baixar(cfg: dict) -> Path:
    """Baixa o zip da UCI uma única vez; só vira o arquivo final se o download terminar."""
    destino = pasta_dados(cfg) / cfg["dados"]["arquivo_zip"]
    if destino.exists() and destino.stat().st_size > 0:
        return destino
    url = cfg["dados"]["url"]
    print(f"Baixando {url} ...", flush=True)
    parcial = destino.with_name(destino.name + ".parcial")
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(parcial, "wb") as f:
            for bloco in r.iter_content(1 << 20):
                f.write(bloco)
    parcial.replace(destino)
    return destino


def carregar_bruto(cfg: dict) -> pd.DataFrame:
    with zipfile.ZipFile(baixar(cfg)) as z:
        df = pd.read_csv(z.open(cfg["dados"]["membro_csv"]), index_col=0, parse_dates=["timestamp"])
    faltando = [s for s in cfg["janelas"]["sensores"] + ["timestamp"] if s not in df.columns]
    if faltando:
        raise SystemExit(f"Colunas ausentes no CSV: {faltando}")
    if not df["timestamp"].is_monotonic_increasing:
        raise SystemExit("O CSV não está em ordem de tempo; o janelamento oficial supõe a ordem das linhas.")
    return df.reset_index(drop=True)


def rotular(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """falha = 1 para leituras dentro de algum dos intervalos documentados (bordas incluídas)."""
    falha = np.zeros(len(df), dtype="int8")
    t = df["timestamp"]
    for inicio, fim in cfg["falhas"]:
        falha[((t >= inicio) & (t <= fim)).to_numpy()] = 1
    return df.assign(falha=falha)


def dividir(df: pd.DataFrame, cfg: dict):
    """Divisão oficial do curso: (treino, teste público, teste privado), consecutivos no tempo."""
    t = df["timestamp"]
    c1, c2 = pd.Timestamp(cfg["divisao"]["corte_publico"]), pd.Timestamp(cfg["divisao"]["corte_privado"])
    return df[t < c1], df[(t >= c1) & (t < c2)], df[t >= c2]


@lru_cache(maxsize=1)
def _dados_rotulados(caminho_cfg: str):
    cfg = carregar_config(caminho_cfg)
    return rotular(carregar_bruto(cfg), cfg)


# ------------------------------------------------------------------ janelas e características
def janelar(valores, tamanho: int, passo: int) -> np.ndarray:
    """(N,) -> (J, L) ou (N, p) -> (J, L, p). Descarta a sobra do final (como no curso)."""
    v = np.asarray(valores)
    if len(v) < tamanho:
        return np.empty((0, tamanho) + v.shape[1:], dtype=v.dtype)
    j = sliding_window_view(v, tamanho, axis=0)[::passo]
    return np.moveaxis(j, -1, 1) if v.ndim == 2 else j


def _caracteristicas(J: np.ndarray, fs: float) -> dict:
    """As 12 características por sensor do curso (tempo + frequência), idênticas à aula 5 seção 12."""
    J = np.asarray(J, dtype=float)
    media, desvio = J.mean(1), J.std(1)
    rms = np.sqrt((J ** 2).mean(1))
    c = (J - media[:, None]) * np.hanning(J.shape[1])
    P = np.abs(np.fft.rfft(c, axis=1)) ** 2
    f = np.fft.rfftfreq(J.shape[1], 1 / fs)
    tot = P.sum(1)
    p = np.divide(P, tot[:, None], out=np.zeros_like(P), where=tot[:, None] > 0)
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        curt = np.where(desvio == 0, 0.0, kurtosis(J, axis=1))
        assim = np.where(desvio == 0, 0.0, skew(J, axis=1))
        crista = np.where(rms > 0, np.abs(J).max(1) / rms, 0.0)
        ent = -(p * np.log2(p, out=np.zeros_like(p), where=p > 0)).sum(1) / np.log2(P.shape[1])
    return {"media": media, "desvio": desvio, "rms": rms, "pico_a_pico": J.max(1) - J.min(1),
            "fator_crista": crista, "assimetria": assim, "curtose": curt,
            "cruzamentos": (np.diff(np.sign(J - media[:, None]), axis=1) != 0).mean(1),
            "freq_dominante": np.where(tot > 0, f[P.argmax(1)], 0.0), "centroide": (p * f).sum(1),
            "entropia": np.where(tot > 0, ent, 0.0), "energia": tot / J.shape[1]}


@dataclass
class Conjunto:
    """Um conjunto janelado: características X, rótulo y, id e metadados de cada janela."""
    nome: str
    X: pd.DataFrame
    y: np.ndarray
    janela_id: np.ndarray
    inicio: pd.DatetimeIndex
    fim: pd.DatetimeIndex

    @property
    def duracao_min(self) -> np.ndarray:
        return np.asarray((self.fim - self.inicio).total_seconds() / 60)


def preparar(parte: pd.DataFrame, cfg: dict, nome: str) -> Conjunto:
    """Janelas oficiais de um conjunto, formadas dentro dele, na ordem das linhas.

    O rótulo é calculado à parte e nunca entra nas características.
    """
    jcfg = cfg["janelas"]
    L, S, fs = jcfg["tamanho"], jcfg["passo"], jcfg["fs_hz"]
    sensores = jcfg["sensores"]
    J = janelar(parte[sensores].to_numpy(dtype="float32"), L, S)
    X = pd.DataFrame({f"{s}_{k}": v for i, s in enumerate(sensores)
                      for k, v in _caracteristicas(J[:, :, i], fs).items()})
    y = (janelar(parte["falha"].to_numpy(), L, S).max(1) > 0).astype(int)   # rótulo "qualquer"
    ts = janelar(parte["timestamp"].to_numpy(), L, S)
    return Conjunto(nome, X, y, np.arange(len(X)), pd.DatetimeIndex(ts[:, 0]), pd.DatetimeIndex(ts[:, -1]))


def conjuntos(caminho_cfg: str | Path) -> dict[str, Conjunto]:
    cfg = carregar_config(caminho_cfg)
    treino, publico, privado = dividir(_dados_rotulados(str(caminho_cfg)), cfg)
    return {n: preparar(p, cfg, n) for n, p in (("treino", treino), ("publico", publico), ("privado", privado))}


# ------------------------------------------------------------------ validação temporal com folga
def separar_ajuste_validacao(c: Conjunto, inicio_val: str, fim_val: str, folga: int):
    """Divide as janelas do TREINO oficial em ajuste (passado) e validação (futuro), sem sorteio.

    Devolve duas máscaras booleanas sobre as janelas de `c`.
    """
    inicio_val, fim_val = pd.Timestamp(inicio_val), pd.Timestamp(fim_val)
    # 1) Validação: as janelas que COMEÇAM dentro do período de validação.
    validacao = np.asarray((c.inicio >= inicio_val) & (c.inicio < fim_val))
    if not validacao.any():
        raise SystemExit(f"Nenhuma janela de validação entre {inicio_val} e {fim_val}")
    primeira_val = int(np.argmax(validacao))          # índice da primeira janela de validação
    # 2) Ajuste: só as janelas ANTES da validação, descontada a folga.
    #    Com 60 leituras e passo 30, a janela imediatamente anterior à primeira de validação
    #    compartilha 30 leituras com ela. A folga de g = 1 janela a descarta.
    ajuste = np.arange(len(c.y)) < primeira_val - folga
    # 3) Conferência: quantas janelas de ajuste terminam depois do início da primeira de validação
    #    (ou seja, compartilham leituras com ela). Com a folga certa, tem de ser zero.
    sobrepostas = int((c.fim[ajuste] >= c.inicio[primeira_val]).sum())
    if folga >= 1:
        assert sobrepostas == 0, "ajuste e validação compartilham leituras"
    return ajuste, validacao, sobrepostas


# ------------------------------------------------------------------ modelos
def treinar(algoritmo: str, X: pd.DataFrame, y: np.ndarray, cfg: dict):
    from sklearn.ensemble import IsolationForest, RandomForestClassifier
    semente = cfg["semente"]
    if algoritmo == "constante":
        return {"tipo": "constante"}
    if algoritmo == "isolation_forest":
        normal = X[y == 0]                                  # só janelas NORMAIS do ajuste
        media, desvio = normal.mean(), normal.std().replace(0, 1)
        m = IsolationForest(random_state=semente, n_jobs=-1, **cfg["modelos"]["isolation_forest"])
        m.fit((normal - media) / desvio)
        m.media_, m.desvio_ = media, desvio                 # padronização aprendida só no ajuste
        return m
    if algoritmo == "random_forest":
        return RandomForestClassifier(random_state=semente, n_jobs=-1, **cfg["modelos"]["random_forest"]).fit(X, y)
    raise SystemExit(f"algoritmo desconhecido: {algoritmo}")


def pontuar(modelo, X: pd.DataFrame) -> np.ndarray:
    """Score maior = mais suspeito de falha."""
    if isinstance(modelo, dict) and modelo.get("tipo") == "constante":
        return np.zeros(len(X))
    if hasattr(modelo, "media_"):
        return -modelo.score_samples((X - modelo.media_) / modelo.desvio_)
    return modelo.predict_proba(X)[:, 1]


def metricas(y, s, precisao_alvo: float = 0.8) -> dict:
    """As métricas do placar: PR-AUC, F1 no melhor limiar, revocação com precisão >= 80%."""
    from sklearn.metrics import average_precision_score, precision_recall_curve
    pr_auc = float(average_precision_score(y, s))
    p, r, _ = precision_recall_curve(y, s)
    p, r = p[:-1], r[:-1]
    f1 = np.where(p + r > 0, 2 * p * r / (p + r + 1e-12), 0.0)
    cand = r[p >= precisao_alvo]
    return {"pr_auc": round(pr_auc, 4), "f1_melhor_limiar": round(float(f1.max()), 4),
            "recall_em_precisao_80": round(float(cand.max()) if len(cand) else 0.0, 4),
            "prevalencia": round(float(np.mean(y)), 4)}


# ------------------------------------------------------------------ submissão
def validar_submissao(sub: pd.DataFrame, ids_esperados) -> None:
    """Regras de formato do placar do curso (aula 3 seção 9 / aula 5)."""
    if list(sub.columns) != ["janela_id", "score"]:
        raise ValueError("colunas devem ser exatamente janela_id,score")
    if sub["janela_id"].duplicated().any():
        raise ValueError("janela_id duplicado")
    if not (sub["score"].notna().all() and sub["score"].between(0, 1).all()):
        raise ValueError("score faltando ou fora de [0, 1]")
    if set(sub["janela_id"]) != set(ids_esperados):
        raise ValueError("os ids não batem com o teste")


# ------------------------------------------------------------------ etapas
def etapa_dados(caminho_cfg: str) -> dict:
    cfg = carregar_config(caminho_cfg)
    inicio = time.time()
    df = _dados_rotulados(str(caminho_cfg))
    partes = dict(zip(("treino", "publico", "privado"), dividir(df, cfg)))
    cj = conjuntos(caminho_cfg)
    resumo = {
        "leituras_total": int(len(df)),
        "periodo": [str(df["timestamp"].min()), str(df["timestamp"].max())],
        "fracao_leituras_falha": round(float(df["falha"].mean()), 4),
        "conjuntos": {},
    }
    for n in ("treino", "publico", "privado"):
        c = cj[n]
        resumo["conjuntos"][n] = {
            "leituras": int(len(partes[n])),
            "fracao_leituras_falha": round(float(partes[n]["falha"].mean()), 4),
            "janelas": int(len(c.y)), "janelas_falha": int(c.y.sum()),
            "prevalencia_janelas": round(float(c.y.mean()), 4),
            "janelas_mais_de_15_min": int((c.duracao_min > 15).sum()),
            "duracao_mediana_min": round(float(np.median(c.duracao_min)), 1),
            "n_caracteristicas": int(c.X.shape[1]),
        }
    resumo["segundos"] = round(time.time() - inicio, 1)
    resumo["versoes"] = versoes()
    pasta = RAIZ / cfg["saida"] / "etapa1_dados"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "resumo_dados.json").write_text(json.dumps(resumo, indent=2, ensure_ascii=False), encoding="utf-8")
    return resumo


def etapa_validacao(caminho_cfg: str) -> dict:
    """Etapa 2: os três modelos no bloco A, com e sem folga (sem folga = exatamente a aula 4, seção 7)."""
    cfg = carregar_config(caminho_cfg)
    c = conjuntos(caminho_cfg)["treino"]
    bloco = cfg["validacao"]["blocos"]["A"]
    saida = {"bloco": "A", "versoes": versoes(), "resultados": {}}
    for rotulo, folga in (("sem_folga_como_aula4", 0), ("com_folga", cfg["validacao"]["folga_janelas"])):
        aj, va, sobrepostas = separar_ajuste_validacao(c, bloco["inicio_validacao"], bloco["fim_validacao"], folga)
        linha = {"janelas_ajuste": int(aj.sum()), "falhas_ajuste": int(c.y[aj].sum()),
                 "janelas_ajuste_que_compartilham_leituras_com_a_validacao": sobrepostas,
                 "janelas_validacao": int(va.sum()), "falhas_validacao": int(c.y[va].sum()), "modelos": {}}
        for alg in ("constante", "isolation_forest", "random_forest"):
            t0 = time.time()
            s = pontuar(treinar(alg, c.X[aj], c.y[aj], cfg), c.X[va])
            linha["modelos"][alg] = {**metricas(c.y[va], s), "segundos": round(time.time() - t0, 1)}
        saida["resultados"][rotulo] = linha
    pasta = RAIZ / cfg["saida"] / "etapa2_validacao"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "validacao_bloco_A.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    return saida


def pr_auc_reponderada(y, s, prevalencia_alvo: float) -> float:
    """PR-AUC com os normais repesados para a prevalência efetiva virar `prevalencia_alvo` (aula 5, seção 3)."""
    from sklearn.metrics import average_precision_score
    y = np.asarray(y)
    pos, neg = y.sum(), (1 - y).sum()
    peso = np.where(y == 1, 1.0, pos * (1 - prevalencia_alvo) / (prevalencia_alvo * neg))
    return float(average_precision_score(y, s, sample_weight=peso))


def ranks(s) -> np.ndarray:
    """VAZADO, DESCARTADO: o rank dentro do conjunto avaliado compara cada janela com janelas do futuro.
    Mantido só para reproduzir os números descartados (resultados/*/ERRATA_combinado.md). Não use."""
    return pd.Series(s).rank(pct=True).to_numpy()


def etapa_walkforward(caminho_cfg: str) -> dict:
    """Etapa 3 (critério v2): blocos A e B, 5 sementes, PR-AUC bruta, reponderada e lift; nota pelo pior bloco."""
    cfg = carregar_config(caminho_cfg)
    c = conjuntos(caminho_cfg)["treino"]
    saida = walkforward(c, cfg)
    pasta = RAIZ / cfg["saida"] / "etapa3_walkforward"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "walkforward.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    return saida


def walkforward(c: Conjunto, cfg: dict, colunas_if=None, colunas_rf=None, algoritmos=None) -> dict:
    """Mede os candidatos nos blocos do walk-forward. `colunas_*` restringem as características (variantes)."""
    import copy
    colunas_if = list(c.X.columns) if colunas_if is None else list(colunas_if)
    colunas_rf = list(c.X.columns) if colunas_rf is None else list(colunas_rf)
    folga, sementes = cfg["validacao"]["folga_janelas"], cfg["validacao"]["sementes"]
    alvo = cfg["validacao"]["prevalencia_comum"]
    algoritmos = algoritmos or ("constante", "isolation_forest", "random_forest", "combinado")
    blocos, tabela = {}, {}
    for nome_bloco, b in cfg["validacao"]["blocos"].items():
        aj, va, sobrepostas = separar_ajuste_validacao(c, b["inicio_validacao"], b["fim_validacao"], folga)
        yv, prev = c.y[va], float(c.y[va].mean())
        rf_treinavel = c.y[aj].sum() > 0               # antes da primeira falha não existe classificador
        blocos[nome_bloco] = {"ajuste_ate": str(c.fim[aj].max()), "validacao": [str(c.inicio[va].min()), str(c.fim[va].max())],
                              "janelas_ajuste": int(aj.sum()), "falhas_ajuste": int(c.y[aj].sum()),
                              "janelas_validacao": int(va.sum()), "falhas_validacao": int(yv.sum()),
                              "prevalencia_validacao": round(prev, 4), "janelas_sobrepostas": sobrepostas,
                              "random_forest_treinavel": bool(rf_treinavel)}
        scores = {a: [] for a in ("constante", "isolation_forest", "random_forest", "combinado")}
        for s in sementes:
            k = copy.deepcopy(cfg); k["semente"] = s
            s_if = pontuar(treinar("isolation_forest", c.X.loc[aj, colunas_if], c.y[aj], k), c.X.loc[va, colunas_if])
            scores["constante"].append(np.zeros(len(yv)))
            scores["isolation_forest"].append(s_if)
            if rf_treinavel:
                s_rf = pontuar(treinar("random_forest", c.X.loc[aj, colunas_rf], c.y[aj], k), c.X.loc[va, colunas_rf])
                scores["random_forest"].append(s_rf)
                # combinado CAUSAL: percentil de cada score em relação às janelas normais do ajuste
                # (Isolation Forest: no ajuste; Random Forest: out-of-bag), como em modelo_operacional
                mo = modelo_operacional("combinado", c.X[aj], c.y[aj], k, colunas_if, colunas_rf)
                scores["combinado"].append(pontuar_operacional(mo, c.X[va]))
            else:
                scores["random_forest"].append(np.zeros(len(yv)))  # não existiria: score constante
                scores["combinado"].append(s_if)                  # na operação, só o Isolation Forest
        for alg in algoritmos:
            bruta = [round(metricas(yv, x)["pr_auc"], 4) for x in scores[alg]]
            rep = [round(pr_auc_reponderada(yv, x, alvo), 4) for x in scores[alg]]
            tabela.setdefault(alg, {})[nome_bloco] = {
                "treinavel": bool(rf_treinavel or alg in ("constante", "isolation_forest")),
                "observacao": "" if rf_treinavel or alg in ("constante", "isolation_forest") else
                ("vale o score constante" if alg == "random_forest" else "só o Isolation Forest"),
                "bruta": {"por_semente": bruta, "media": round(float(np.mean(bruta)), 4), "min": min(bruta), "max": max(bruta)},
                "reponderada": {"por_semente": rep, "media": round(float(np.mean(rep)), 4), "min": min(rep), "max": max(rep)},
                "lift": round(float(np.mean(bruta)) / prev, 1)}
    for alg, por_bloco in tabela.items():
        pior = min(por_bloco, key=lambda k: por_bloco[k]["reponderada"]["media"])
        por_bloco["nota_pior_bloco"] = {"bloco": pior, **por_bloco[pior]["reponderada"]}
    return {"criterio": "CRITERIO.md versão 2", "prevalencia_comum": alvo, "blocos": blocos, "sementes": sementes,
            "n_caracteristicas": {"isolation_forest": len(colunas_if), "random_forest": len(colunas_rf)},
            "resultados": tabela, "versoes": versoes()}


# ------------------------------------------------------------------ diagnóstico (etapa 4)
def importancia_permutacao(modelo, X: pd.DataFrame, y, n_rep: int, semente: int) -> pd.DataFrame:
    """Queda da PR-AUC ao embaralhar cada característica na validação (aula 5, seção 13.2)."""
    from sklearn.metrics import average_precision_score
    rng = np.random.default_rng(semente)
    base = average_precision_score(y, pontuar(modelo, X))
    linhas = []
    for col in X.columns:
        quedas = []
        for _ in range(n_rep):
            Xp = X.copy()
            Xp[col] = rng.permutation(Xp[col].to_numpy())
            quedas.append(base - average_precision_score(y, pontuar(modelo, Xp)))
        linhas.append({"caracteristica": col, "queda_media": float(np.mean(quedas)), "desvio": float(np.std(quedas))})
    tab = pd.DataFrame(linhas).sort_values("queda_media", ascending=False).reset_index(drop=True)
    tab["posicao"] = np.arange(1, len(tab) + 1)
    return tab.assign(pr_auc_base=base)


def psi(referencia, atual, n_bins: int = 10) -> float:
    """Population Stability Index (aula 5, seção 9.1)."""
    cortes = np.unique(np.quantile(referencia, np.linspace(0, 1, n_bins + 1)))
    if len(cortes) < 2:                                   # característica constante na referência
        cortes = np.array([cortes[0], cortes[0]])
    cortes[0], cortes[-1] = -np.inf, np.inf
    p = np.histogram(referencia, cortes)[0] / len(referencia) + 1e-6
    q = np.histogram(atual, cortes)[0] / len(atual) + 1e-6
    return float(np.sum((q - p) * np.log(q / p)))


def psi_semanal(c: Conjunto, ref: np.ndarray, aj: np.ndarray, va: np.ndarray, min_janelas: int) -> pd.DataFrame:
    """Para cada característica: teto = maior PSI semanal dentro do ajuste; máximo e semana do maior PSI na validação."""
    semana = np.asarray(c.inicio.to_period("W").start_time)
    linhas = []
    for col in c.X.columns:
        r = c.X.loc[ref, col].to_numpy()
        res = {}
        for nome, mascara in (("ajuste", aj), ("validacao", va)):
            serie = pd.Series(c.X.loc[mascara, col].to_numpy(), index=semana[mascara])
            cont = serie.groupby(level=0).size()
            cheias = cont.index[cont >= min_janelas]           # só semanas completas
            res[nome] = {w: psi(r, serie.loc[w].to_numpy()) for w in cheias}
        semana_max = max(res["validacao"], key=res["validacao"].get)
        linhas.append({"caracteristica": col, "teto_psi_ajuste": max(res["ajuste"].values()),
                       "max_psi_validacao": res["validacao"][semana_max], "semana_max": str(pd.Timestamp(semana_max).date())})
    tab = pd.DataFrame(linhas)
    return tab.assign(deriva=tab["max_psi_validacao"] > tab["teto_psi_ajuste"])


def etapa_diagnostico(caminho_cfg: str) -> dict:
    """Etapa 4: aplica a regra das características suspeitas (CRITERIO.md v3) e mede as variantes."""
    cfg = carregar_config(caminho_cfg)
    d = cfg["diagnostico"]
    c = conjuntos(caminho_cfg)["treino"]
    folga = cfg["validacao"]["folga_janelas"]
    pasta = RAIZ / cfg["saida"] / "etapa4_diagnostico"
    pasta.mkdir(parents=True, exist_ok=True)
    suspeitas = {"isolation_forest": set(), "random_forest": set()}
    detalhe = []
    masc = {}
    for nome_bloco, b in cfg["validacao"]["blocos"].items():
        aj, va, _ = separar_ajuste_validacao(c, b["inicio_validacao"], b["fim_validacao"], folga)
        masc[nome_bloco] = (aj, va)
        ref = aj & (c.y == 0)
        tab_psi = psi_semanal(c, ref, aj, va, d["min_janelas_semana"])
        modelos = ["isolation_forest"] + (["random_forest"] if c.y[aj].sum() > 0 else [])
        for alg in modelos:
            m = treinar(alg, c.X[aj], c.y[aj], cfg)                       # semente 42 da configuração
            imp = importancia_permutacao(m, c.X[va], c.y[va], d["repeticoes"], cfg["semente"])
            t = imp.merge(tab_psi, on="caracteristica")
            t["importante"] = (t["queda_media"] > 2 * t["desvio"]) & (t["posicao"] <= d["top_n"])
            t["suspeita"] = t["importante"] & t["deriva"]
            t.insert(0, "modelo", alg); t.insert(1, "bloco", nome_bloco)
            t.to_csv(pasta / f"importancia_psi_{alg}_bloco{nome_bloco}.csv", index=False)
            suspeitas[alg] |= set(t.loc[t["suspeita"], "caracteristica"])
            detalhe.append(t[t["posicao"] <= d["top_n"]])
    # expansão por correlação, nas janelas normais do ajuste do bloco A
    aj_a = masc["A"][0]
    corr = c.X[aj_a & (c.y == 0)].corr().abs()
    removidas = {}
    for alg, s in suspeitas.items():
        extra = {col for sus in s for col in corr.index[corr[sus] > d["correlacao_max"]]} - s
        removidas[alg] = {"suspeitas": sorted(s), "por_correlacao": sorted(extra), "todas": sorted(s | extra)}
    # variantes, medidas pelo mesmo walk-forward
    cols_if = [x for x in c.X.columns if x not in removidas["isolation_forest"]["todas"]]
    cols_rf = [x for x in c.X.columns if x not in removidas["random_forest"]["todas"]]
    variantes = {}
    if removidas["isolation_forest"]["todas"]:
        variantes["isolation_forest_sem_suspeitas"] = walkforward(c, cfg, colunas_if=cols_if)["resultados"]["isolation_forest"]
    if removidas["isolation_forest"]["todas"] or removidas["random_forest"]["todas"]:
        variantes["combinado_sem_suspeitas"] = walkforward(c, cfg, colunas_if=cols_if, colunas_rf=cols_rf)["resultados"]["combinado"]
    # evidência complementar: z-scores das 5 janelas normais de maior score do Isolation Forest no bloco A
    aj, va = masc["A"]
    m_if = treinar("isolation_forest", c.X[aj], c.y[aj], cfg)
    s = pontuar(m_if, c.X[va])
    normais_va = np.flatnonzero(va)[c.y[va] == 0]
    s_norm = s[c.y[va] == 0]
    top = normais_va[np.argsort(s_norm)[::-1][:5]]
    ref = c.X[aj & (c.y == 0)]
    mu, sd = ref.mean(), ref.std().replace(0, np.nan)
    alarmes_falsos = []
    for i in top:
        z = ((c.X.iloc[i] - mu) / sd).dropna()
        z = z.reindex(z.abs().sort_values(ascending=False).index)[:5]
        alarmes_falsos.append({"inicio": str(c.inicio[i]), "score": round(float(s[np.flatnonzero(va) == i][0]), 3),
                               "maiores_z": {k: round(float(v), 1) for k, v in z.items()}})
    pd.concat(detalhe).to_csv(pasta / "top10_por_modelo_e_bloco.csv", index=False)
    saida = {"regra": "CRITERIO.md versão 3", "parametros": d, "suspeitas_e_removidas": removidas,
             "n_caracteristicas_variante": {"isolation_forest": len(cols_if), "random_forest": len(cols_rf)},
             "variantes": variantes, "alarmes_falsos_bloco_A": alarmes_falsos, "versoes": versoes()}
    (pasta / "diagnostico.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    return saida


def colunas_sem(c: Conjunto, cfg: dict, alvo_col: str, limite: float) -> tuple[list, list]:
    """Remove `alvo_col` e as quase cópias (|corr| > limite) nas janelas normais do ajuste do bloco A."""
    b = cfg["validacao"]["blocos"]["A"]
    aj, _, _ = separar_ajuste_validacao(c, b["inicio_validacao"], b["fim_validacao"], cfg["validacao"]["folga_janelas"])
    corr = c.X[aj & (c.y == 0)].corr().abs()[alvo_col]
    fora = sorted(set(corr.index[corr > limite]) | {alvo_col})
    return [x for x in c.X.columns if x not in fora], fora


def etapa_variante_oleo(caminho_cfg: str) -> dict:
    """Variante 'sem nível do óleo' (adendo do CRITERIO.md após a etapa 4)."""
    cfg = carregar_config(caminho_cfg)
    c = conjuntos(caminho_cfg)["treino"]
    cols, fora = colunas_sem(c, cfg, "Oil_temperature_media", cfg["diagnostico"]["correlacao_max"])
    r = walkforward(c, cfg, colunas_if=cols, colunas_rf=cols)["resultados"]
    saida = {"removidas": fora, "n_caracteristicas": len(cols),
             "isolation_forest_sem_nivel_oleo": r["isolation_forest"], "combinado_sem_nivel_oleo": r["combinado"],
             "versoes": versoes()}
    pasta = RAIZ / cfg["saida"] / "etapa4_diagnostico"
    (pasta / "variante_sem_nivel_oleo.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    return saida


# ------------------------------------------------------------------ limiar (etapa 5)
def percentil_ref(referencia: np.ndarray, s: np.ndarray) -> np.ndarray:
    """Fração dos scores normais de referência <= s: um 'rank' causal, que não olha o futuro."""
    ref = np.sort(np.asarray(referencia)[~np.isnan(referencia)])
    return np.searchsorted(ref, s, side="right") / len(ref)


def com_persistencia(acima: np.ndarray, m: int, n: int) -> np.ndarray:
    """Alarme na janela t se pelo menos m das janelas t-n+1..t passaram do limiar (só o passado)."""
    return pd.Series(acima.astype(int)).rolling(n, min_periods=1).sum().to_numpy() >= m


def modelo_operacional(alg: str, X: pd.DataFrame, y: np.ndarray, cfg: dict, cols_if, cols_rf) -> dict:
    """Treina o candidato e guarda o que ele precisa para pontuar uma janela nova sem olhar o futuro."""
    from sklearn.ensemble import RandomForestClassifier
    m = {"algoritmo": alg, "cols_if": list(cols_if), "cols_rf": list(cols_rf)}
    normal = y == 0
    m_if = treinar("isolation_forest", X[cols_if], y, cfg)
    m["if"], m["ref_if"] = m_if, pontuar(m_if, X.loc[normal, cols_if])
    if alg == "combinado" and y.sum() > 0:
        rf = RandomForestClassifier(random_state=cfg["semente"], n_jobs=-1, oob_score=True,
                                    **cfg["modelos"]["random_forest"]).fit(X[cols_rf], y)
        m["rf"], m["ref_rf"] = rf, rf.oob_decision_function_[normal, 1]   # fora da amostra (aula 5, seção 17)
    m["ref"] = pontuar_operacional(m, X.loc[normal])
    q = cfg["limiar"]["quantil_normal"]
    m["limiar"] = float(np.quantile(m["ref"], q))
    return m


def pontuar_operacional(m: dict, X: pd.DataFrame) -> np.ndarray:
    s_if = pontuar(m["if"], X[m["cols_if"]])
    if m["algoritmo"] == "isolation_forest" or "rf" not in m:
        return s_if                     # combinado sem Random Forest = literalmente o Isolation Forest
    p = percentil_ref(m["ref_if"], s_if)
    if "rf" in m:
        p = (p + percentil_ref(m["ref_rf"], m["rf"].predict_proba(X[m["cols_rf"]])[:, 1])) / 2
    return p


def resumo_alarmes(alarme: np.ndarray, y: np.ndarray, inicio: pd.DatetimeIndex) -> dict:
    dias = (inicio.max() - inicio.min()).total_seconds() / 86400
    falso = alarme & (y == 0)
    episodios = int(((np.diff(np.r_[0, falso.astype(int)]) == 1)).sum())
    return {"dias": round(dias, 1), "janelas_em_alarme": int(alarme.sum()),
            "alarmes_falsos_por_dia": round(falso.sum() / dias, 2), "episodios_falsos_por_dia": round(episodios / dias, 2),
            "janelas_de_falha_detectadas": int((alarme & (y == 1)).sum()), "janelas_de_falha": int(y.sum()),
            "evento_detectado": bool((alarme & (y == 1)).any())}


def etapa_limiar(caminho_cfg: str) -> dict:
    """Etapa 5: limiar (quantil 99,9% dos normais + persistência) e desempate por alarmes falsos por dia."""
    import copy
    from sklearn.metrics import average_precision_score
    cfg = carregar_config(caminho_cfg)
    c = conjuntos(caminho_cfg)["treino"]
    lc = cfg["limiar"]
    todas = list(c.X.columns)
    saida = {"limiar": lc, "resultados": {}, "versoes": versoes()}
    for nome_bloco, b in cfg["validacao"]["blocos"].items():
        aj, va, _ = separar_ajuste_validacao(c, b["inicio_validacao"], b["fim_validacao"], cfg["validacao"]["folga_janelas"])
        for alg in ("isolation_forest", "combinado"):
            linhas = []
            for s in cfg["validacao"]["sementes"]:
                k = copy.deepcopy(cfg); k["semente"] = s
                m = modelo_operacional(alg, c.X[aj], c.y[aj], k, todas, todas)
                sc = pontuar_operacional(m, c.X[va])
                alarme = com_persistencia(sc >= m["limiar"], lc["persistencia_m"], lc["persistencia_n"])
                linhas.append({"semente": s, "limiar": round(m["limiar"], 4),
                               "pr_auc_reponderada_causal": round(pr_auc_reponderada(c.y[va], sc, cfg["validacao"]["prevalencia_comum"]), 4),
                               **resumo_alarmes(alarme, c.y[va], c.inicio[va])})
            t = pd.DataFrame(linhas)
            saida["resultados"].setdefault(alg, {})[nome_bloco] = {
                "por_semente": linhas,
                "media": {k2: round(float(t[k2].mean()), 3) for k2 in
                          ("alarmes_falsos_por_dia", "episodios_falsos_por_dia", "janelas_de_falha_detectadas",
                           "pr_auc_reponderada_causal")},
                "evento_detectado_em_quantas_sementes": int(t["evento_detectado"].sum())}
    for alg, r in saida["resultados"].items():
        r["desempate_alarmes_falsos_por_dia_media_blocos"] = round(
            float(np.mean([r[bl]["media"]["alarmes_falsos_por_dia"] for bl in ("A", "B")])), 3)
    pasta = RAIZ / cfg["saida"] / "etapa5_limiar"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "limiar_e_desempate.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    return saida


# ------------------------------------------------------------------ congelamento (etapa 5)
def sha256(caminho: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(caminho).read_bytes()).hexdigest()


def etapa_congelar(caminho_cfg: str) -> dict:
    """Aplica o critério aos resultados já gravados, treina o principal e as variantes com todo o treino
    oficial, e grava modelos, limiares e hashes em CONGELADO.json. Não lê nada dos testes."""
    import subprocess
    import joblib
    cfg = carregar_config(caminho_cfg)
    res = RAIZ / cfg["saida"]
    wf = json.loads((res / "etapa3_walkforward" / "walkforward.json").read_text(encoding="utf-8"))["resultados"]
    lim = json.loads((res / "etapa5_limiar" / "limiar_e_desempate.json").read_text(encoding="utf-8"))["resultados"]
    diag = json.loads((res / "etapa4_diagnostico" / "diagnostico.json").read_text(encoding="utf-8"))
    oleo = json.loads((res / "etapa4_diagnostico" / "variante_sem_nivel_oleo.json").read_text(encoding="utf-8"))

    # 1) critério: maior nota no pior bloco; empate = faixas sobrepostas; desempate = alarmes falsos por dia
    base = ("constante", "isolation_forest", "random_forest", "combinado")
    nota = {a: wf[a]["nota_pior_bloco"] for a in base}
    melhor = max(base, key=lambda a: nota[a]["media"])
    empatados = [a for a in base if nota[a]["max"] >= nota[melhor]["min"] and nota[melhor]["max"] >= nota[a]["min"]]
    vencedor = min(empatados, key=lambda a: lim[a]["desempate_alarmes_falsos_por_dia_media_blocos"]) \
        if len(empatados) > 1 else melhor
    if vencedor not in ("isolation_forest", "combinado"):
        raise SystemExit(f"vencedor inesperado ({vencedor}): revisar antes de congelar")

    # 2) as variantes do vencedor (regra anti-troca: só para testar hipóteses)
    c = conjuntos(caminho_cfg)["treino"]
    todas = list(c.X.columns)
    sus_if = set(diag["suspeitas_e_removidas"]["isolation_forest"]["todas"])
    sus_rf = set(diag["suspeitas_e_removidas"]["random_forest"]["todas"])
    fora_oleo = set(oleo["removidas"])
    configs = {
        "principal": (todas, todas),
        "variante_sem_suspeitas": ([x for x in todas if x not in sus_if], [x for x in todas if x not in sus_rf]),
        "variante_sem_nivel_oleo": ([x for x in todas if x not in fora_oleo], [x for x in todas if x not in fora_oleo]),
    }
    pasta = res / "congelado"
    pasta.mkdir(parents=True, exist_ok=True)
    registro = {"vencedor": vencedor, "empatados": empatados,
                "nota_pior_bloco": {a: nota[a] for a in base},
                "desempate_alarmes_falsos_por_dia": {a: lim[a]["desempate_alarmes_falsos_por_dia_media_blocos"]
                                                     for a in ("isolation_forest", "combinado")},
                "treino": {"janelas": int(len(c.y)), "janelas_normais": int((c.y == 0).sum()), "semente": cfg["semente"]},
                "modelos": {}}
    for nome, (ci, cr) in configs.items():
        m = modelo_operacional(vencedor, c.X, c.y, cfg, ci, cr)
        arq = pasta / f"{nome}.joblib"
        joblib.dump(m, arq)
        registro["modelos"][nome] = {"arquivo": arq.name, "sha256": sha256(arq), "limiar": round(m["limiar"], 6),
                                     "n_caracteristicas_if": len(ci),
                                     "removidas_if": sorted(set(todas) - set(ci))}
    commit = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    registro["congelado_em"] = {"commit": commit, "pipeline.py": sha256(RAIZ / "pipeline.py"),
                                "config": sha256(caminho_cfg), "CRITERIO.md": sha256(RAIZ / "CRITERIO.md")}
    registro["versoes"] = versoes()
    registro["regra_anti_troca"] = ("O principal é o escolhido pelo critério na validação; as variantes só testam "
                                    "hipóteses e não o substituem, mesmo que vão melhor no privado.")
    (RAIZ / "CONGELADO.json").write_text(json.dumps(registro, indent=2, ensure_ascii=False), encoding="utf-8")
    return registro


def versoes() -> dict:
    import scipy
    import sklearn
    return {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "scipy": scipy.__version__, "scikit-learn": sklearn.__version__}


ETAPAS = {"dados": etapa_dados, "validacao": etapa_validacao, "walkforward": etapa_walkforward,
          "diagnostico": etapa_diagnostico,
          "variante_oleo": etapa_variante_oleo,
          "limiar": etapa_limiar,
          "congelar": etapa_congelar}


def main(argv=None):
    p = argparse.ArgumentParser(description="Pipeline da Equipe Rocket (MetroPT-3).")
    p.add_argument("--config", default="config/rocket.yaml", help="arquivo YAML de configuração")
    p.add_argument("--etapa", default="dados", choices=sorted(ETAPAS), help="o que executar")
    a = p.parse_args(argv)
    caminho = Path(a.config)
    if not caminho.is_absolute():
        caminho = (Path.cwd() / caminho) if (Path.cwd() / caminho).exists() else (RAIZ / caminho)
    print(json.dumps(ETAPAS[a.etapa](str(caminho)), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())

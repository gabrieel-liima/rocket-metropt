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
    cfg["saida"] = os.environ.get("ROCKET_SAIDA", cfg["saida"])   # reprodução numa pasta separada
    return cfg


def arquivo_congelado(cfg: dict) -> Path:
    """CONGELADO.json oficial fica na raiz; numa reprodução (ROCKET_SAIDA), fica dentro da pasta dela."""
    return RAIZ / "CONGELADO.json" if cfg["saida"] == "resultados" else RAIZ / cfg["saida"] / "CONGELADO.json"


def pasta_modelos(cfg: dict) -> Path:
    return RAIZ / cfg["saida"] / "congelado"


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
    arquivo_congelado(cfg).write_text(json.dumps(registro, indent=2, ensure_ascii=False), encoding="utf-8")
    return registro


# ------------------------------------------------------------------ avaliação única nos testes (etapa 6)
FUNCOES_CONGELADAS = ("carregar_bruto", "rotular", "dividir", "janelar", "_caracteristicas", "preparar",
                      "pontuar", "pontuar_operacional", "percentil_ref", "com_persistencia")
LINHAS_DE_BASE = {  # main.pdf, tabela C.4 (scoring/baselines.yml do curso)
    "publico": {"trivial": 0.093, "rf_referencia": 0.432},
    "privado": {"trivial": 0.004, "rf_referencia": 0.062},
}


def _fontes(codigo: str) -> dict:
    import ast
    arvore = ast.parse(codigo)
    return {n.name: ast.get_source_segment(codigo, n) for n in arvore.body
            if isinstance(n, ast.FunctionDef) and n.name in FUNCOES_CONGELADAS}


def conferir_congelamento(caminho_cfg: str) -> dict:
    """Recusa rodar se qualquer coisa que define o score mudou desde o congelamento."""
    import subprocess
    arq = arquivo_congelado(carregar_config(caminho_cfg))
    if not arq.exists():
        raise SystemExit("CONGELADO.json não existe: congele antes (etapa 5).")
    cong = json.loads(arq.read_text(encoding="utf-8"))
    log = []
    for nome, info in cong["modelos"].items():
        arq_m = pasta_modelos(carregar_config(caminho_cfg)) / info["arquivo"]
        h = sha256(arq_m) if arq_m.exists() else "arquivo ausente"
        if h != info["sha256"]:
            raise SystemExit(f"hash do modelo {nome} não confere: {h} != {info['sha256']}")
        log.append(f"OK hash {nome}: {h[:12]}")
    commit = cong["congelado_em"]["commit"]
    antigo = subprocess.run(["git", "-C", str(RAIZ), "show", f"{commit}:pipeline.py"],
                            capture_output=True, text=True, check=True).stdout
    agora, antes = _fontes((RAIZ / "pipeline.py").read_text(encoding="utf-8")), _fontes(antigo)
    for f in FUNCOES_CONGELADAS:
        if agora.get(f) != antes.get(f):
            raise SystemExit(f"a função {f} mudou desde o congelamento ({commit[:7]})")
    log.append(f"OK {len(FUNCOES_CONGELADAS)} funções de pontuação idênticas às do commit {commit[:7]}")
    cfg_antes = yaml.safe_load(subprocess.run(["git", "-C", str(RAIZ), "show", f"{commit}:config/rocket.yaml"],
                                              capture_output=True, text=True, check=True).stdout)
    cfg_agora = carregar_config(caminho_cfg)
    for secao in ("dados", "falhas", "divisao", "janelas", "limiar", "modelos", "semente"):
        if cfg_antes[secao] != cfg_agora[secao]:
            raise SystemExit(f"a seção '{secao}' da configuração mudou desde o congelamento")
    log.append("OK configuração (dados, falhas, divisão, janelas, limiar, modelos, semente) igual à congelada")
    return {"congelado": cong, "log": log}


def avaliar(m: dict, c: Conjunto, cfg: dict, eventos: list) -> dict:
    """Métricas de um modelo congelado num conjunto. O score é o bruto (−score_samples do Isolation Forest);
    a persistência só entra nos alarmes e na matriz de confusão."""
    from sklearn.metrics import confusion_matrix, roc_auc_score
    s = pontuar_operacional(m, c.X)
    acima = s >= m["limiar"]
    alarme = com_persistencia(acima, cfg["limiar"]["persistencia_m"], cfg["limiar"]["persistencia_n"])
    vn, fp, fn, vp = confusion_matrix(c.y, alarme.astype(int), labels=[0, 1]).ravel()
    prev = float(c.y.mean())
    r = {**metricas(c.y, s), "pr_auc_reponderada_1pct": round(pr_auc_reponderada(c.y, s, 0.01), 4),
         "roc_auc": round(float(roc_auc_score(c.y, s)), 4), "lift": round(metricas(c.y, s)["pr_auc"] / prev, 1),
         "score_min": round(float(s.min()), 4), "score_max": round(float(s.max()), 4),
         "limiar": round(m["limiar"], 6),
         "matriz_confusao": {"VN": int(vn), "FP": int(fp), "FN": int(fn), "VP": int(vp)},
         "precisao_no_limiar": round(vp / (vp + fp), 4) if vp + fp else None,
         "revocacao_no_limiar": round(vp / (vp + fn), 4) if vp + fn else None,
         "acuracia_no_limiar": round((vp + vn) / len(c.y), 4), "acuracia_sempre_normal": round(1 - prev, 4),
         **resumo_alarmes(alarme, c.y, c.inicio)}
    r["eventos"] = []
    for ini, fim in eventos:
        ini, fim = pd.Timestamp(ini), pd.Timestamp(fim)
        # o alarme de uma janela só pode tocar quando ela termina: o instante do alarme é o fim da janela
        cand = alarme & np.asarray((c.fim >= ini - pd.Timedelta("24h")) & (c.fim <= fim))
        dentro = alarme & (c.y == 1)
        primeiro = c.fim[cand].min() if cand.any() else None
        r["eventos"].append({
            "inicio_documentado": str(ini), "fim_documentado": str(fim),
            "janelas_de_falha": int((c.y == 1).sum()), "janelas_de_falha_com_alarme": int(dentro.sum()),
            "detectado": bool(dentro.any()),
            "primeiro_alarme_24h_antes_ate_o_fim": str(primeiro) if primeiro is not None else None,
            "antecedencia_min": round((ini - primeiro).total_seconds() / 60, 1) if primeiro is not None else None})
    return r, s, alarme


def figuras_teste(nome: str, c: Conjunto, scores: dict, alarme_principal: np.ndarray, limiar: float,
                  eventos: list, pasta: Path) -> None:
    os.environ["MPLBACKEND"] = "Agg"   # figuras em arquivo, também quando chamado de dentro de um notebook
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import precision_recall_curve
    cores = {"principal": "#2a78d6", "variante_sem_suspeitas": "#eb6834", "variante_sem_nivel_oleo": "#1baf7a"}
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for k, s in scores.items():
        p, r, _ = precision_recall_curve(c.y, s)
        ax.plot(r, p, drawstyle="steps-post", lw=2 if k == "principal" else 1.3, color=cores[k],
                label=f"{k.replace('_', ' ')}: PR-AUC {metricas(c.y, s)['pr_auc']:.3f}")
    ax.axhline(c.y.mean(), ls="--", color="#898781", label=f"acaso (prevalência {c.y.mean():.4f})")
    ax.set_xlabel("revocação"); ax.set_ylabel("precisão"); ax.set_ylim(0, 1.02)
    ax.set_title(f"Curva precisão–revocação, teste {nome}", loc="left", fontweight="bold")
    ax.legend(fontsize=8, frameon=False); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(pasta / f"curva_pr_{nome}.png", dpi=150); plt.close(fig)

    from sklearn.metrics import confusion_matrix
    mat = confusion_matrix(c.y, alarme_principal.astype(int), labels=[0, 1])
    fig, ax = plt.subplots(figsize=(4.6, 4))
    ax.imshow(np.log1p(mat), cmap="Blues", vmax=np.log1p(mat.max()) * 1.4)
    for (i, j), v in np.ndenumerate(mat):
        ax.text(j, i, f"{[['VN', 'FP'], ['FN', 'VP']][i][j]}\n{v:,}".replace(",", "."), ha="center", va="center", fontsize=12)
    ax.set_xticks([0, 1], ["normal", "alarme"]); ax.set_yticks([0, 1], ["normal", "falha"])
    ax.set_xlabel("previsto (limiar + 3 de 4)"); ax.set_ylabel("real")
    ax.set_title(f"Matriz de confusão, teste {nome}", loc="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(pasta / f"matriz_confusao_{nome}.png", dpi=150); plt.close(fig)

    for ini, fim in eventos:
        ini, fim = pd.Timestamp(ini), pd.Timestamp(fim)
        z = np.asarray((c.fim >= ini - pd.Timedelta("36h")) & (c.fim <= fim + pd.Timedelta("12h")))
        fig, ax = plt.subplots(figsize=(10, 3.4))
        ax.axvspan(ini, fim, color="#d03b3b", alpha=0.15, lw=0, label="falha documentada")
        ax.plot(c.fim[z], scores["principal"][z], color="#2a78d6", lw=0.9, label="score do Isolation Forest")
        ax.axhline(limiar, color="black", ls="--", lw=1, label=f"limiar {limiar:.3f}")
        ax.plot(c.fim[z & alarme_principal], scores["principal"][z & alarme_principal], ".", color="#d03b3b",
                ms=4, label="alarme (3 de 4)")
        ax.set_ylabel("score"); ax.legend(fontsize=8, frameon=False, ncols=4, loc="upper left")
        ax.set_title(f"Score em torno do evento de {ini:%d/%m} (teste {nome}); eixo = fim de cada janela",
                     loc="left", fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(pasta / f"evento_{ini:%m%d}_{nome}.png", dpi=150); plt.close(fig)


def buracos_brutos(caminho_cfg: str, ini: pd.Timestamp, fim: pd.Timestamp, min_s: float = 3600) -> list:
    """Intervalos sem leitura de mais de `min_s` segundos nas leituras brutas, entre ini e fim."""
    t = _dados_rotulados(str(caminho_cfg))["timestamp"]
    t = t[(t >= ini) & (t <= fim)].to_numpy()
    d = np.diff(t).astype("timedelta64[s]").astype(float)
    return [(pd.Timestamp(t[i]), pd.Timestamp(t[i + 1])) for i in np.flatnonzero(d > min_s)]


def etapa_figuras_eventos(caminho_cfg: str) -> dict:
    """Refaz só as figuras dos eventos a partir dos scores GRAVADOS na execução única (sem recalcular nada):
    linha quebrada nos buracos de mais de 1 h, buracos sombreados, janelas que atravessam buraco vazadas."""
    os.environ["MPLBACKEND"] = "Agg"   # figuras em arquivo, também quando chamado de dentro de um notebook
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cfg = carregar_config(caminho_cfg)
    cong = json.loads(arquivo_congelado(cfg).read_text(encoding="utf-8"))
    limiar = cong["modelos"]["principal"]["limiar"]
    pasta = RAIZ / cfg["saida"] / "etapa6_teste"
    cj = conjuntos(caminho_cfg)
    info = {}
    for nome, (ini, fim) in (("publico", cfg["falhas"][2]), ("privado", cfg["falhas"][3])):
        c = cj[nome]
        s = pd.read_csv(pasta / f"submissao_{nome}_principal.csv")["score"].to_numpy()
        alarme = com_persistencia(s >= limiar, cfg["limiar"]["persistencia_m"], cfg["limiar"]["persistencia_n"])
        ini, fim = pd.Timestamp(ini), pd.Timestamp(fim)
        a, b = ini - pd.Timedelta("36h"), fim + pd.Timedelta("12h")
        z = np.asarray((c.fim >= a) & (c.fim <= b))
        atravessa = c.duracao_min > 60                       # janela que contém um buraco de > ~1 h
        idx = np.flatnonzero(z)
        y = s.copy().astype(float)
        quebra = np.r_[False, np.diff(c.fim.values.astype("int64")) > 3600e9] | atravessa
        y[quebra] = np.nan                                    # não liga pontos através dos buracos
        fig, ax = plt.subplots(figsize=(10, 3.6))
        bur = buracos_brutos(caminho_cfg, a, b)
        for k, (g0, g1) in enumerate(bur):
            ax.axvspan(g0, g1, color="#898781", alpha=0.25, lw=0, label="buraco nos dados (> 1 h)" if k == 0 else None)
        ax.axvspan(ini, fim, color="#d03b3b", alpha=0.15, lw=0, label="falha documentada")
        ax.plot(c.fim[idx], y[idx], color="#2a78d6", lw=0.9, label="score do Isolation Forest")
        za = z & atravessa
        ax.plot(c.fim[za], s[za], "o", mfc="none", color="#2a78d6", ms=5, label="janela que atravessa buraco")
        ax.axhline(limiar, color="black", ls="--", lw=1, label=f"limiar congelado {limiar:.3f}")
        ax.plot(c.fim[z & alarme], s[z & alarme], ".", color="#d03b3b", ms=5, label="alarme (3 de 4)")
        ax.set_ylabel("score"); ax.legend(fontsize=7.5, frameon=False, ncols=3, loc="upper left")
        ax.set_ylim(s[z].min() - 0.01, max(s[z].max(), limiar) + 0.05)
        ax.set_title(f"Score em torno do evento de {ini:%d/%m} (teste {nome}); eixo = fim de cada janela",
                     loc="left", fontweight="bold")
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(pasta / f"evento_{ini:%m%d}_{nome}.png", dpi=150); plt.close(fig)
        acima = np.flatnonzero(z & (s >= limiar))
        info[nome] = {"buracos_mais_de_1h": [(str(g0), str(g1)) for g0, g1 in bur],
                      "janelas_acima_do_limiar": int(len(acima)),
                      "acima_do_limiar_e_atravessam_buraco": int(atravessa[acima].sum()),
                      "maior_score": {"fim": str(c.fim[idx[np.argmax(s[idx])]]), "score": round(float(s[idx].max()), 4),
                                      "duracao_min": round(float(c.duracao_min[idx[np.argmax(s[idx])]]), 1)}}
    return info


def etapa_diagnostico_limiar(caminho_cfg: str) -> dict:
    """Diagnóstico POSTERIOR ao teste (DIAGNOSTICO_LIMIAR.md): não muda o limiar congelado nem a etapa 6."""
    import joblib
    cfg = carregar_config(caminho_cfg)
    cong = json.loads(arquivo_congelado(cfg).read_text(encoding="utf-8"))
    arq = pasta_modelos(cfg) / cong["modelos"]["principal"]["arquivo"]
    if sha256(arq) != cong["modelos"]["principal"]["sha256"]:
        raise SystemExit("hash do modelo principal não confere")
    m = joblib.load(arq)
    # 1) dias atípicos, só com o treino oficial
    treino_bruto, _, _ = dividir(_dados_rotulados(str(caminho_cfg)), cfg)
    d = treino_bruto.set_index("timestamp")
    carga = (d["Motor_current"] > 5).astype(float)
    dia = pd.DataFrame({"ciclo": carga.resample("1D").mean(), "leituras": carga.resample("1D").size()})
    dia = dia[dia["leituras"] >= 1000]
    atipicos = sorted(dia.index[dia["ciclo"] > 0.40].date)
    # 2) limiar alternativo: mesmo modelo congelado, referência sem os dias atípicos
    c = conjuntos(caminho_cfg)["treino"]
    s_tr = pontuar_operacional(m, c.X)
    fora = np.isin(c.inicio.date, atipicos) | np.isin(c.fim.date, atipicos)
    ref_alt = s_tr[(c.y == 0) & ~fora]
    q = cfg["limiar"]["quantil_normal"]
    limiares = {"congelado": m["limiar"], "sem_dias_atipicos": float(np.quantile(ref_alt, q))}
    # 3) as 4 configurações nos testes, com os scores gravados na execução única
    pasta6 = RAIZ / cfg["saida"] / "etapa6_teste"
    cj = conjuntos(caminho_cfg)
    pm, pn = cfg["limiar"]["persistencia_m"], cfg["limiar"]["persistencia_n"]
    saida = {"aviso": "POSTERIOR AO TESTE; não usado para escolher nada; limiar congelado inalterado",
             "dias_atipicos": [str(x) for x in atipicos],
             "janelas_normais_referencia": {"congelado": int((c.y == 0).sum()), "sem_dias_atipicos": int(len(ref_alt))},
             "limiares": {k: round(v, 6) for k, v in limiares.items()}, "conjuntos": {}}
    for nome, (ini, fim) in (("publico", cfg["falhas"][2]), ("privado", cfg["falhas"][3])):
        cc = cj[nome]
        s = pd.read_csv(pasta6 / f"submissao_{nome}_principal.csv")["score"].to_numpy()
        ini, fim = pd.Timestamp(ini), pd.Timestamp(fim)
        linhas = {}
        for rot_l, lim in limiares.items():
            for rot_p, persist in (("com_persistencia_3_de_4", True), ("sem_persistencia", False)):
                acima = s >= lim
                alarme = com_persistencia(acima, pm, pn) if persist else acima
                cand = alarme & np.asarray((cc.fim >= ini - pd.Timedelta("24h")) & (cc.fim <= fim))
                primeiro = cc.fim[cand].min() if cand.any() else None
                r = resumo_alarmes(alarme, cc.y, cc.inicio)
                r["antecedencia_min"] = round((ini - primeiro).total_seconds() / 60, 1) if primeiro is not None else None
                r["primeiro_alarme"] = str(primeiro) if primeiro is not None else None
                linhas[f"limiar_{rot_l}__{rot_p}"] = r
        saida["conjuntos"][nome] = linhas
    pasta = RAIZ / cfg["saida"] / "diagnostico_limiar_posterior"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "diagnostico_limiar.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    return saida


def etapa_teste(caminho_cfg: str, simulacao: bool = False) -> dict:
    """Etapa 6: avaliação ÚNICA dos modelos congelados no teste público e no privado."""
    import joblib
    import subprocess
    cfg = carregar_config(caminho_cfg)
    pasta = RAIZ / cfg["saida"] / ("etapa6_simulacao" if simulacao else "etapa6_teste")
    trava = pasta / "EXECUCAO_UNICA.json"
    if not simulacao and trava.exists():
        raise SystemExit(f"A etapa 6 já foi executada ({trava}). Ela roda uma única vez.")
    t0 = time.time()
    conf = conferir_congelamento(caminho_cfg)
    for linha in conf["log"]:
        print(linha, flush=True)
    sujo = subprocess.run(["git", "-C", str(RAIZ), "status", "--porcelain", "pipeline.py", "config"],
                          capture_output=True, text=True).stdout.strip()
    if sujo and not simulacao:
        raise SystemExit("pipeline.py ou config/ com alterações não registradas: faça o commit antes.")
    head = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    modelos = {n: joblib.load(pasta_modelos(cfg) / i["arquivo"]) for n, i in conf["congelado"]["modelos"].items()}
    pasta.mkdir(parents=True, exist_ok=True)
    if simulacao:   # teste do código no bloco A da validação, com modelos treinados só no ajuste
        c = conjuntos(caminho_cfg)["treino"]
        b = cfg["validacao"]["blocos"]["A"]
        aj, va, _ = separar_ajuste_validacao(c, b["inicio_validacao"], b["fim_validacao"], cfg["validacao"]["folga_janelas"])
        todas = list(c.X.columns)
        modelos = {"principal": modelo_operacional("isolation_forest", c.X[aj], c.y[aj], cfg, todas, todas)}
        sub = Conjunto("validacao_A", c.X[va].reset_index(drop=True), c.y[va], np.arange(int(va.sum())),
                       c.inicio[va], c.fim[va])
        alvos = {"validacao_A": (sub, [cfg["falhas"][1]])}
    else:
        cj = conjuntos(caminho_cfg)
        alvos = {"publico": (cj["publico"], [cfg["falhas"][2]]), "privado": (cj["privado"], [cfg["falhas"][3]])}
    saida = {"commit": head, "conferencia": conf["log"], "conjuntos": {}}
    for nome, (c, eventos) in alvos.items():
        print(f"--- {nome}: {len(c.y)} janelas, {int(c.y.sum())} de falha", flush=True)
        r_nome, scores, alarme_p = {}, {}, None
        for nm, m in modelos.items():
            r, s, alarme = avaliar(m, c, cfg, eventos)
            r_nome[nm], scores[nm] = r, s
            if nm == "principal":
                alarme_p = alarme
            sub = pd.DataFrame({"janela_id": c.janela_id, "score": s})
            validar_submissao(sub, c.janela_id)
            sub.to_csv(pasta / f"submissao_{nome}_{nm}.csv", index=False)
            print(f"{nm:25s} PR-AUC {r['pr_auc']:.4f} | reponderada 1% {r['pr_auc_reponderada_1pct']:.4f} | "
                  f"score em [{r['score_min']}, {r['score_max']}] | submissão válida", flush=True)
        figuras_teste(nome, c, scores, alarme_p, modelos["principal"]["limiar"], eventos, pasta)
        saida["conjuntos"][nome] = {"janelas": int(len(c.y)), "janelas_falha": int(c.y.sum()),
                                    "prevalencia": round(float(c.y.mean()), 4),
                                    "linhas_de_base_main_pdf_C4": LINHAS_DE_BASE.get(nome), "modelos": r_nome}
    saida["segundos"] = round(time.time() - t0, 1)
    saida["versoes"] = versoes()
    (pasta / "metricas_teste.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    if not simulacao:
        trava.write_text(json.dumps({"executado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "commit": head},
                                    ensure_ascii=False), encoding="utf-8")
    return saida


# ------------------------------------------------------------------ generalização e explicabilidade (etapa 8)
def _fisica_janela(caminho_cfg: str, ini: pd.Timestamp, fim: pd.Timestamp) -> dict:
    """Ciclo de trabalho e partidas do compressor na janela e nas 2 h anteriores (leituras brutas)."""
    d = _dados_rotulados(str(caminho_cfg))
    def medir(a, b):
        mc = d.loc[(d["timestamp"] >= a) & (d["timestamp"] <= b), "Motor_current"].to_numpy()
        em = mc > 5
        return {"leituras": int(len(mc)), "ciclo_de_trabalho": round(float(em.mean()), 3) if len(mc) else None,
                "partidas": int((em[1:] & ~em[:-1]).sum())}
    return {"janela": medir(ini, fim), "2h_antes": medir(fim - pd.Timedelta("2h"), fim)}


def _fisica_referencia(caminho_cfg: str, cfg: dict) -> dict:
    """Medianas das janelas normais do treino (janela) e dos blocos de 2 h sem falha (contexto)."""
    tr, _, _ = dividir(_dados_rotulados(str(caminho_cfg)), cfg)
    L, S = cfg["janelas"]["tamanho"], cfg["janelas"]["passo"]
    J = janelar(tr["Motor_current"].to_numpy() > 5, L, S)
    yj = janelar(tr["falha"].to_numpy(), L, S).max(1) == 0
    blocos = tr.set_index("timestamp")
    em = (blocos["Motor_current"] > 5).astype(int)
    b2 = pd.DataFrame({"ciclo": em.resample("2h").mean(), "partidas": em.diff().clip(lower=0).resample("2h").sum(),
                       "falha": blocos["falha"].resample("2h").max(), "n": em.resample("2h").size()})
    b2 = b2[(b2["falha"] == 0) & (b2["n"] >= 600)]
    return {"janela": {"ciclo_de_trabalho": round(float(np.median(J[yj].mean(1))), 3),
                       "partidas": float(np.median((J[yj][:, 1:] & ~J[yj][:, :-1]).sum(1)))},
            "2h_antes": {"ciclo_de_trabalho": round(float(b2["ciclo"].median()), 3),
                         "partidas": float(b2["partidas"].median())}}


def _zscores(m_if, x: pd.Series, n: int = 10) -> dict:
    z = (x[m_if.media_.index] - m_if.media_) / m_if.desvio_
    z = z.reindex(z.abs().sort_values(ascending=False).index)[:n]
    return {k: round(float(v), 2) for k, v in z.items()}


def etapa_explicacao(caminho_cfg: str) -> dict:
    """Etapa 8 (PLANO_ETAPA8.md): análise das execuções congeladas; nada substitui o modelo nem o limiar."""
    import copy
    import joblib
    cfg = carregar_config(caminho_cfg)
    res = RAIZ / cfg["saida"]
    pasta = res / "etapa8_generalizacao_explicacao"
    pasta.mkdir(parents=True, exist_ok=True)
    cong = json.loads(arquivo_congelado(cfg).read_text(encoding="utf-8"))
    arq = pasta_modelos(cfg) / cong["modelos"]["principal"]["arquivo"]
    if sha256(arq) != cong["modelos"]["principal"]["sha256"]:
        raise SystemExit("hash do modelo principal não confere")
    m = joblib.load(arq)
    cj = conjuntos(caminho_cfg)
    tr = cj["treino"]
    alvo = cfg["validacao"]["prevalencia_comum"]
    saida = {"aviso": "Análise das execuções congeladas: nenhum modelo substitui o principal; o limiar não muda."}

    # 1) auditoria: sorteio x walk-forward
    wf = json.loads((res / "etapa3_walkforward" / "walkforward.json").read_text(encoding="utf-8"))["resultados"]
    aud = {"isolation_forest": [], "random_forest": [], "contaminacao": []}
    n = len(tr.y)
    for s in cfg["validacao"]["sementes"]:
        rng = np.random.default_rng(s)
        val = np.zeros(n, bool)
        val[rng.choice(n, int(round(0.2 * n)), replace=False)] = True
        aj = ~val
        viz = np.zeros(n, bool)
        viz[1:] |= aj[:-1]
        viz[:-1] |= aj[1:]
        aud["contaminacao"].append(float(viz[val].mean()))
        k = copy.deepcopy(cfg); k["semente"] = s
        for alg in ("isolation_forest", "random_forest"):
            sc = pontuar(treinar(alg, tr.X[aj], tr.y[aj], k), tr.X[val])
            aud[alg].append(pr_auc_reponderada(tr.y[val], sc, alvo))
    saida["auditoria"] = {
        "contaminacao_media": round(float(np.mean(aud["contaminacao"])), 4),
        "sorteio_reponderada": {a: {"media": round(float(np.mean(aud[a])), 4), "min": round(min(aud[a]), 4),
                                    "max": round(max(aud[a]), 4)} for a in ("isolation_forest", "random_forest")},
        "walkforward_bloco_A_reponderada": {a: wf[a]["A"]["reponderada"] for a in ("isolation_forest", "random_forest")},
        "walkforward_nota_pior_bloco": {a: wf[a]["nota_pior_bloco"] for a in ("isolation_forest", "random_forest")}}

    # 2) número local x número honesto
    lim = json.loads((res / "etapa5_limiar" / "limiar_e_desempate.json").read_text(encoding="utf-8"))["resultados"]
    mt = json.loads((res / "etapa6_teste" / "metricas_teste.json").read_text(encoding="utf-8"))["conjuntos"]
    saida["local_x_honesto"] = {
        "validacao_bloco_A": {"pr_auc_reponderada": wf["isolation_forest"]["A"]["reponderada"]["media"],
                              "evento_detectado_sementes": lim["isolation_forest"]["A"]["evento_detectado_em_quantas_sementes"]},
        "validacao_bloco_B": {"pr_auc_reponderada": wf["isolation_forest"]["B"]["reponderada"]["media"],
                              "evento_detectado_sementes": lim["isolation_forest"]["B"]["evento_detectado_em_quantas_sementes"]},
        **{f"teste_{c}": {"pr_auc": mt[c]["modelos"]["principal"]["pr_auc"],
                          "pr_auc_reponderada": mt[c]["modelos"]["principal"]["pr_auc_reponderada_1pct"],
                          "evento_detectado": mt[c]["modelos"]["principal"]["eventos"][0]["detectado"],
                          "janelas_de_falha": mt[c]["janelas_falha"]} for c in ("publico", "privado")}}

    # 3) janelas concretas: maior score dentro do evento, sem buraco (duração <= 15 min)
    ref_fis = _fisica_referencia(caminho_cfg, cfg)
    saida["referencia_fisica_normal"] = ref_fis
    janelas = {}
    s_priv = pd.read_csv(res / "etapa6_teste" / "submissao_privado_principal.csv")["score"].to_numpy()
    s_tr = pontuar_operacional(m, tr.X)
    for rot, c, s, (ini, fim) in (("F4_privado", cj["privado"], s_priv, cfg["falhas"][3]),
                                  ("F2_maio", tr, s_tr, cfg["falhas"][1])):
        ini, fim = pd.Timestamp(ini), pd.Timestamp(fim)
        ok = (c.y == 1) & (c.duracao_min <= 15) & np.asarray((c.inicio >= ini - pd.Timedelta("10min")) & (c.fim <= fim + pd.Timedelta("10min")))
        i = int(np.flatnonzero(ok)[np.argmax(s[ok])])
        janelas[rot] = {"inicio": str(c.inicio[i]), "fim": str(c.fim[i]), "score": round(float(s[i]), 4),
                        "limiar_congelado": round(m["limiar"], 4), "acima_do_limiar": bool(s[i] >= m["limiar"]),
                        "zscores_top10": _zscores(m["if"], c.X.iloc[i]),
                        "fisica": _fisica_janela(caminho_cfg, c.inicio[i], c.fim[i])}
    # janela normal típica (para a figura): a de score mais próximo da mediana dos scores normais do treino
    norm = np.flatnonzero((tr.y == 0) & (tr.duracao_min <= 15))
    it = int(norm[np.argmin(np.abs(s_tr[norm] - np.median(s_tr[norm])))])
    janelas["normal_tipica"] = {"inicio": str(tr.inicio[it]), "fim": str(tr.fim[it]), "score": round(float(s_tr[it]), 4),
                                "fisica": _fisica_janela(caminho_cfg, tr.inicio[it], tr.fim[it])}

    # 4) alarme falso de 20/05 com o modelo do bloco A (20/05 fora da amostra)
    b = cfg["validacao"]["blocos"]["A"]
    aj, va, _ = separar_ajuste_validacao(tr, b["inicio_validacao"], b["fim_validacao"], cfg["validacao"]["folga_janelas"])
    m_a = treinar("isolation_forest", tr.X[aj], tr.y[aj], cfg)
    s_a = pontuar(m_a, tr.X)
    d20 = np.flatnonzero(va & (tr.y == 0) & (tr.duracao_min <= 15) & (np.asarray(tr.inicio.date) == pd.Timestamp("2020-05-20").date()))
    j = int(d20[np.argmax(s_a[d20])])
    normais_va = va & (tr.y == 0)
    janelas["alarme_falso_20_05"] = {
        "modelo": "Isolation Forest do bloco A (ajuste até 30/04, semente 42)", "inicio": str(tr.inicio[j]),
        "fim": str(tr.fim[j]), "score": round(float(s_a[j]), 4),
        "posicao_entre_normais_da_validacao": int((s_a[normais_va] > s_a[j]).sum()) + 1,
        "normais_na_validacao": int(normais_va.sum()),
        "zscores_top10": _zscores(m_a, tr.X.iloc[j]), "fisica": _fisica_janela(caminho_cfg, tr.inicio[j], tr.fim[j])}
    saida["janelas"] = janelas

    # 5) teste de sanidade: importância por permutação no privado, rótulos verdadeiros x embaralhados
    pv = cj["privado"]
    y_emb = np.random.default_rng(0).permutation(pv.y)
    imp_v = importancia_permutacao(m["if"], pv.X, pv.y, 5, cfg["semente"])
    imp_e = importancia_permutacao(m["if"], pv.X, y_emb, 5, cfg["semente"])
    imp_v.to_csv(pasta / "importancia_privado_rotulos_verdadeiros.csv", index=False)
    imp_e.to_csv(pasta / "importancia_privado_rotulos_embaralhados.csv", index=False)
    juntos = imp_v.merge(imp_e, on="caracteristica", suffixes=("_verdadeiro", "_embaralhado"))
    from scipy.stats import spearmanr
    saida["sanidade"] = {
        "pr_auc_base": {"verdadeiro": round(float(imp_v["pr_auc_base"].iloc[0]), 4),
                        "embaralhado": round(float(imp_e["pr_auc_base"].iloc[0]), 4)},
        "maior_queda": {"verdadeiro": round(float(imp_v["queda_media"].max()), 4),
                        "embaralhado": round(float(imp_e["queda_media"].abs().max()), 4)},
        "top10_verdadeiro": imp_v.head(10)[["caracteristica", "queda_media", "desvio"]].round(4).to_dict("records"),
        "top10_embaralhado": imp_e.head(10)[["caracteristica", "queda_media", "desvio"]].round(4).to_dict("records"),
        "spearman_entre_as_listas": round(float(spearmanr(juntos["queda_media_verdadeiro"], juntos["queda_media_embaralhado"])[0]), 3),
        "top10_em_comum": int(len(set(imp_v.head(10)["caracteristica"]) & set(imp_e.head(10)["caracteristica"])))}

    # 6) variantes no privado e no público
    saida["variantes"] = {c: {nm: {k: mt[c]["modelos"][nm][k] for k in ("pr_auc", "pr_auc_reponderada_1pct", "roc_auc")}
                              for nm in mt[c]["modelos"]} for c in ("publico", "privado")}
    saida["versoes"] = versoes()
    (pasta / "explicacao.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    figuras_etapa8(caminho_cfg, saida, pasta)
    return {k: saida[k] for k in ("auditoria", "local_x_honesto", "sanidade")}


def figuras_etapa8(caminho_cfg: str, r: dict, pasta: Path) -> None:
    os.environ["MPLBACKEND"] = "Agg"   # figuras em arquivo, também quando chamado de dentro de um notebook
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    AZUL, LARANJA, AQUA, CINZA, CRITICO = "#2a78d6", "#eb6834", "#1baf7a", "#898781", "#d03b3b"
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left",
                         "axes.titleweight": "bold", "axes.titlesize": 11, "font.size": 10})

    # (a) auditoria
    a = r["auditoria"]
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    rot = ["Isolation Forest", "Random Forest"]
    sor = [a["sorteio_reponderada"][k]["media"] for k in ("isolation_forest", "random_forest")]
    wfa = [a["walkforward_bloco_A_reponderada"][k]["media"] for k in ("isolation_forest", "random_forest")]
    yy = np.arange(2)
    ax.barh(yy + 0.2, sor, 0.36, color=LARANJA, label="sorteio de janelas (vazado)")
    ax.barh(yy - 0.2, wfa, 0.36, color=AZUL, label="walk-forward, bloco A (maio)")
    for i in range(2):
        ax.text(sor[i] + 0.01, i + 0.2, f"{sor[i]:.3f}", va="center", fontsize=9)
        ax.text(wfa[i] + 0.01, i - 0.2, f"{wfa[i]:.3f}", va="center", fontsize=9)
    ax.set_yticks(yy, rot); ax.set_xlim(0, 1.1); ax.set_xlabel("PR-AUC reponderada para 1% (média de 5 sementes)")
    ax.set_title(f"O sorteio infla o Random Forest, que usa rótulos; o Isolation Forest não ganha com ele\n"
                 f"({a['contaminacao_media']:.1%} das janelas de validação do sorteio têm uma vizinha no ajuste)", fontsize=10)
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    fig.tight_layout(); fig.savefig(pasta / "auditoria_sorteio_x_walkforward.png", dpi=150); plt.close(fig)

    # (b) local x honesto
    lh = r["local_x_honesto"]
    nomes = ["validação, abril (F1)\nmédia de 5 sementes", "validação, maio (F2)\nmédia de 5 sementes",
             "teste público, junho (F3)\nmodelo congelado", "teste privado, julho (F4)\nmodelo congelado"]
    vals = [lh["validacao_bloco_B"]["pr_auc_reponderada"], lh["validacao_bloco_A"]["pr_auc_reponderada"],
            lh["teste_publico"]["pr_auc_reponderada"], lh["teste_privado"]["pr_auc_reponderada"]]
    det = [f"{lh['validacao_bloco_B']['evento_detectado_sementes']} de 5",
           f"{lh['validacao_bloco_A']['evento_detectado_sementes']} de 5",
           "não" if not lh["teste_publico"]["evento_detectado"] else "sim",
           "não" if not lh["teste_privado"]["evento_detectado"] else "sim"]
    fig, ax = plt.subplots(figsize=(8.6, 4.0))
    cores = [AZUL, AZUL, LARANJA, LARANJA]
    ax.bar(range(4), vals, 0.55, color=cores)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.02, f"{v:.3f}", ha="center", fontsize=9)
        ax.text(i, -0.25, f"alarme no evento:\n{det[i]}", ha="center", va="top", fontsize=8.5,
                color=CRITICO if det[i] == "não" else "black")
    ax.set_xticks(range(4), nomes, fontsize=8.5); ax.set_ylim(0, 1); ax.set_ylabel("PR-AUC reponderada para 1%")
    ax.set_title("A ordenação se manteve (em 1 evento por teste); a decisão no limiar congelado falhou")
    ax.text(0.5, 0.93, "número local (validação)", transform=ax.get_xaxis_transform(), ha="center", fontsize=8.5, color=CINZA)
    ax.text(2.5, 0.93, "número honesto (teste)", transform=ax.get_xaxis_transform(), ha="center", fontsize=8.5, color=CINZA)
    fig.subplots_adjust(bottom=0.34, left=0.09, right=0.99, top=0.88)
    fig.savefig(pasta / "local_x_honesto.png", dpi=150); plt.close(fig)

    # (c) z-scores das janelas concretas
    js = r["janelas"]
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.6))
    for ax, chave, tit, cor in ((axs[0], "F4_privado", "Maior score no F4 (julho, privado)", CRITICO),
                                (axs[1], "F2_maio", "Maior score no F2 (maio, treino)", CRITICO),
                                (axs[2], "alarme_falso_20_05", "Alarme falso: 20/05, sem falha registrada", CINZA)):
        z = js[chave]["zscores_top10"]
        k = list(z)[::-1]
        ax.barh(range(len(k)), [z[x] for x in k], color=[AZUL if z[x] > 0 else LARANJA for x in k])
        ax.set_yticks(range(len(k)), k, fontsize=8)
        ax.axvline(0, color=CINZA, lw=0.8)
        f = js[chave]["fisica"]
        ax.set_title(f"{tit}\njanela de {pd.Timestamp(js[chave]['inicio']):%d/%m %H:%M} · score {js[chave]['score']}\n"
                     f"em carga {f['janela']['ciclo_de_trabalho']:.0%} da janela · {f['2h_antes']['partidas']} partidas em 2 h",
                     fontsize=9)
        ax.set_xlabel("z (desvios da média das janelas normais)")
    fig.suptitle("O que pesou: z-scores das 10 características mais afastadas do normal "
                 "(azul = acima da média, laranja = abaixo)", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(pasta / "zscores_janelas.png", dpi=150); plt.close(fig)

    # (d) física: corrente do motor nas 3 h até o fim de cada janela
    d = _dados_rotulados(str(caminho_cfg))
    fig, axs = plt.subplots(4, 1, figsize=(10, 7.4), sharey=True)
    for ax, chave, tit in ((axs[0], "normal_tipica", "Janela normal típica"),
                           (axs[1], "F2_maio", "F2 (maio)"), (axs[2], "F4_privado", "F4 (julho)"),
                           (axs[3], "alarme_falso_20_05", "20/05, alarme falso (sem falha registrada)")):
        fim = pd.Timestamp(js[chave]["fim"]); ini = pd.Timestamp(js[chave]["inicio"])
        t = d[(d["timestamp"] >= fim - pd.Timedelta("3h")) & (d["timestamp"] <= fim)]
        ax.plot(t["timestamp"], t["Motor_current"], color=AZUL, lw=0.8)
        ax.axvspan(ini, fim, color=AQUA, alpha=0.2, lw=0)
        ax.axhline(5, color=CINZA, ls="--", lw=0.8)
        f = js[chave]["fisica"]["2h_antes"]
        ax.set_title(f"{tit}: em carga {f['ciclo_de_trabalho']:.0%} das 2 h antes, {f['partidas']} partidas", fontsize=9.5)
        ax.set_ylabel("corrente (A)")
        import matplotlib.dates as mdates
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))
    axs[0].text(1.0, 1.02, "faixa verde = a janela explicada · tracejado = 5 A (em carga)", transform=axs[0].transAxes,
                ha="right", fontsize=8, color=CINZA)
    fig.suptitle("Vazamento = compressor em carga contínua, quase sem partidas (3 h até o fim da janela)",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(pasta / "fisica_corrente_motor.png", dpi=150); plt.close(fig)

    # (e) sanidade
    s = r["sanidade"]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), sharex=True)
    for ax, chave, tit, cor in ((axs[0], "top10_verdadeiro", "Rótulos verdadeiros", AZUL),
                                (axs[1], "top10_embaralhado", "Rótulos de avaliação embaralhados", CINZA)):
        t = s[chave][::-1]
        ax.barh(range(len(t)), [x["queda_media"] for x in t], xerr=[x["desvio"] for x in t], color=cor)
        ax.set_yticks(range(len(t)), [x["caracteristica"] for x in t], fontsize=8)
        ax.set_title(f"{tit}: PR-AUC base {s['pr_auc_base']['verdadeiro' if cor == AZUL else 'embaralhado']}", fontsize=9.5)
        ax.set_xlabel("queda da PR-AUC ao embaralhar a característica")
    fig.suptitle(f"A importância medida depende dos rótulos de avaliação (mesmo modelo): maior queda "
                 f"{s['maior_queda']['verdadeiro']} com os verdadeiros, {s['maior_queda']['embaralhado']} com os embaralhados",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(pasta / "sanidade_importancia.png", dpi=150); plt.close(fig)


def _oclusao(m_if, x: pd.Series, mediana: pd.Series, n: int = 10) -> dict:
    """Importância local: queda do score da janela ao trocar cada característica pela mediana normal."""
    cols = list(m_if.media_.index)
    base = x[cols].to_frame().T
    variantes = pd.concat([base] * len(cols), ignore_index=True)
    for i, c in enumerate(cols):
        variantes.loc[i, c] = mediana[c]
    s0 = float(pontuar(m_if, base)[0])
    queda = pd.Series(s0 - pontuar(m_if, variantes), index=cols).sort_values(ascending=False)
    return {"score": round(s0, 4), "top10": {k: round(float(v), 4) for k, v in queda.head(n).items()}}


def _comparar_perfis(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    from scipy.stats import spearmanr
    j = a.merge(b, on="caracteristica", suffixes=("_real", "_lixo"))
    return {"spearman": round(float(spearmanr(j["queda_media_real"], j["queda_media_lixo"])[0]), 3),
            "top10_em_comum": int(len(set(a.head(10)["caracteristica"]) & set(b.head(10)["caracteristica"]))),
            "top10_real": a.head(10)[["caracteristica", "queda_media", "desvio"]].round(4).to_dict("records"),
            "top10_lixo": b.head(10)[["caracteristica", "queda_media", "desvio"]].round(4).to_dict("records")}


def etapa_sanidade_modelo(caminho_cfg: str) -> dict:
    """Teste de sanidade da aula 5, seção 14 (PLANO_ETAPA8.md, complemento): modelo real x modelo 'lixo'."""
    import joblib
    from sklearn.metrics import average_precision_score
    cfg = carregar_config(caminho_cfg)
    res = RAIZ / cfg["saida"]
    pasta = res / "etapa8_generalizacao_explicacao"
    cong = json.loads(arquivo_congelado(cfg).read_text(encoding="utf-8"))
    arq = pasta_modelos(cfg) / cong["modelos"]["principal"]["arquivo"]
    if sha256(arq) != cong["modelos"]["principal"]["sha256"]:
        raise SystemExit("hash do modelo principal não confere")
    m = joblib.load(arq)
    ex = json.loads((pasta / "explicacao.json").read_text(encoding="utf-8"))
    cj = conjuntos(caminho_cfg)
    tr, pv = cj["treino"], cj["privado"]
    b = cfg["validacao"]["blocos"]["A"]
    aj, va, _ = separar_ajuste_validacao(tr, b["inicio_validacao"], b["fim_validacao"], cfg["validacao"]["folga_janelas"])
    rng = np.random.default_rng(0)
    out = {"aviso": "Complemento do teste de sanidade (aula 5, seção 14); nada substitui o modelo congelado."}

    # 7a) Random Forest do bloco A: real x treinado com y embaralhado
    rf = treinar("random_forest", tr.X[aj], tr.y[aj], cfg)
    rf_lixo = treinar("random_forest", tr.X[aj], rng.permutation(tr.y[aj]), cfg)
    imp_rf = importancia_permutacao(rf, tr.X[va], tr.y[va], 20, cfg["semente"])
    imp_rf_lixo = importancia_permutacao(rf_lixo, tr.X[va], tr.y[va], 20, cfg["semente"])
    mdi = pd.DataFrame({"caracteristica": tr.X.columns, "real": rf.feature_importances_, "lixo": rf_lixo.feature_importances_})
    from scipy.stats import spearmanr
    out["random_forest_bloco_A"] = {
        "pr_auc_validacao": {"real": round(float(average_precision_score(tr.y[va], pontuar(rf, tr.X[va]))), 4),
                             "lixo": round(float(average_precision_score(tr.y[va], pontuar(rf_lixo, tr.X[va]))), 4),
                             "acaso": round(float(tr.y[va].mean()), 4)},
        "repeticoes_permutacao": 20,
        "mdi": {"spearman": round(float(spearmanr(mdi["real"], mdi["lixo"])[0]), 3),
                "top10_em_comum": int(len(set(mdi.nlargest(10, "real")["caracteristica"]) & set(mdi.nlargest(10, "lixo")["caracteristica"]))),
                "top10_real": mdi.nlargest(10, "real")[["caracteristica", "real"]].round(4).to_dict("records"),
                "top10_lixo": mdi.nlargest(10, "lixo")[["caracteristica", "lixo"]].round(4).to_dict("records")},
        **_comparar_perfis(imp_rf, imp_rf_lixo)}

    # 7b) Isolation Forest: real x treinado com cada coluna embaralhada
    def lixo_de(X_normais: pd.DataFrame):
        Xp = pd.DataFrame({c: rng.permutation(X_normais[c].to_numpy()) for c in X_normais.columns})
        return treinar("isolation_forest", Xp, np.zeros(len(Xp), int), cfg)
    normais_tr = tr.X[tr.y == 0].reset_index(drop=True)
    if_lixo = lixo_de(normais_tr)
    normais_a = tr.X[aj & (tr.y == 0)].reset_index(drop=True)
    m_a = treinar("isolation_forest", tr.X[aj], tr.y[aj], cfg)
    m_a_lixo = lixo_de(normais_a)
    imp_if = pd.read_csv(pasta / "importancia_privado_rotulos_verdadeiros.csv")
    imp_if_lixo = importancia_permutacao(if_lixo, pv.X, pv.y, 5, cfg["semente"])
    out["isolation_forest_privado"] = {
        "pr_auc_privado": {"real_congelado": round(float(average_precision_score(pv.y, pontuar(m["if"], pv.X))), 4),
                           "lixo": round(float(average_precision_score(pv.y, pontuar(if_lixo, pv.X))), 4)},
        **_comparar_perfis(imp_if, imp_if_lixo)}
    js = ex["janelas"]
    janelas = {}
    for rot, conj, real, lixo, normais in (("F4_privado", pv, m["if"], if_lixo, normais_tr),
                                          ("F2_maio", tr, m["if"], if_lixo, normais_tr),
                                          ("alarme_falso_20_05", tr, m_a, m_a_lixo, normais_a)):
        i = int(np.flatnonzero(conj.inicio == pd.Timestamp(js[rot]["inicio"]))[0])
        x = conj.X.iloc[i]
        med = normais.median()
        oc_r, oc_l = _oclusao(real, x, med), _oclusao(lixo, x, med)
        z_r, z_l = _zscores(real, x), _zscores(lixo, x)
        janelas[rot] = {"inicio": js[rot]["inicio"], "zscores_identicos": z_r == z_l,
                        "oclusao_real": oc_r, "oclusao_lixo": oc_l,
                        "oclusao_top10_em_comum": len(set(oc_r["top10"]) & set(oc_l["top10"]))}
    out["janelas"] = janelas
    out["versoes"] = versoes()
    (pasta / "sanidade_modelo.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    figuras_sanidade_modelo(out, pasta)
    return {k: {kk: vv for kk, vv in v.items() if not kk.startswith("top10_")} if isinstance(v, dict) else v
            for k, v in out.items() if k != "janelas"} | {"janelas": {k: {"zscores_identicos": v["zscores_identicos"],
            "oclusao_top10_em_comum": v["oclusao_top10_em_comum"], "score_real": v["oclusao_real"]["score"],
            "score_lixo": v["oclusao_lixo"]["score"]} for k, v in janelas.items()}}


def figuras_sanidade_modelo(r: dict, pasta: Path) -> None:
    os.environ["MPLBACKEND"] = "Agg"
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    AZUL, CINZA = "#2a78d6", "#898781"
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left",
                         "axes.titleweight": "bold", "axes.titlesize": 9.5, "font.size": 9})
    fig, axs = plt.subplots(2, 2, figsize=(12, 7.6))
    rf, iff = r["random_forest_bloco_A"], r["isolation_forest_privado"]
    paineis = (
        (axs[0, 0], [(x["caracteristica"], x["real"], 0) for x in rf["mdi"]["top10_real"]], AZUL,
         f"Random Forest real (maio): MDI · PR-AUC {rf['pr_auc_validacao']['real']}", "MDI"),
        (axs[0, 1], [(x["caracteristica"], x["lixo"], 0) for x in rf["mdi"]["top10_lixo"]], CINZA,
         f"Random Forest lixo (rótulos embaralhados): MDI · PR-AUC {rf['pr_auc_validacao']['lixo']}", "MDI"),
        (axs[1, 0], [(x["caracteristica"], x["queda_media"], x["desvio"]) for x in iff["top10_real"]], AZUL,
         f"Isolation Forest real (privado, F4): permutação · PR-AUC {iff['pr_auc_privado']['real_congelado']}",
         "queda da PR-AUC ao embaralhar"),
        (axs[1, 1], [(x["caracteristica"], x["queda_media"], x["desvio"]) for x in iff["top10_lixo"]], CINZA,
         f"Isolation Forest lixo (colunas embaralhadas): permutação · PR-AUC {iff['pr_auc_privado']['lixo']}",
         "queda da PR-AUC ao embaralhar"))
    for ax, dados, cor, tit, xl in paineis:
        dados = dados[::-1]
        ax.barh(range(len(dados)), [d[1] for d in dados], xerr=[d[2] for d in dados], color=cor)
        ax.set_yticks(range(len(dados)), [d[0] for d in dados], fontsize=8)
        ax.set_title(tit, fontsize=9); ax.set_xlabel(xl)
    for lin in (0, 1):
        m = max(axs[lin, 0].get_xlim()[1], axs[lin, 1].get_xlim()[1])
        axs[lin, 0].set_xlim(0, m); axs[lin, 1].set_xlim(0, m)
    axs[0, 1].text(1.0, -0.3, f"MDI: Spearman {rf['mdi']['spearman']} · 10 maiores em comum: {rf['mdi']['top10_em_comum']}  |  "
                   f"permutação: Spearman {rf['spearman']} · em comum: {rf['top10_em_comum']}",
                   transform=axs[0, 1].transAxes, ha="right", fontsize=8.5)
    axs[1, 1].text(1.0, -0.3, f"Spearman entre os perfis: {iff['spearman']} · 10 maiores em comum: {iff['top10_em_comum']}",
                   transform=axs[1, 1].transAxes, ha="right", fontsize=8.5)
    fig.suptitle("Teste de sanidade (aula 5, seção 14): o Random Forest passa; o Isolation Forest 'lixo' quase empata",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(h_pad=3.5); fig.savefig(pasta / "sanidade_modelo_real_x_lixo.png", dpi=150); plt.close(fig)


# ------------------------------------------------------------------ um comando + reprodução (etapa 7)
SEQUENCIA = ("dados", "validacao", "walkforward", "diagnostico", "variante_oleo", "limiar", "congelar", "teste",
             "explicacao", "sanidade_modelo")


def etapa_tudo(caminho_cfg: str) -> dict:
    """O pipeline inteiro, do CSV bruto às submissões, num comando. Fora da pasta oficial ('resultados'),
    é uma REPRODUÇÃO: não toca no CONGELADO.json nem na execução única oficial."""
    cfg = carregar_config(caminho_cfg)
    if cfg["saida"] == "resultados" and (RAIZ / "resultados" / "etapa6_teste" / "EXECUCAO_UNICA.json").exists():
        raise SystemExit("A execução oficial já existe. Para reproduzir, use ROCKET_SAIDA=resultados_reproducao.")
    tempos = {}
    for etapa in SEQUENCIA:
        t0 = time.time()
        print(f"=== etapa {etapa} ...", flush=True)
        ETAPAS[etapa](caminho_cfg)
        tempos[etapa] = round(time.time() - t0, 1)
        print(f"=== etapa {etapa} concluída em {tempos[etapa]} s", flush=True)
    return {"saida": cfg["saida"], "segundos_por_etapa": tempos, "total_s": round(sum(tempos.values()), 1)}


def etapa_comparar_reproducao(caminho_cfg: str) -> dict:
    """Compara a reprodução (pasta ROCKET_SAIDA) com a execução oficial, em dois níveis:

    1. Modelos equivalentes (define `tudo_igual`): mesmo vencedor; limiares iguais (|Δ| <= 1e-9); scores das
       submissões iguais janela a janela (|Δ| <= 1e-9) e os mesmos modelos pontuando as mesmas janelas; métricas
       iguais.
    2. Arquivo byte a byte: o sha256 dos modelos. Ele só se repete na mesma máquina: em outra CPU, a ordem das somas
       em ponto flutuante muda os últimos bits da média e do desvio guardados no modelo, e o arquivo muda, sem mudar
       os scores (ver resultados/reprodutibilidade/INVESTIGACAO_HASH.md).
    """
    import joblib
    cfg = carregar_config(caminho_cfg)
    if cfg["saida"] == "resultados":
        raise SystemExit("Defina ROCKET_SAIDA com a pasta da reprodução.")
    tol = 1e-9
    of = json.loads((RAIZ / "CONGELADO.json").read_text(encoding="utf-8"))
    rp = json.loads(arquivo_congelado(cfg).read_text(encoding="utf-8"))
    mo = json.loads((RAIZ / "resultados/etapa6_teste/metricas_teste.json").read_text(encoding="utf-8"))["conjuntos"]
    mr = json.loads((RAIZ / cfg["saida"] / "etapa6_teste/metricas_teste.json").read_text(encoding="utf-8"))["conjuntos"]
    cj = conjuntos(caminho_cfg)
    equiv, bytes_ = [], []
    equiv.append({"item": "vencedor pelo critério", "oficial": of["vencedor"], "reproducao": rp["vencedor"],
                  "igual": of["vencedor"] == rp["vencedor"]})
    for nome in of["modelos"]:
        m_of = joblib.load(RAIZ / "resultados" / "congelado" / of["modelos"][nome]["arquivo"])
        m_rp = joblib.load(pasta_modelos(cfg) / rp["modelos"][nome]["arquivo"])
        d_lim = abs(m_of["limiar"] - m_rp["limiar"])
        equiv.append({"item": f"{nome}: limiar", "oficial": round(m_of["limiar"], 9), "reproducao": round(m_rp["limiar"], 9),
                      "diferenca_max": d_lim, "igual": d_lim <= tol})
        for c in ("publico", "privado"):
            a = pd.read_csv(RAIZ / "resultados/etapa6_teste" / f"submissao_{c}_{nome}.csv")
            b = pd.read_csv(RAIZ / cfg["saida"] / "etapa6_teste" / f"submissao_{c}_{nome}.csv")
            d_sub = float(np.max(np.abs(a["score"].to_numpy() - b["score"].to_numpy()))) \
                if a["janela_id"].equals(b["janela_id"]) else float("inf")
            equiv.append({"item": f"{c} / {nome}: scores das submissões ({len(a)} janelas)",
                          "oficial": "submissão oficial", "reproducao": "submissão reproduzida",
                          "diferenca_max": d_sub, "igual": d_sub <= tol})
            d_mod = float(np.max(np.abs(pontuar_operacional(m_of, cj[c].X) - pontuar_operacional(m_rp, cj[c].X))))
            equiv.append({"item": f"{c} / {nome}: os dois modelos pontuando as mesmas janelas",
                          "oficial": "modelo oficial", "reproducao": "modelo reproduzido",
                          "diferenca_max": d_mod, "igual": d_mod <= tol})
            for campo in ("pr_auc", "pr_auc_reponderada_1pct", "janelas_em_alarme"):
                x, y = mo[c]["modelos"][nome][campo], mr[c]["modelos"][nome][campo]
                equiv.append({"item": f"{c} / {nome}: {campo}", "oficial": x, "reproducao": y, "igual": x == y})
        a, b = of["modelos"][nome]["sha256"], rp["modelos"][nome]["sha256"]
        bytes_.append({"item": f"{nome}: sha256 do arquivo", "oficial": a[:16], "reproducao": b[:16], "igual": a == b})
    eq, by = all(l["igual"] for l in equiv), all(l["igual"] for l in bytes_)
    saida = {"tudo_igual": eq, "modelos_equivalentes": eq, "arquivos_byte_a_byte": by, "tolerancia": tol,
             "maior_diferenca_de_score": max(l.get("diferenca_max", 0.0) for l in equiv),
             "explicacao_byte_a_byte": ("O sha256 só se repete na mesma máquina. Em outra CPU, a ordem das somas em ponto "
                                        "flutuante muda os últimos bits da média e do desvio guardados no modelo; o arquivo "
                                        "muda, os scores não. O que define a reprodução é o nível 1."),
             "nivel_1_modelos_equivalentes": equiv, "nivel_2_arquivo_byte_a_byte": bytes_, "versoes": versoes()}
    (RAIZ / cfg["saida"] / "comparacao_com_oficial.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False),
                                                                    encoding="utf-8")
    print(f"Modelos equivalentes (define a reprodução): {eq} | maior diferença de score: "
          f"{saida['maior_diferenca_de_score']:.3e} (tolerância {tol:g})", flush=True)
    print(f"Arquivos byte a byte (só na mesma máquina): {by}", flush=True)
    return {k: saida[k] for k in ("tudo_igual", "modelos_equivalentes", "arquivos_byte_a_byte", "maior_diferenca_de_score")}


def versoes() -> dict:
    import scipy
    import sklearn
    return {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "scipy": scipy.__version__, "scikit-learn": sklearn.__version__}


ETAPAS = {"dados": etapa_dados, "validacao": etapa_validacao, "walkforward": etapa_walkforward,
          "diagnostico": etapa_diagnostico,
          "variante_oleo": etapa_variante_oleo,
          "limiar": etapa_limiar,
          "congelar": etapa_congelar,
          "simulacao_teste": lambda c: etapa_teste(c, simulacao=True), "teste": etapa_teste,
          "figuras_eventos": etapa_figuras_eventos,
          "diagnostico_limiar": etapa_diagnostico_limiar,
          "explicacao": etapa_explicacao, "sanidade_modelo": etapa_sanidade_modelo,
          "tudo": etapa_tudo, "comparar_reproducao": etapa_comparar_reproducao}


def main(argv=None):
    p = argparse.ArgumentParser(description="Pipeline da Equipe Rocket (MetroPT-3).")
    p.add_argument("--config", default="config/rocket.yaml", help="arquivo YAML de configuração")
    p.add_argument("--etapa", default="tudo", choices=sorted(ETAPAS), help="o que executar (padrão: o pipeline inteiro)")
    a = p.parse_args(argv)
    caminho = Path(a.config)
    if not caminho.is_absolute():
        caminho = (Path.cwd() / caminho) if (Path.cwd() / caminho).exists() else (RAIZ / caminho)
    print(json.dumps(ETAPAS[a.etapa](str(caminho)), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())

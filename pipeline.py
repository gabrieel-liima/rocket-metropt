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


def versoes() -> dict:
    import scipy
    import sklearn
    return {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "scipy": scipy.__version__, "scikit-learn": sklearn.__version__}


ETAPAS = {"dados": etapa_dados}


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

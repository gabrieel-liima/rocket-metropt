"""Testes mínimos (etapa 1): ids das janelas oficiais e formato da submissão.

Os números esperados são os da aula 2, seção 9 (saída do notebook).
Rodar:  pytest -q tests/
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import pipeline as pl

CFG = str(Path(__file__).resolve().parents[1] / "config" / "rocket.yaml")
ESPERADO = {"treino": (29571, 371), "publico": (6204, 579), "privado": (14785, 56)}


@pytest.fixture(scope="module")
def cj():
    return pl.conjuntos(CFG)


@pytest.mark.parametrize("nome", list(ESPERADO))
def test_janelas_oficiais(cj, nome):
    n, n_falha = ESPERADO[nome]
    c = cj[nome]
    assert len(c.y) == n and int(c.y.sum()) == n_falha
    assert np.array_equal(c.janela_id, np.arange(n))          # ids 0..n-1 na ordem das janelas
    assert c.X.shape == (n, 84)


def test_rotulo_nao_entra_nas_caracteristicas(cj):
    assert not any("falha" in col for col in cj["privado"].X.columns)


def test_janelas_nao_atravessam_divisao(cj):
    assert cj["treino"].fim.max() < cj["publico"].inicio.min()
    assert cj["publico"].fim.max() < cj["privado"].inicio.min()


def test_submissao_valida_e_invalida(cj):
    ids = cj["privado"].janela_id
    boa = pd.DataFrame({"janela_id": ids, "score": np.linspace(0, 1, len(ids))})
    pl.validar_submissao(boa, ids)
    for ruim in (boa.rename(columns={"score": "s"}),                 # coluna errada
                 boa.assign(score=boa["score"] + 1),                 # fora de [0, 1]
                 boa.iloc[:-1],                                      # falta uma janela
                 pd.concat([boa, boa.iloc[:1]])):                    # id duplicado
        with pytest.raises(ValueError):
            pl.validar_submissao(ruim, ids)

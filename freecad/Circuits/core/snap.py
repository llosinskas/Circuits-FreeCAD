"""Quais linhas podem valer num snap: contas de distância em bloco, com o numpy.

O snap do Draft percorre, a cada movimento do mouse, todas as arestas dos últimos objetos por
onde o cursor passou. Aqui se escolhem antes as que passam perto do cursor.

As linhas são vetores (n, 6): x1, y1, z1, x2, y2, z2 [mm].
"""
import numpy as np


def _distancia_da_reta(origem, direcao, ponto):
    """Distância do ponto às retas infinitas que passam em ``origem`` (n, 3) com ``direcao`` (n, 3)."""
    comprimento = np.linalg.norm(direcao, axis=1)
    unitaria = direcao / np.where(comprimento > 1e-9, comprimento, 1.0)[:, None]
    ate = np.asarray(ponto, float) - origem
    return np.linalg.norm(ate - (ate * unitaria).sum(axis=1)[:, None] * unitaria, axis=1)


def retas_perto(linhas, ponto, raio):
    """Linhas cujo prolongamento passa a até ``raio`` do ponto (vetor de verdadeiro ou falso)."""
    return _distancia_da_reta(linhas[:, :3], linhas[:, 3:] - linhas[:, :3], ponto) <= raio


def paralelas_perto(linhas, origem, ponto, raio):
    """Linhas cuja paralela por ``origem`` (a última ponta desenhada) passa a até ``raio`` do ponto."""
    direcao = linhas[:, 3:] - linhas[:, :3]
    return _distancia_da_reta(np.broadcast_to(np.asarray(origem, float), direcao.shape), direcao, ponto) <= raio


def segmentos_perto(linhas, ponto, raio):
    """Linhas que passam, elas mesmas (sem prolongar), a até ``raio`` do ponto."""
    a, d = linhas[:, :3], linhas[:, 3:] - linhas[:, :3]
    p = np.asarray(ponto, float)
    quadrado = (d * d).sum(axis=1)
    t = np.clip(((p - a) * d).sum(axis=1) / np.where(quadrado > 1e-12, quadrado, 1.0), 0.0, 1.0)
    return np.linalg.norm(a + t[:, None] * d - p, axis=1) <= raio

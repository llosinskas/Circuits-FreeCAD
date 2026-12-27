"""Aviso de que um comando da bancada está rodando.

Criar objetos processa os eventos da interface, e os temporizadores das atualizações automáticas
disparam no meio do comando. ``commands._base.padronizar`` abre o aviso em todo botão, e quem
atualiza sozinho (``UI.observador_verticais``) espera ele fechar.
"""
import contextlib

_abertos = [0]


@contextlib.contextmanager
def comando():
    _abertos[0] += 1
    try:
        yield
    finally:
        _abertos[0] -= 1


def rodando():
    return _abertos[0] > 0

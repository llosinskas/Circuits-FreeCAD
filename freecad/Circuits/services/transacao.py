"""Transação do Desfazer que aproveita a do comando, quando já há uma aberta."""
import contextlib

import FreeCAD as App


def _ha_uma_aberta():
    return isinstance(App.getActiveTransaction(), tuple)


@contextlib.contextmanager
def transacao(doc, nome):
    """Faz do bloco um passo do Desfazer, ou parte do passo do comando que o chamou.

    Abrir uma transação dentro de outra fecha a de fora no FreeCAD (1.0 a 26.3): o Desfazer se parte em
    dois, e o que o comando muda depois disso não pode ser desfeito.
    """
    if _ha_uma_aberta():
        yield
        return
    doc.openTransaction(nome)
    try:
        yield
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()


def fechar_solta(doc):
    """Fecha o passo "Delete" que o FreeCAD abre sozinho, e não fecha, quando se apaga fora de uma transação um
    objeto que está no Desfazer. No 26.3, os comandos seguintes entram nele, e um Ctrl+Z desfaz todos.

    O ``commitTransaction`` do documento não o fecha no 26.3; o da aplicação, sim.
    """
    if _ha_uma_aberta() or not doc.HasPendingTransaction:
        return
    doc.commitTransaction()
    if doc.HasPendingTransaction:
        App.setActiveTransaction("Delete")
        App.closeActiveTransaction()


def apagar(doc, nome):
    """Apaga um objeto fora de um comando, sem deixar transação aberta (``fechar_solta``)."""
    doc.removeObject(nome)
    fechar_solta(doc)


def desfazendo(doc):
    """Se a mudança vem do Desfazer ou do Refazer. As atualizações automáticas a ignoram: o que elas fizeram
    também está no Desfazer, e refazer prenderia o Ctrl+Z e apagaria o Refazer."""
    return getattr(doc, "Transacting", False) is True

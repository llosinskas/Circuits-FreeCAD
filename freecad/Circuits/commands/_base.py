"""Ajudantes comuns aos comandos da bancada."""
import os

import FreeCAD as App

from freecad.Circuits import ICON_PATH
from freecad.Circuits.qt import QtWidgets


def recursos(icone, menu, dica):
    """Dicionário devolvido por ``GetResources`` de um comando."""
    return {"Pixmap": os.path.join(ICON_PATH, icone), "MenuText": menu, "ToolTip": dica}


def documento_ou_aviso():
    """Documento ativo; sem documento, avisa o usuário e devolve None."""
    doc = App.activeDocument()
    if not doc:
        aviso_sem_documento()
    return doc


def aviso_sem_documento(titulo="Circuits"):
    QtWidgets.QMessageBox.information(
        None, titulo, "Abra ou crie um projeto antes (Projeto > Novo projeto).")


def _documento_existe(doc):
    try:
        return doc is not None and doc.Name in App.listDocuments()
    except Exception:
        return False


def padronizar(comando, documento=True, transacao=True):
    """Dá a um comando o comportamento padrão da bancada e o devolve (para ``Gui.addCommand``).

    - ``documento``: o botão só fica ativo com um documento aberto (``IsActive``); sem ele, um aviso.
    - ``transacao``: tudo o que o comando muda no documento vira uma entrada só do Desfazer (Ctrl+Z),
      com o nome do botão. Não use em comandos que já abrem a própria transação (o FreeCAD fecha a
      de fora ao abrir outra) nem nos que começam uma inserção com o mouse (que continua depois).
    - erro: o que foi feito pela metade é desfeito, e uma janela mostra a mensagem (o detalhe vai
      para o console), em vez de o erro aparecer só no console.
    """
    executar = comando.Activated
    try:
        titulo = comando.GetResources().get("MenuText") or type(comando).__name__
    except Exception:
        titulo = type(comando).__name__

    def Activated(*args):
        doc = App.ActiveDocument
        if documento and doc is None:
            aviso_sem_documento(titulo)
            return None
        abriu = bool(transacao and doc is not None and not doc.HasPendingTransaction)
        if abriu:
            doc.openTransaction(titulo)
        try:
            resultado = executar(*args)
        except Exception as erro:  # noqa: BLE001 - todo erro do comando vira aviso ao usuário
            import traceback
            if abriu and _documento_existe(doc) and doc.HasPendingTransaction:
                doc.abortTransaction()
            App.Console.PrintError(f"Circuits: {titulo}: {erro}\n{traceback.format_exc()}")
            QtWidgets.QMessageBox.critical(
                None, titulo, f"O comando não terminou:\n\n{erro}\n\nO que tinha sido feito foi desfeito. "
                "Detalhes em Ver > Painéis > Visualização de relatório.")
            return None
        if abriu and _documento_existe(doc) and doc.HasPendingTransaction:
            doc.commitTransaction()
        return resultado

    comando.Activated = Activated
    if documento:
        comando.IsActive = lambda: App.ActiveDocument is not None
    elif not hasattr(comando, "IsActive"):
        comando.IsActive = lambda: True
    return comando

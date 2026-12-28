"""Ajudantes comuns aos comandos da bancada."""
import os

import FreeCAD as App

from freecad.Circuits import ICON_PATH
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.services import andamento
from freecad.Circuits.services.transacao import fechar_solta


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


_MENSAGENS = {"contagem": 0}


def _passos_de_desfazer(doc):
    try:
        return int(doc.UndoCount) if _documento_existe(doc) else 0
    except Exception:
        return 0  # quantas mensagens os ajudantes já deram (para o "concluído" automático)


def padronizar(comando, documento=True, transacao=True):
    """Dá a um comando o comportamento padrão da bancada e o devolve (para ``Gui.addCommand``).

    - ``documento``: o botão só fica ativo com um documento aberto (``IsActive``); sem ele, um aviso.
    - ``transacao``: tudo o que o comando muda no documento vira uma entrada só do Desfazer (Ctrl+Z),
      com o nome do botão. Não use em comandos que já abrem a própria transação (o FreeCAD fecha a
      de fora ao abrir outra) nem nos que começam uma inserção com o mouse (que continua depois).
    - erro: o que foi feito pela metade é desfeito, e uma janela mostra a mensagem (o detalhe vai
      para o console), em vez de o erro aparecer só no console.
    - resultado: um comando com transação que mudou o documento (o Desfazer ganhou um passo) e não
      deu mensagem nenhuma ganha "<botão>: concluído." na barra de status (``concluido``).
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
        if doc is not None:
            fechar_solta(doc)
        abriu = bool(transacao and doc is not None and not doc.HasPendingTransaction)
        mensagens_antes = _MENSAGENS["contagem"]
        desfazer_antes = _passos_de_desfazer(doc)
        if abriu:
            doc.openTransaction(titulo)
        try:
            with andamento.comando():  # as atualizações automáticas esperam o fim do comando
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
        pendente = bool(abriu and _documento_existe(doc) and doc.HasPendingTransaction)
        if pendente:
            doc.commitTransaction()
        # com o Desfazer cheio (20 passos), a contagem não aumenta: vale também a transação com mudanças
        mudou = pendente or _passos_de_desfazer(doc) > desfazer_antes  # cancelado no formulário: nada mudou, nada a dizer
        if abriu and mudou and _MENSAGENS["contagem"] == mensagens_antes:
            concluido(titulo, "concluído.")
        return resultado

    comando.Activated = Activated
    if documento:
        comando.IsActive = lambda: App.ActiveDocument is not None
    elif not hasattr(comando, "IsActive"):
        comando.IsActive = lambda: True
    return comando


# --- Mensagens padronizadas ---------------------------------------------------------------------
# Todas usam como título o nome do botão (MenuText), nunca "Aviso", "Erro" ou "Sucesso".
DURACAO_STATUS_MS = 10000


def _barra_de_status(texto):
    try:
        import FreeCADGui as Gui
        Gui.getMainWindow().statusBar().showMessage(texto, DURACAO_STATUS_MS)
    except Exception:
        pass


def concluido(titulo, texto, janela=False):
    """Resultado de um comando: na barra de status e no console (relatório).

    Com ``janela``, também numa janela, para resumos que o usuário precisa ler (várias linhas,
    caminho de arquivo, próximo passo); os comandos de uso repetido ficam só na barra de status.
    """
    _MENSAGENS["contagem"] += 1
    texto = str(texto).rstrip()
    App.Console.PrintMessage(f"{titulo}: {texto}\n")
    _barra_de_status(f"{titulo}: {texto.splitlines()[0] if texto else ''}")
    if janela:
        QtWidgets.QMessageBox.information(None, titulo, texto)


def pedir_selecao(titulo, o_que, dica=""):
    """Falta seleção: sempre "Selecione <o que> e clique de novo em <botão>." e, se houver, a dica."""
    _MENSAGENS["contagem"] += 1
    texto = f"Selecione {o_que} e clique de novo em {titulo}."
    if dica:
        texto += f"\n\n{dica}"
    App.Console.PrintMessage(f"{titulo}: {texto}\n")
    QtWidgets.QMessageBox.information(None, titulo, texto)


def avisar(titulo, texto):
    """Não deu para fazer: falta um dado ou um passo anterior (diga qual e o que fazer)."""
    _MENSAGENS["contagem"] += 1
    texto = str(texto).rstrip()
    App.Console.PrintWarning(f"{titulo}: {texto}\n")
    QtWidgets.QMessageBox.warning(None, titulo, texto)


def falhou(titulo, texto):
    """Erro tratado pelo próprio comando (arquivo que não abre, exportação que falhou)."""
    _MENSAGENS["contagem"] += 1
    texto = str(texto).rstrip()
    App.Console.PrintError(f"{titulo}: {texto}\n")
    QtWidgets.QMessageBox.critical(None, titulo, texto)


def perguntar(titulo, texto, padrao_sim=True):
    """Pergunta Sim/Não; devolve True no Sim."""
    _MENSAGENS["contagem"] += 1
    botoes = QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
    padrao = QtWidgets.QMessageBox.Yes if padrao_sim else QtWidgets.QMessageBox.No
    return QtWidgets.QMessageBox.question(None, titulo, texto, botoes, padrao) == QtWidgets.QMessageBox.Yes

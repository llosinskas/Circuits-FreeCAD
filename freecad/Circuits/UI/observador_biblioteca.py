"""Links da biblioteca religados ao abrir o projeto.

Quando um arquivo da biblioteca muda de pasta (a biblioteca passou a ter pastas por
categoria, ``Componentes/Eletrica/Tomadas``...), os componentes inseridos como link nos
projetos antigos ficam sem o objeto. Depois de um documento ser aberto (o FreeCAD não
avisa o fim da abertura aos observadores em Python: o documento criado ou ativado é
conferido ``ESPERA_MS`` depois, de novo enquanto ainda houver objeto sendo restaurado), se
algum componente aponta para um arquivo que não existe mais (``componente_biblioteca``),
``services.biblioteca.reparar_links`` o religa ao arquivo de mesmo nome na biblioteca.
Cada documento é conferido uma vez. Salve o projeto para gravar o caminho novo.

Desligue pela preferência booleana ``RepararLinksBiblioteca`` em ``BaseApp/Preferences/Mod/Circuits``.
"""
import FreeCAD as App

from freecad.Circuits.qt import QtCore
from freecad.Circuits.services import biblioteca

PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"
PREFERENCIA = "RepararLinksBiblioteca"
ESPERA_MS = 800
TENTATIVAS = 15

_observador = None


def ligado():
    try:
        return App.ParamGet(PREFERENCIAS).GetBool(PREFERENCIA, True)
    except Exception:
        return True


def reparar(nome):
    try:
        doc = App.getDocument(nome)
    except Exception:
        return [], []
    if not biblioteca.componentes_quebrados(doc):
        return [], []
    try:
        religados, faltando = biblioteca.reparar_links(doc)
    except Exception as erro:
        App.Console.PrintWarning(f"Circuits: links da biblioteca não religados: {erro}\n")
        return [], []
    if religados:
        App.Console.PrintMessage(f"Circuits: {len(religados)} componente(s) da biblioteca religado(s) ao arquivo "
                                 f"na pasta nova ({', '.join(religados[:5])}). Salve o projeto.\n")
    if faltando:
        App.Console.PrintWarning("Circuits: arquivos da biblioteca não encontrados: " + ", ".join(faltando) + "\n")
    return religados, faltando


def completar(nome):
    """Corpo 3D dos componentes inseridos antes, cujo arquivo da biblioteca só tem o símbolo."""
    try:
        feitos = biblioteca.completar_corpos(App.getDocument(nome))
    except Exception as erro:
        App.Console.PrintWarning(f"Circuits: corpo 3D da biblioteca não desenhado: {erro}\n")
        return []
    if feitos:
        App.Console.PrintMessage(f"Circuits: corpo 3D desenhado em {len(feitos)} componente(s) da biblioteca salvos só "
                                 "com o símbolo. Salve o projeto.\n")
    return feitos


def _restaurando(doc):
    try:
        return any("Restore" in obj.State for obj in doc.Objects)
    except Exception:
        return False


class ObservadorBiblioteca:
    def __init__(self):
        self.conferidos = set()

    def _agendar(self, doc, tentativa=0):
        if not ligado():
            return
        nome = doc.Name
        if nome in self.conferidos:
            return
        QtCore.QTimer.singleShot(ESPERA_MS, lambda: self.conferir(nome, tentativa))

    def conferir(self, nome, tentativa=0):
        if nome in self.conferidos:
            return
        try:
            doc = App.getDocument(nome)
        except Exception:
            return
        if _restaurando(doc) and tentativa < TENTATIVAS:
            QtCore.QTimer.singleShot(ESPERA_MS, lambda: self.conferir(nome, tentativa + 1))
            return
        self.conferidos.add(nome)
        reparar(nome)
        completar(nome)

    def slotCreatedDocument(self, doc):
        self._agendar(doc)

    def slotActivateDocument(self, doc):
        self._agendar(doc)

    def slotDeletedDocument(self, doc):
        self.conferidos.discard(doc.Name)


def instalar():
    """Liga o observador uma vez por sessão do FreeCAD."""
    global _observador
    if _observador is None:
        _observador = ObservadorBiblioteca()
        App.addDocumentObserver(_observador)
    return _observador

"""Quadro paramétrico: ao mudar uma propriedade ``Quadro...`` do símbolo ou uma célula da planilha do quadro (ou
dos circuitos dele), o outro lado, o quadro 3D, o detalhe e a folha dele se refazem
(``services.quadro_parametrico.atualizar``).

Desligue pela preferência booleana ``QuadrosParametricos`` em ``BaseApp/Preferences/Mod/Circuits``.
"""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.qt import QtCore
from freecad.Circuits.services import andamento, quadro_parametrico

PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"
PREFERENCIA = "QuadrosParametricos"
ESPERA_MS = 600
LUGAR = {"Placement", "Altura3D", "CotaPiso"}
_observador = None


def ligado():
    try:
        return App.ParamGet(PREFERENCIAS).GetBool(PREFERENCIA, True)
    except Exception:
        return True


class ObservadorQuadros:
    def __init__(self):
        self.pendentes = {}  # documento -> {"simbolos", "quadros", "movidos", "novos", "desfazendo"}
        self.temporizador = QtCore.QTimer()
        self.temporizador.setSingleShot(True)
        self.temporizador.timeout.connect(self.atualizar)

    def _de(self, doc):
        return self.pendentes.setdefault(doc.Name, {"simbolos": set(), "quadros": set(), "movidos": set(), "novos": set(),
                                                    "desfazendo": False})

    def slotChangedObject(self, obj, prop):  # noqa: N802
        servico = quadro_parametrico
        do_simbolo = prop in servico.PROPRIEDADES or prop in LUGAR
        if not (do_simbolo or prop in ("cells", "DetalheQuadro")) or servico.ATUALIZANDO or not ligado():
            return
        try:
            # a planilha avisa das células ao abrir o arquivo, já sem "Restore" no estado dela
            if "Restore" in obj.State or getattr(obj.Document, "Restoring", False):
                return
            if do_simbolo:
                if not servico.eh_simbolo(obj):
                    return
                self._de(obj.Document)["simbolos" if prop in servico.PROPRIEDADES else "movidos"].add(obj.Name)
            else:
                quadro = servico.quadro_da_folha(obj)
                if not quadro:
                    return
                self._de(obj.Document)["quadros"].add(quadro)
        except Exception:
            return  # objeto sendo criado ou apagado
        self.temporizador.start(ESPERA_MS)

    def addSelection(self, doc, obj, sub="", ponto=None):  # noqa: N802
        """Quadro de um projeto antigo: ganha as propriedades quando é selecionado."""
        if not ligado():
            return
        try:
            documento = App.getDocument(doc)
            simbolo = documento.getObject(obj)
            if simbolo is None or not quadro_parametrico.sem_propriedades(simbolo):
                return
        except Exception:
            return
        self._de(documento)["novos"].add(obj)
        self.temporizador.start(0)

    def slotUndoDocument(self, doc):  # noqa: N802
        if doc.Name in self.pendentes:
            self.pendentes[doc.Name]["desfazendo"] = True

    slotRedoDocument = slotUndoDocument  # noqa: N815

    def slotDeletedDocument(self, doc):  # noqa: N802
        self.pendentes.pop(doc.Name, None)

    def atualizar(self):
        if andamento.rodando() or quadro_parametrico.ATUALIZANDO:  # no meio de um comando: espera ele terminar
            self.temporizador.start(ESPERA_MS)
            return
        pendentes, self.pendentes = self.pendentes, {}
        for nome, p in pendentes.items():
            try:
                doc = App.getDocument(nome)
                for movido in p["movidos"]:
                    simbolo = doc.getObject(movido)
                    if simbolo is not None:
                        quadro_parametrico.reposicionar(doc, simbolo)
                for novo in p["novos"]:
                    simbolo = doc.getObject(novo)
                    if simbolo is not None:
                        quadro_parametrico.sincronizar(simbolo)
                if p["simbolos"] or p["quadros"]:
                    quadro_parametrico.atualizar(doc, p["simbolos"], p["quadros"], p["desfazendo"])
            except Exception as erro:
                App.Console.PrintWarning(f"Circuits: quadro não atualizado: {erro}\n")


def instalar():
    """Liga o observador uma vez por sessão do FreeCAD."""
    global _observador
    if _observador is None:
        _observador = ObservadorQuadros()
        App.addDocumentObserver(_observador)
        Gui.Selection.addObserver(_observador)
    return _observador

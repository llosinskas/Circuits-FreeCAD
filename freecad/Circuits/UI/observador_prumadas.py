"""Símbolos das prumadas e das subidas verticais acompanham o objeto.

Ao mover ou girar um objeto ``Prumada`` ou ``SubidaVertical`` (``Placement``), os símbolos em planta
de cada pavimento são refeitos (``services.prumadas.desenhar_2d``, ``services.subidas.desenhar_2d``)
um segundo depois da última mudança; na subida, também ao mudar as entradas no painel de propriedades. Durante a inserção com o mouse nada é refeito: o comando desenha ao fixar.

Desligue pela preferência booleana ``AtualizarPrumadas`` em ``BaseApp/Preferences/Mod/Circuits``.
"""
import time

import FreeCAD as App

from freecad.Circuits.qt import QtCore
from freecad.Circuits.services import andamento, prumadas, subidas
from freecad.Circuits.services.transacao import desfazendo, transacao

PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"
PREFERENCIA = "AtualizarPrumadas"
PROPRIEDADES = {"Placement"}
PROPRIEDADES_SUBIDA = {"Placement", "Tipo", "PavimentoOrigem", "PavimentoDestino", "AlturaSaida", "AlturaChegada",
                       "DiametroEletroduto", "Quantidade", "TipoEletrocalha", "LarguraEletrocalha", "AbaEletrocalha",
                       "Corrente"}


def _modulo(obj):
    """O serviço que redesenha o objeto, ou None."""
    if prumadas.eh_prumada(obj):
        return prumadas
    if subidas.eh_subida(obj):
        return subidas
    return None
ESPERA_MS = 1000

_observador = None


def ligado():
    try:
        return App.ParamGet(PREFERENCIAS).GetBool(PREFERENCIA, True)
    except Exception:
        return True


def _sendo_inserido(obj):
    try:
        from freecad.Circuits.UI.dialogs.ComponentInserter import ComponentInsertionMode
        modo = ComponentInsertionMode._active_instance
        return modo is not None and getattr(modo, "obj", None) is obj and getattr(modo, "is_active", True)
    except Exception:
        return False


class ObservadorPrumadas:
    """Agenda o redesenho dos símbolos das prumadas e das subidas movidas, giradas ou editadas."""

    def __init__(self):
        self.pendentes = {}  # (documento, objeto) -> instante da mudança
        self.temporizador = QtCore.QTimer()
        self.temporizador.setSingleShot(True)
        self.temporizador.timeout.connect(self.atualizar)

    def slotChangedObject(self, obj, prop):
        if prop not in PROPRIEDADES_SUBIDA or not ligado():
            return
        try:
            modulo = _modulo(obj)
            if modulo is None or "Restore" in obj.State or desfazendo(obj.Document) or _sendo_inserido(obj):
                return
            if prop not in (PROPRIEDADES if modulo is prumadas else PROPRIEDADES_SUBIDA):
                return
            chave = (obj.Document.Name, obj.Name)
        except Exception:
            return
        self.pendentes[chave] = time.monotonic()
        self.temporizador.start(ESPERA_MS)

    def atualizar(self):
        if andamento.rodando():  # disparou no meio de um comando: espera ele terminar
            self.temporizador.start(ESPERA_MS)
            return
        pendentes, self.pendentes = self.pendentes, {}
        for (documento, nome), mudou_em in pendentes.items():
            try:
                doc = App.getDocument(documento)
                obj = doc.getObject(nome)
            except Exception:
                continue
            modulo = _modulo(obj) if obj is not None else None
            if modulo is None or _sendo_inserido(obj):
                continue
            if modulo.ULTIMO_DESENHO >= mudou_em:
                continue  # o comando já redesenhou depois da mudança
            try:
                with transacao(doc, "Atualizar símbolos verticais"):
                    if modulo is subidas:
                        subidas.atualizar(doc, obj)  # pasta e cota do pavimento mais baixo, e os símbolos
                    else:
                        prumadas.desenhar_2d(doc, obj)
            except Exception as erro:
                App.Console.PrintWarning(f"Circuits: símbolos das prumadas não atualizados: {erro}\n")


def instalar():
    """Liga o observador uma vez por sessão do FreeCAD."""
    global _observador
    if _observador is None:
        _observador = ObservadorPrumadas()
        App.addDocumentObserver(_observador)
    return _observador

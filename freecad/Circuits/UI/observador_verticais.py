"""Atualização automática das subidas e descidas, como no Revit.

Ao mudar a altura (``Altura3D``, ``AlturasTrechos``), os pontos ou o diâmetro de um
eletroduto, os símbolos de subida e descida, os rótulos e o 3D que já existem no
documento são refeitos sozinhos (``eletrodutos_planta.atualizar_depois_de_editar``),
um segundo depois da última mudança, para não refazer a cada passo de uma edição.

Trocar a ``Instalacao`` à mão leva os trechos à altura padrão dela e muda o tipo de linha
(teto cheia, piso pontilhada, aparente traço e ponto: ``eletrodutos_planta.aplicar_estilo``);
mudar a altura muda a instalação e o tipo de linha.

A fiação de um eletroduto movida à mão ganha a linha de chamada nova (``fiacao_planta.acompanhar``).

Desligue pela preferência booleana ``AtualizarVerticais`` em
``BaseApp/Preferences/Mod/Circuits``.
"""
import time

import FreeCAD as App

from freecad.Circuits.qt import QtCore
from freecad.Circuits.services import andamento, eletrodutos_planta, fiacao_planta, rede
from freecad.Circuits.services.transacao import desfazendo, transacao

PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"
PREFERENCIA = "AtualizarVerticais"
PROPRIEDADES = {"Altura3D", "AlturasTrechos", "Points", "Diametro", "Tipo", "Material", "Placement", "Instalacao"}
ESPERA_MS = 1000

_observador = None


def ligado():
    try:
        return App.ParamGet(PREFERENCIAS).GetBool(PREFERENCIA, True)
    except Exception:
        return True


class ObservadorVerticais:
    """Observa os eletrodutos e agenda a atualização do que depende da altura deles."""

    def __init__(self):
        self.documento = None
        self.mudou_em = 0.0
        self.instalacao = set()  # eletrodutos com a Instalacao trocada (a instalação manda na altura)
        self.fiacao = set()  # desenhos da fiação movidos ou girados
        self.outras = False  # mudou outra propriedade (altura, pontos...)
        self.antes = {}  # (documento, objeto, propriedade) -> valor antes da mudança em andamento
        self.temporizador = QtCore.QTimer()
        self.temporizador.setSingleShot(True)
        self.temporizador.timeout.connect(self.atualizar)

    def slotBeforeChangeObject(self, obj, prop):
        """Guarda o valor: ao abrir o arquivo, o Draft regrava em cada linha o Placement que ela já tem."""
        if prop not in PROPRIEDADES or eletrodutos_planta.ATUALIZANDO:
            return
        try:
            if "Restore" not in obj.State and rede.eh_eletroduto(obj):
                self.antes[obj.Document.Name, obj.Name, prop] = getattr(obj, prop)
        except Exception:
            pass

    def _ficou_igual(self, obj, prop):
        """A propriedade foi gravada com o valor que já tinha."""
        antes = self.antes.pop((obj.Document.Name, getattr(obj, "Name", ""), prop), None)
        return antes is not None and bool(antes == getattr(obj, prop))

    def _fiacao_movida(self, obj):
        """Anota o desenho da fiação que mudou de lugar; ``acompanhar`` ignora o que a bancada mesma pôs."""
        try:
            if "Restore" in obj.State or getattr(obj.Document, "Restoring", False) or desfazendo(obj.Document):
                return
            self.documento = obj.Document.Name
            self.fiacao.add(obj.Name)
        except Exception:
            return
        self.temporizador.start(ESPERA_MS)

    def slotChangedObject(self, obj, prop):
        if prop == "Placement" and not eletrodutos_planta.ATUALIZANDO and hasattr(obj, fiacao_planta.DESENHO) and ligado():
            self._fiacao_movida(obj)
            return
        if prop not in PROPRIEDADES or eletrodutos_planta.ATUALIZANDO or not ligado():
            return
        try:
            if "Restore" in obj.State or getattr(obj.Document, "Restoring", False) or desfazendo(obj.Document) \
                    or not rede.eh_eletroduto(obj) or self._ficou_igual(obj, prop):
                return
            self.documento = obj.Document.Name
            if prop == "Instalacao":
                if eletrodutos_planta.GRAVANDO_INSTALACAO:
                    return  # gravada pela bancada (marcar, altura mudada), não pelo usuário
                self.instalacao.add(obj.Name)
            else:
                self.outras = True
        except Exception:
            return
        self.mudou_em = time.monotonic()
        self.temporizador.start(ESPERA_MS)

    def atualizar(self):
        if eletrodutos_planta.ATUALIZANDO or andamento.rodando() or self._fiacao_na_mao():
            self.temporizador.start(ESPERA_MS)  # disparou no meio de um comando: espera ele terminar
            return
        self._acompanhar_fiacao()
        instalacao, outras = self.instalacao, self.outras
        self.instalacao, self.outras = set(), False
        if eletrodutos_planta.ULTIMA_ATUALIZACAO >= self.mudou_em:
            return  # o comando que mudou o eletroduto já atualizou
        try:
            doc = App.getDocument(self.documento)
        except Exception:
            return
        try:
            with transacao(doc, "Atualizar eletrodutos"):
                outras = self._seguir_instalacao(doc, instalacao) or outras
                if outras:
                    eletrodutos_planta.atualizar_depois_de_editar(doc)  # só o que já existe: símbolos, rótulos, 3D
        except Exception as erro:
            App.Console.PrintWarning(f"Circuits: subidas e descidas não atualizadas: {erro}\n")

    def _fiacao_na_mao(self):
        """A fiação segue o cursor (Ajustar fiação)."""
        if not self.fiacao:
            return False
        from freecad.Circuits.UI.dialogs.ComponentInserter import ComponentInsertionMode
        modo = ComponentInsertionMode._active_instance
        return modo is not None and getattr(getattr(modo, "obj", None), "Name", None) in self.fiacao

    def _acompanhar_fiacao(self):
        nomes, self.fiacao = self.fiacao, set()
        if not nomes:
            return
        try:
            fiacao_planta.acompanhar(App.getDocument(self.documento), nomes)
        except Exception as erro:
            App.Console.PrintWarning(f"Circuits: chamada da fiação não atualizada: {erro}\n")

    @staticmethod
    def _seguir_instalacao(doc, nomes):
        """Instalação trocada à mão: a altura vai para a da instalação. True se alguma altura mudou."""
        mudou = False
        eletrodutos_planta.ATUALIZANDO = True  # as mudanças daqui não voltam para o observador
        try:
            for nome in nomes:
                obj = doc.getObject(nome)
                if obj is None:
                    continue
                antes = rede.alturas_do_eletroduto(obj)
                eletrodutos_planta.aplicar_estilo(obj, pela_instalacao=True)
                mudou = mudou or rede.alturas_do_eletroduto(obj) != antes
        finally:
            eletrodutos_planta.ATUALIZANDO = False
        return mudou


def instalar():
    """Liga o observador uma vez por sessão do FreeCAD."""
    global _observador
    if _observador is None:
        _observador = ObservadorVerticais()
        App.addDocumentObserver(_observador)
    return _observador

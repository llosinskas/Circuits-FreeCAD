"""Ponte entre a Vista GPU e a vista 3D normal: as ferramentas do FreeCAD funcionam com o mouse na Vista GPU.

A inserção de símbolos, os comandos do Draft e do BIM e os snaps escutam o mouse da vista 3D normal. A ponte põe a
câmera dela de modo que o ponto sob o cursor da Vista GPU caia num pixel dela e lhe entrega o evento ali. Ela não
precisa estar visível: quem mostra o resultado é a placa de vídeo, com os rastreadores (linha elástica, marcador do
snap, prévia do ambiente) lidos da cena dela.
"""
import copy
import math

import FreeCAD as App
import FreeCADGui as Gui
import numpy as np
from pivy import coin

from freecad.Circuits.core import manipulacao_gpu as regras
from freecad.Circuits.qt import QtCore, QtGui, QtWidgets
from freecad.Circuits.services import cena_gpu
from freecad.Circuits.UI.dialogs.ComponentInserter import ComponentInsertionMode


def _modo_ambiente():
    from freecad.Circuits.UI.dialogs.ambientes_paredes_dialog import ModoAmbiente
    return ModoAmbiente.ativo


# --- câmera do Coin -----------------------------------------------------------------------------------
def estado(no):
    tamanho = no.heightAngle if hasattr(no, "heightAngle") else no.height
    return tuple(round(v, 3) for v in (*no.position.getValue().getValue(), *no.orientation.getValue().getValue(),
                                       tamanho.getValue()))


def por_camera(no, tamanho, alvo, camera, mm_por_px, tela=(0.0, 0.0)):
    """Põe a câmera do FreeCAD com ``alvo`` (global) no lugar ``tela`` (x, y de -1 a 1).

    Args:
        tamanho: da vista dela [px].
    """
    direita, cima, frente = camera.eixos()
    largura, altura = max(tamanho[0], 1), max(tamanho[1], 1)
    distancia = 2.0 * (camera._raio + float(np.linalg.norm(camera.centro - camera._meio))) + 1000.0
    lugar = (np.asarray(alvo, float) - frente * distancia - direita * tela[0] * mm_por_px * largura / 2.0
             - cima * tela[1] * mm_por_px * altura / 2.0)
    eixos = coin.SbMatrix(*direita, 0.0, *cima, 0.0, *(-frente), 0.0, 0.0, 0.0, 0.0, 1.0)
    no.orientation.setValue(coin.SbRotation(eixos))
    no.position.setValue(*(float(v) for v in lugar))
    no.focalDistance.setValue(distancia)
    no.nearDistance.setValue(1.0)
    no.farDistance.setValue(2.0 * distancia)
    if hasattr(no, "heightAngle"):
        no.heightAngle.setValue(2.0 * math.atan(mm_por_px * altura / 2.0 / distancia))
    else:
        no.height.setValue(mm_por_px * altura)


def ler_camera(no, camera, centro, so_giro=False):
    """Leva para ``camera`` o lugar, o giro e a escala da câmera do FreeCAD; False se a escala não vale."""
    giro = no.orientation.getValue()
    direita, frente = (np.array(giro.multVec(coin.SbVec3f(*eixo)).getValue()) for eixo in ((1, 0, 0), (0, 0, -1)))
    distancia = no.focalDistance.getValue()
    altura = (2.0 * distancia * math.tan(no.heightAngle.getValue() / 2.0) if hasattr(no, "heightAngle")
              else no.height.getValue())
    if altura <= 0:
        return False
    camera.orientar(direita, frente)
    if not so_giro:
        camera.altura = float(altura)
        camera.olhar_para(np.array(no.position.getValue().getValue()) + frente * distancia - np.asarray(centro))
    return True


class Ponte:
    def __init__(self, nome_doc):
        self.nome_doc = nome_doc
        self._posta = None  # a câmera que a ponte deixou na vista normal
        self.entregando = False  # o evento que a vista normal está recebendo é da ponte

    def vista(self):
        """A vista 3D normal que as ferramentas usam, ou None."""
        try:
            documento = Gui.getDocument(self.nome_doc)
        except NameError:
            return None  # sendo fechado
        ativa = documento.ActiveView
        if ativa is not None and "View3DInventor" in str(type(ativa)):
            return ativa
        vistas = documento.mdiViewsOfType("Gui::View3DInventor")
        return vistas[0] if vistas else None

    def area(self):
        """Onde a vista normal recebe o mouse, ou None."""
        vista = self.vista()
        return self._area(vista) if vista is not None else None

    def _area(self, vista):
        """Onde a vista normal recebe o mouse."""
        self._quadro = vista.graphicsView()  # guardado: sem ele o PySide dá a área por apagada
        return self._quadro.viewport()

    def ferramenta(self):
        """Há uma ferramenta esperando o mouse neste documento?"""
        if App.ActiveDocument is None or App.ActiveDocument.Name != self.nome_doc:
            return False
        modo = ComponentInsertionMode._active_instance
        if modo is not None and modo.is_active:
            return True
        if getattr(App, "activeDraftCommand", None) is not None or _modo_ambiente() is not None:
            return True
        return getattr(getattr(Gui, "Snapper", None), "callbackClick", None) is not None

    def _quadro_e_aba(self, area):
        vista = self.vista()
        if vista is None:
            return None, None
        quadro = vista.graphicsView()
        return quadro, next((a for a in area.subWindowList() if a.isAncestorOf(quadro)), None)

    def e_a_vista(self, aba, area):
        """``aba`` é a da vista normal deste documento?"""
        return aba is not None and self._quadro_e_aba(area)[1] == aba

    def mostrar_vista(self, area):
        """Traz a vista normal para a frente (o ``setActiveWindow`` do 1.0 acha que ela já está)."""
        _quadro, aba = self._quadro_e_aba(area)
        if aba is not None:
            area.setActiveSubWindow(aba)

    # --- câmera ---------------------------------------------------------------------------------
    def _por_camera(self, vista, ponto, camera, mm_por_px, tela=(0.0, 0.0)):
        area = self._area(vista)
        no = vista.getCameraNode()
        por_camera(no, (area.width(), area.height()), ponto, camera, mm_por_px, tela)
        self._posta = estado(no)

    def sincronizar(self, camera, centro):
        """A vista normal passa a olhar para o mesmo lugar; o plano de trabalho automático do Draft a segue."""
        vista = self.vista()
        if vista is not None:
            altura = max(self._area(vista).height(), 1)
            self._por_camera(vista, camera.centro + np.asarray(centro), camera, camera.altura / altura)

    def adotar(self, camera, centro, so_giro=False):
        """Leva para ``camera`` a vista escolhida pelos comandos do FreeCAD (Topo, Ver tudo...).

        Returns:
            False se a vista normal não mudou desde a última vez.
        """
        vista = self.vista()
        if vista is None:
            return False
        no = vista.getCameraNode()
        if estado(no) == self._posta:
            return False
        self._posta = estado(no)
        return ler_camera(no, camera, centro, so_giro)

    # --- eventos ----------------------------------------------------------------------------------
    @staticmethod
    def _plano():
        """Cota em que a ferramenta trabalha em planta, ou None (o Draft usa o plano de trabalho)."""
        modo = ComponentInsertionMode._active_instance
        if modo is not None and modo.is_active:
            return modo.obj.Placement.Base.z if hasattr(modo.obj, "Placement") else 0.0
        modo = _modo_ambiente()
        return modo.z if modo is not None else None

    def mouse(self, evento, x, y, tamanho, camera, centro):
        """Entrega à vista normal um evento da Vista GPU.

        Args:
            x, y: cursor [px do Qt] numa janela do ``tamanho`` dado.
            centro: centro da cena, que as posições da ``camera`` não têm.
        """
        vista = self.vista()
        if vista is None:
            return
        largura, altura = max(tamanho[0], 1), max(tamanho[1], 1)
        na_tela = (2.0 * x / largura - 1.0, 1.0 - 2.0 * y / altura, largura / altura)
        ponto, cota = None, self._plano()
        if cota is not None:  # estas leem só o X e o Y: vistas de cima, eles valem também com a cena inclinada
            ponto = regras.ponto_no_plano(camera, *na_tela, cota - centro[2])
        usada = camera
        if ponto is None:
            ponto = regras.raio(camera, *na_tela)
        else:
            usada = copy.copy(camera)
            usada.inclinacao, usada.torcao = 90.0, 0.0
        area = self._area(vista)
        px, py = regras.lugar_na_vista(x, y, (area.width(), area.height()))
        tela = (2.0 * px / max(area.width(), 1) - 1.0, 2.0 * (area.height() - 1 - py) / max(area.height(), 1) - 1.0)
        self._por_camera(vista, ponto + np.asarray(centro), usada, camera.altura / altura, tela)
        lugar = QtCore.QPoint(px, py)
        self.entregando = True
        try:
            QtWidgets.QApplication.sendEvent(area, QtGui.QMouseEvent(
                evento.type(), QtCore.QPointF(lugar), QtCore.QPointF(area.mapToGlobal(lugar)), evento.button(),
                evento.buttons(), evento.modifiers()))
        finally:
            self.entregando = False

    def tecla(self, evento):
        vista = self.vista()
        if vista is not None:
            QtWidgets.QApplication.sendEvent(self._area(vista), QtGui.QKeyEvent(
                evento.type(), evento.key(), evento.modifiers(), evento.text()))

    # --- o que a ferramenta mostra ------------------------------------------------------------------
    def snap(self):
        """(tipo, ponto global) em que a ferramenta prendeu, ou None."""
        modo = ComponentInsertionMode._active_instance
        if modo is not None and modo.is_active:
            preso = modo._ultimo_snap if not modo.trava else None
            if not preso or not preso["tipo"] or modo.obj is None:
                return None
            return preso["tipo"], (*preso["ponto"], modo.obj.Placement.Base.z)
        snapper = getattr(Gui, "Snapper", None)
        marca = getattr(snapper, "tracker", None)
        if not marca or not marca.Visible or not marca.coords.point.getNum():
            return None
        return snapper.cursorMode, tuple(float(v) for v in marca.coords.point[0].getValue())

    def desenhos(self, camera, mm_por_px, preso=None):
        """Os rastreadores da vista normal e o marcador de onde a ferramenta prendeu (``preso``, de ``snap``)."""
        vista = self.vista()
        if vista is None:
            return []
        grades = getattr(getattr(Gui, "Snapper", None), "trackers", [[], []])[1]
        saida, marcas = cena_gpu.rastreadores(vista.getSceneGraph(), [g.switch for g in grades if g is not None])
        tipos = {ponto: None for ponto in marcas}
        if preso:
            tipos[preso[1]] = preso[0]
        linhas = [linha for ponto, tipo in tipos.items() for linha in regras.marcador(ponto, camera, mm_por_px, tipo)]
        return saida + [{"linhas": linhas, "cor": regras.COR_SNAP, "largura": 2.0}]

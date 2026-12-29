"""Navegação do FreeCAD na Vista GPU: uma vista 3D dele, vazia, do tamanho da aba.

Os eventos do mouse vão para ela, que gira, move e aproxima com o estilo de navegação e as preferências do usuário;
a câmera que resulta vale para a cena desenhada pela placa de vídeo. Como ela não tem objetos, isso não pesa. O cubo
de navegação também é o dela: um quadro no canto da aba deixa ver só esse pedaço da vista.
"""
import FreeCAD as App
import FreeCADGui as Gui
from pivy import coin

from freecad.Circuits.core import manipulacao_gpu as regras
from freecad.Circuits.qt import QtCore, QtGui, QtWidgets
from freecad.Circuits.UI import ponte_gpu

# estilos em que arrastar só com o botão esquerdo já gira a vista
ESQUERDO_GIRA = ("Gui::InventorNavigationStyle", "Gui::GestureNavigationStyle", "Gui::OpenSCADNavigationStyle")
LADO_DO_CUBO_PX = 132  # o padrão do FreeCAD
ALVO_PX = 6  # tamanho do alvo invisível do giro
# O FreeCAD solta o objeto Python do visor ao destruir a vista, sem a trava do Python; se fosse a última referência, o
# 1.1 (Python 3.14) caía. Guardado aqui, ele nunca é o último. São poucos bytes por aba aberta.
_visores = []


class _Bloco:
    """Caixa que não aparece: a navegação a encontra sob o cursor ou no enquadramento, como a um objeto."""

    def __init__(self, raiz, clicavel):
        self._ligado, corpo = coin.SoSwitch(), coin.SoSeparator()
        estilo, escolha = coin.SoDrawStyle(), coin.SoPickStyle()
        estilo.style = coin.SoDrawStyle.INVISIBLE
        escolha.style = coin.SoPickStyle.SHAPE if clicavel else coin.SoPickStyle.UNPICKABLE
        self._lugar, self._cubo = coin.SoTranslation(), coin.SoCube()
        for no in (estilo, escolha, self._lugar, self._cubo):
            corpo.addChild(no)
        self._ligado.addChild(corpo)
        self._ligado.whichChild = coin.SO_SWITCH_NONE
        raiz.addChild(self._ligado)

    def por(self, centro=None, lados=(1.0, 1.0, 1.0)):
        """Põe a caixa no lugar; sem ``centro``, tira."""
        self._ligado.whichChild = coin.SO_SWITCH_NONE if centro is None else coin.SO_SWITCH_ALL
        if centro is not None:
            self._lugar.translation = coin.SbVec3f(*(float(v) for v in centro))
            self._cubo.width, self._cubo.height, self._cubo.depth = (max(float(v), 0.1) for v in lados)


class Navegacao:
    def __init__(self, canvas, area, fundo):
        """Args:
            canvas: onde a cena aparece; o cubo fica por cima dele.
            area: ``QMdiArea`` do FreeCAD, onde toda vista nova nasce.
            fundo: (r, g, b) de 0 a 1.
        """
        self.canvas = canvas
        self._posta = None  # estado da câmera que já é o da cena
        self.quadro = QtWidgets.QWidget(canvas)
        self.quadro.setAttribute(QtCore.Qt.WA_NoMousePropagation, True)  # o que ela não usa não volta para o canvas
        self.entregando = False  # as teclas voltam: quem as mandou precisa ignorá-las
        self.quadro.hide()
        anterior = area.activeSubWindow()
        area.setUpdatesEnabled(False)
        try:
            self.vista = Gui.createViewer(1, "Navegação da Vista GPU")
            self._visor = self.vista.graphicsView()  # guardado: sem ele o PySide dá a área por apagada
            aba = next(a for a in area.subWindowList() if a.isAncestorOf(self._visor))
            self.janela = aba.widget()
            self.janela.setParent(self.quadro)
            self.janela.setWindowFlags(QtCore.Qt.Widget)
            area.removeSubWindow(aba)
            self._vazia = QtWidgets.QWidget()  # nunca mostrado: solta, a aba vazia vira uma janela por cima de tudo
            aba.setParent(self._vazia)
            aba.deleteLater()
            if anterior is not None:
                area.setActiveSubWindow(anterior)
        finally:
            area.setUpdatesEnabled(True)
        self.vista.setCameraType("Orthographic")
        self.vista.setCornerCrossVisible(False)
        visor = self.vista.getViewer()
        _visores.append(visor)
        visor.setGradientBackground("NONE")
        visor.setBackgroundColor(*fundo[:3])
        raiz = self.vista.getSceneGraph()
        self._modelo, self._alvo = _Bloco(raiz, clicavel=False), _Bloco(raiz, clicavel=True)
        self._visor.setFocusPolicy(QtCore.Qt.NoFocus)
        self.area.setFocusPolicy(QtCore.Qt.NoFocus)
        self.janela.show()

    @property
    def area(self):
        """Onde a vista recebe o mouse."""
        return self._visor.viewport()

    def esquerdo_livre(self):
        """Se arrastar com o botão esquerdo não faz nada no estilo de navegação do usuário."""
        return self.vista.getNavigationType() not in ESQUERDO_GIRA

    def arrumar(self):
        """Deixa a vista do tamanho da aba e o quadro no canto em que o usuário quer o cubo."""
        largura, altura = self.canvas.width(), self.canvas.height()
        cubo = App.ParamGet("User parameter:BaseApp/Preferences/NaviCube")
        x, y, w, h = regras.lugar_do_cubo(cubo.GetInt("CornerNaviCube", 1), cubo.GetInt("CubeSize", LADO_DO_CUBO_PX),
                                          largura, altura)
        if self.quadro.geometry() != QtCore.QRect(x, y, w, h):
            self.quadro.setGeometry(x, y, w, h)
        if self.janela.geometry() != QtCore.QRect(-x, -y, largura, altura):
            self.janela.setGeometry(-x, -y, largura, altura)
        # escondido, o quadro continua no canto: sem ele, a vista não teria o tamanho da aba
        ver = App.ParamGet("User parameter:BaseApp/Preferences/View").GetBool("ShowNaviCube", True)
        if self.quadro.isHidden():
            self.quadro.show()
        if ver != self.quadro.mask().isEmpty():
            if ver:
                self.quadro.clearMask()
            else:
                self.quadro.setMask(QtGui.QRegion(0, 0, 1, 1))

    def limites(self, minimo, maximo):
        """Tamanho do modelo (global): é o que os comandos do cubo enquadram."""
        self._modelo.por([(a + b) / 2.0 for a, b in zip(minimo, maximo)], [b - a for a, b in zip(minimo, maximo)])

    def por(self, camera, centro, ponto=None):
        """A vista passa a olhar para o mesmo lugar que a cena.

        Args:
            ponto: o que está sob o cursor (global), que a navegação usa se a preferência for girar ali.
        """
        ponte_gpu.por_camera(self.vista.getCameraNode(), (self.area.width(), self.area.height()),
                             camera.centro + centro, camera, camera.altura / max(self.area.height(), 1))
        self._alvo.por(ponto, [ALVO_PX * camera.altura / max(self.area.height(), 1)] * 3)
        self._posta = ponte_gpu.estado(self.vista.getCameraNode())

    def ler(self, camera, centro):
        """Leva para ``camera`` o que a navegação mudou; devolve False se nada mudou."""
        no = self.vista.getCameraNode()
        if ponte_gpu.estado(no) == self._posta:
            return False
        self._posta = ponte_gpu.estado(no)
        return ponte_gpu.ler_camera(no, camera, centro)

    def _entregar(self, evento, alvo=None):
        self.entregando = True
        try:
            QtWidgets.QApplication.sendEvent(alvo or self.area, evento)
        finally:
            self.entregando = False

    def mouse(self, evento, x, y):
        """Entrega um evento do mouse da aba."""
        lugar = QtCore.QPointF(x, y)
        self._entregar(QtGui.QMouseEvent(
            evento.type(), lugar, QtCore.QPointF(self.area.mapToGlobal(lugar.toPoint())), evento.button(),
            evento.buttons(), evento.modifiers()))

    def roda(self, evento):
        self._entregar(QtGui.QWheelEvent(
            evento.position(), evento.globalPosition(), evento.pixelDelta(), evento.angleDelta(), evento.buttons(),
            evento.modifiers(), evento.phase(), evento.inverted()), self._visor)  # a área de dentro ignora a roda

    def tecla(self, evento):
        self._entregar(QtGui.QKeyEvent(evento.type(), evento.key(), evento.modifiers(), evento.text()))

    def fechar(self):
        self.quadro.hide()
        self.quadro.deleteLater()

"""Abre um Sketch para edição e avisa quando o usuário termina (Fechar, ESC ou sair da edição)."""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.qt import QtCore

VISTA_MINIMA_MM = 1000.0
VISTA_INICIAL_MM = 15000.0  # altura da vista: uma casa inteira


class EdicaoSketch:
    """Observador da interface que vive só durante a edição de um Sketch.

    ``ao_terminar`` é chamado depois que o FreeCAD fecha a edição, fora do aviso dele: criar objetos
    de dentro do aviso mexeria no documento enquanto o Sketcher ainda o está fechando.
    """

    atual = None

    def __init__(self, sketch, ao_terminar):
        self.documento, self.nome, self.ao_terminar = sketch.Document.Name, sketch.Name, ao_terminar
        self.bancada = Gui.activeWorkbench().name()

    def iniciar(self):
        if EdicaoSketch.atual is not None:
            EdicaoSketch.atual.parar()
        EdicaoSketch.atual = self
        Gui.addDocumentObserver(self)
        Gui.getDocument(self.documento).setEdit(self.nome)
        QtCore.QTimer.singleShot(0, self._abrir_a_vista)

    def _abrir_a_vista(self):
        """Num projeto vazio a vista mostra poucos milímetros: abre para o tamanho de uma planta."""
        documento = Gui.getDocument(self.documento) if self.documento in App.listDocuments() else None
        vista = documento.ActiveView if documento is not None else None
        if vista is None or not hasattr(vista, "getCameraNode"):
            return
        camera = vista.getCameraNode()
        if hasattr(camera, "height") and camera.height.getValue() < VISTA_MINIMA_MM:
            camera.height.setValue(VISTA_INICIAL_MM)

    def parar(self):
        if EdicaoSketch.atual is self:
            EdicaoSketch.atual = None
            Gui.removeDocumentObserver(self)

    def slotResetEdit(self, vista):
        objeto = getattr(vista, "Object", None)
        if objeto is not None and objeto.Name == self.nome and objeto.Document.Name == self.documento:
            QtCore.QTimer.singleShot(0, self._terminar)

    def _terminar(self):
        if EdicaoSketch.atual is not self:
            return
        self.parar()
        if self.documento not in App.listDocuments():
            return
        sketch = App.getDocument(self.documento).getObject(self.nome)
        if Gui.activeWorkbench().name() != self.bancada:
            Gui.activateWorkbench(self.bancada)  # a edição abre a bancada Sketcher
        if sketch is not None:
            self.ao_terminar(sketch)

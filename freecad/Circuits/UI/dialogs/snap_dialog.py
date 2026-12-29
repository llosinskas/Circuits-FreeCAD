"""Controle do snap: raio, componentes da bancada e tipos de snap do Draft, com escolhas prontas.

Fica aberto ao lado do desenho; cada mudança vale na hora, também no meio de uma linha.
"""
import FreeCADGui as Gui

from freecad.Circuits.qt import QtCore, QtWidgets
from freecad.Circuits.UI import snap_conexao

TIPOS = (  # nome no Draft, nome na janela, dica
    ("Endpoint", "Extremidade", "Pontas das linhas e cantos"),
    ("Midpoint", "Ponto médio", "Meio das linhas"),
    ("Intersection", "Interseção", "Cruzamento de duas linhas por onde o cursor passou"),
    ("Perpendicular", "Perpendicular", "Pé da perpendicular a partir da última ponta"),
    ("Near", "Próximo", "Qualquer ponto da linha sob o cursor"),
    ("Center", "Centro", "Centro de círculos, arcos e faces"),
    ("Ortho", "Ortogonal", "Direções de 0°, 45° e 90° a partir da última ponta"),
    ("Extension", "Extensão", "Prolongamento das linhas por onde o cursor passou"),
    ("Parallel", "Paralela", "Paralela às linhas por onde o cursor passou"),
    ("Grid", "Grade", "Cruzamentos da grade"),
)
# nome, dica, snaps do Draft ligados; todos com os componentes da bancada
PRONTAS = (
    ("Só componentes", "A linha prende só nas caixas e nas eletrocalhas; no resto do desenho fica livre", ()),
    ("Planta", "Componentes, extremidade, ponto médio, interseção e ortogonal",
     ("Endpoint", "Midpoint", "Intersection", "Ortho")),
    ("Todos", "Todos os da lista, menos a grade", tuple(nome for nome, _, _ in TIPOS if nome != "Grid")),
)

_aberto = None


class SnapDialog(QtWidgets.QDialog):
    def __init__(self, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Controle do snap")
        self.setWindowFlag(QtCore.Qt.Tool)
        raiz = QtWidgets.QVBoxLayout(self)

        linha = QtWidgets.QHBoxLayout()
        dica = "Distância, na tela, em que o cursor é puxado; vale também para a inserção de símbolos"
        self.regua = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.raio = QtWidgets.QSpinBox()
        self.raio.setSuffix(" px")
        for campo in (self.regua, self.raio):
            campo.setRange(1, snap_conexao.RAIO_MAXIMO)
            campo.setToolTip(dica)
        self.regua.valueChanged.connect(self.raio.setValue)
        linha.addWidget(QtWidgets.QLabel("Raio"))
        linha.addWidget(self.regua, 1)
        linha.addWidget(self.raio)
        raiz.addLayout(linha)

        linha = QtWidgets.QHBoxLayout()
        self.prontas = {}
        for nome, dica, tipos in PRONTAS:
            botao = QtWidgets.QPushButton(nome)
            botao.setToolTip(dica)
            botao.setAutoDefault(False)
            botao.clicked.connect(lambda _=False, tipos=tipos: self.escolher(tipos))
            self.prontas[nome] = botao
            linha.addWidget(botao)
        raiz.addLayout(linha)

        self.simbolos = QtWidgets.QCheckBox("Símbolos e quadros")
        self.simbolos.setToolTip("A linha prende na caixa de tomadas, luminárias, interruptores e quadros")
        self.eletrocalhas = QtWidgets.QCheckBox("Eletrocalhas")
        self.eletrocalhas.setToolTip("A linha prende na borda das eletrocalhas e dos leitos")
        raiz.addWidget(self._grupo("Componentes", (self.simbolos, self.eletrocalhas)))
        self.tipos = {}
        for nome, rotulo, dica in TIPOS:
            self.tipos[nome] = QtWidgets.QCheckBox(rotulo)
            self.tipos[nome].setToolTip(dica)
        raiz.addWidget(self._grupo("Desenho", self.tipos.values()))

        self.ler()
        self.raio.valueChanged.connect(self._mudar_raio)
        for caixa in (self.simbolos, self.eletrocalhas):
            caixa.clicked.connect(self._mudar_componentes)
        for nome, caixa in self.tipos.items():
            caixa.clicked.connect(lambda valor, nome=nome: self._mudar_tipos({nome: valor}))

    @staticmethod
    def _grupo(titulo, caixas):
        grupo = QtWidgets.QGroupBox(titulo)
        grade = QtWidgets.QGridLayout(grupo)
        for i, caixa in enumerate(caixas):
            grade.addWidget(caixa, i // 2, i % 2)
        return grupo

    def ler(self):
        """Mostra o que está valendo (os botões da barra também mudam)."""
        self.raio.setValue(snap_conexao.raio_px())
        self.regua.setValue(self.raio.value())
        simbolos, eletrocalhas = snap_conexao.tipos_ligados()
        self.simbolos.setChecked(simbolos)
        self.eletrocalhas.setChecked(eletrocalhas)
        for nome, caixa in self.tipos.items():
            caixa.setChecked(nome in Gui.Snapper.active_snaps)

    def _mudar_raio(self, pixels):
        self.regua.setValue(pixels)
        snap_conexao.mudar_raio(pixels)

    def _mudar_componentes(self, *_):
        snap_conexao.ligar_tipos(self.simbolos.isChecked(), self.eletrocalhas.isChecked())

    @staticmethod
    def _mudar_tipos(escolhas):
        # o cadeado aberto deixaria a escolha sem efeito
        snap_conexao.ligar_draft(dict(escolhas, Lock=True) if any(escolhas.values()) else escolhas)

    def escolher(self, tipos):
        snap_conexao.ligar_tipos(True, True)
        snap_conexao.ligar_draft(dict({nome: nome in tipos for nome in self.tipos}, Lock=True))
        self.ler()

    def event(self, evento):
        if evento.type() == QtCore.QEvent.WindowActivate:
            self.ler()
        return super().event(evento)


def abrir():
    """Mostra a janela (uma só) sem travar o desenho."""
    global _aberto
    if _aberto is None:
        _aberto = SnapDialog(Gui.getMainWindow())
    _aberto.ler()
    _aberto.show()
    _aberto.raise_()
    return _aberto

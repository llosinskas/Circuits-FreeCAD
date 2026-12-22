"""Janela de Paredes por sketch: espessura, altura e alinhamento, antes de desenhar."""
from freecad.Circuits.qt import QtWidgets


def _medida(valor, minimo, maximo, passo, dica):
    campo = QtWidgets.QDoubleSpinBox()
    campo.setRange(minimo, maximo)
    campo.setDecimals(0)
    campo.setSingleStep(passo)
    campo.setSuffix(" mm")
    campo.setValue(float(valor))
    campo.setToolTip(dica)
    return campo


class ParedesSketchDialog(QtWidgets.QDialog):
    """Devolve em ``get_dados`` a espessura, a altura [mm] e o alinhamento da parede."""

    def __init__(self, pavimento, espessura, altura, alinhamentos, desenhar=True):
        super().__init__()
        self.setWindowTitle("Paredes por sketch")
        self.setMinimumWidth(440)
        raiz = QtWidgets.QVBoxLayout(self)
        texto = (
            "Ao confirmar, o Sketch abre para o desenho. Cada linha, arco ou círculo vira uma parede; use as cotas "
            "e as restrições do Sketcher para dar as medidas. Clique em Fechar para gerar as paredes."
            if desenhar else "As linhas do Sketch selecionado viram paredes.")
        ajuda = QtWidgets.QLabel(f"Pavimento: <b>{pavimento}</b><br><br>{texto}<br><br>Para mudar as medidas depois, "
                                 "selecione a parede e clique de novo neste botão.")
        ajuda.setWordWrap(True)
        raiz.addWidget(ajuda)
        campos = QtWidgets.QFormLayout()
        self.espessura = _medida(espessura, 10, 2000, 10, "Espessura da parede acabada, igual em todas as linhas "
                                                          "deste Sketch; para outra espessura, faça outro Sketch.")
        self.altura = _medida(altura, 100, 20000, 100, "Altura a partir do piso; começa com a do pavimento.")
        self.alinhamento = QtWidgets.QComboBox()
        for chave, rotulo in alinhamentos.items():
            self.alinhamento.addItem(rotulo, chave)
        self.alinhamento.setToolTip("Onde a parede fica em relação à linha desenhada.")
        campos.addRow("Espessura", self.espessura)
        campos.addRow("Altura", self.altura)
        campos.addRow("Alinhamento", self.alinhamento)
        raiz.addLayout(campos)
        botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.button(QtWidgets.QDialogButtonBox.Ok).setText("Desenhar" if desenhar else "Gerar paredes")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        raiz.addWidget(botoes)

    def get_dados(self):
        return {"espessura": self.espessura.value(), "altura": self.altura.value(),
                "alinhamento": self.alinhamento.currentData()}

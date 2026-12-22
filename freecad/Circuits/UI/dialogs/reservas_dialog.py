"""Pergunta o número de circuitos de reserva de cada quadro, antes de gerar o unifilar."""
from freecad.Circuits.qt import QtCore, QtWidgets

COLUNAS = ["Quadro", "Circuitos", "Reservas na planilha", "Mínimo NBR 5410", "Reservas"]
MAXIMO_RESERVAS = 48


class ReservasDialog(QtWidgets.QDialog):
    """Uma linha por quadro, com o número de reservas editável.

    Args:
        quadros: [(nome, dados de ``services.quadro_cargas.reservas_do_quadro``)].
    """

    def __init__(self, quadros):
        super().__init__()
        self.setWindowTitle("Circuitos de reserva")
        self.setMinimumWidth(620)
        layout = QtWidgets.QVBoxLayout()
        texto = QtWidgets.QLabel(
            "Quantos circuitos de reserva cada quadro deve ter? Eles entram na planilha de circuitos, no fim, "
            "e no diagrama como \"Reserva\". O mínimo é o da NBR 5410 (6.5.4.7). "
            "Ao diminuir, só saem as reservas que você não preencheu.")
        texto.setWordWrap(True)
        layout.addWidget(texto)
        self.tabela = QtWidgets.QTableWidget(len(quadros), len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.campos = []
        for linha, (nome, dados) in enumerate(quadros):
            for coluna, valor in enumerate((nome, dados["circuitos"], dados["existentes"], dados["norma"])):
                item = QtWidgets.QTableWidgetItem(str(valor))
                item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)  # só leitura
                self.tabela.setItem(linha, coluna, item)
            campo = QtWidgets.QSpinBox()
            campo.setRange(0, MAXIMO_RESERVAS)
            campo.setValue(int(dados["sugeridas"]))
            self.tabela.setCellWidget(linha, len(COLUNAS) - 1, campo)
            self.campos.append(campo)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.tabela)
        botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.button(QtWidgets.QDialogButtonBox.Ok).setText("Gerar diagrama")
        botoes.button(QtWidgets.QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)
        self.setLayout(layout)
        if self.campos:
            self.campos[0].setFocus()
            self.campos[0].selectAll()

    def get_dados(self):
        """Número de reservas de cada quadro, na ordem recebida."""
        return [campo.value() for campo in self.campos]

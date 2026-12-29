"""Diálogo do interruptor com tomadas na mesma caixa."""
from freecad.Circuits.core import caixa_combinada as regras
from freecad.Circuits.core.simbolos import INTERRUPTORES, MAXIMO_SECOES
from freecad.Circuits.qt import QtWidgets


class CaixaCombinadaDialog(QtWidgets.QDialog):
    """
    Args:
        dados: dicionário de ``services.caixa_combinada.iniciais`` ou ``ler``.
        titulo: título da janela.
        editar: a caixa já existe: aceita zero tomadas (só o interruptor) e o botão vira Aplicar.
    """

    def __init__(self, dados, titulo, editar=False):
        super().__init__()
        self.setWindowTitle(titulo)
        self.setMinimumWidth(380)
        layout = QtWidgets.QFormLayout(self)

        self.tipo = QtWidgets.QComboBox()
        self.tipo.addItems(list(INTERRUPTORES))
        self.tipo.setCurrentText(dados["tipo"])
        layout.addRow("Interruptor:", self.tipo)
        self.secoes = self._inteiro(1, MAXIMO_SECOES, dados["secoes"], "Interruptores (teclas) na caixa.")
        layout.addRow("Seções (teclas):", self.secoes)
        self.circuito = QtWidgets.QLineEdit(str(dados["circuito"]))
        self.circuito.setToolTip("Circuito do interruptor. Ligar interruptor troca pelo das luzes que ele comanda.")
        layout.addRow("Circuito do interruptor:", self.circuito)

        self.tomadas = self._inteiro(0 if editar else 1, regras.MAXIMO_TOMADAS, dados["tomadas"],
                                     "Tomadas na mesma caixa." + (" Com 0, fica só o interruptor." if editar else ""))
        layout.addRow("Tomadas:", self.tomadas)
        self.potencia = self._decimal(1.0, 5000.0, dados.get("potencia", 100.0), " VA", 0, "Potência de cada tomada.")
        layout.addRow("Potência de cada tomada:", self.potencia)
        self.circuito_tomadas = QtWidgets.QLineEdit(str(dados.get("circuito_tomadas", "")))
        self.circuito_tomadas.setToolTip("Circuito das tomadas, em geral diferente do da iluminação.")
        layout.addRow("Circuito das tomadas:", self.circuito_tomadas)

        self.altura = self._decimal(0.1, 3.0, dados["altura"] / 1000.0, " m", 2, "Altura da caixa em relação ao piso.")
        layout.addRow("Altura da caixa:", self.altura)

        self.resumo = QtWidgets.QLabel()
        self.resumo.setWordWrap(True)
        layout.addRow(self.resumo)
        botoes = QtWidgets.QHBoxLayout()
        self.ok = QtWidgets.QPushButton("Aplicar" if editar else "Inserir")
        self.ok.setDefault(True)
        self.ok.clicked.connect(self.accept)
        cancelar = QtWidgets.QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        botoes.addWidget(self.ok)
        botoes.addWidget(cancelar)
        layout.addRow(botoes)

        self.tipo.currentTextChanged.connect(lambda _texto: self._atualizar())
        for campo in (self.secoes, self.tomadas):
            campo.valueChanged.connect(lambda _valor: self._atualizar())
        self._atualizar()

    @staticmethod
    def _inteiro(minimo, maximo, valor, dica):
        campo = QtWidgets.QSpinBox()
        campo.setRange(minimo, maximo)
        campo.setValue(int(valor))
        campo.setToolTip(dica)
        return campo

    @staticmethod
    def _decimal(minimo, maximo, valor, sufixo, casas, dica):
        campo = QtWidgets.QDoubleSpinBox()
        campo.setRange(minimo, maximo)
        campo.setDecimals(casas)
        campo.setSuffix(sufixo)
        campo.setValue(float(valor))
        campo.setToolTip(dica)
        return campo

    def _atualizar(self):
        secoes, tomadas = self.secoes.value(), self.tomadas.value()
        problema = regras.erro(secoes, tomadas)
        modulos = regras.modulos(secoes, tomadas)
        self.resumo.setText(problema or f"{regras.descricao(self.tipo.currentText(), secoes, tomadas)}: caixa "
                            f"{regras.caixa(secoes, tomadas)}, {modulos} módulo{'s' if modulos > 1 else ''}.")
        self.ok.setEnabled(problema is None)
        for campo in (self.potencia, self.circuito_tomadas):
            campo.setEnabled(tomadas > 0)

    def get_dados(self):
        return {"tipo": self.tipo.currentText(), "secoes": self.secoes.value(), "tomadas": self.tomadas.value(),
                "potencia": self.potencia.value(), "altura": round(self.altura.value() * 1000.0, 1),
                "circuito": self.circuito.text().strip(), "circuito_tomadas": self.circuito_tomadas.text().strip()}

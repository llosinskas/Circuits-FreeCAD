"""Diálogos para definir o circuito dos pontos e a tecla do interruptor que comanda as luzes."""
from freecad.Circuits.core.circuitos import DR_AUTO, OPCOES_DR
from freecad.Circuits.qt import QtWidgets

QUALQUER_QUADRO = "(qualquer quadro)"
MANTER_QUADRO = "(não alterar)"
MANTER_DR = "(não alterar)"
MANTER_TECLA = "(não alterar)"
AUTOMATICO = "Automático (pela norma)"


class DefinirCircuitoDialog(QtWidgets.QDialog):
    """
    Args:
        quantidade: número de pontos que serão alterados.
        circuitos: circuitos já usados na planta.
        sugestao: circuito que vem preenchido.
        quadros: nomes dos quadros do documento.
        teclas: de ``services.identificacao.teclas_para_o_circuito``; None não mostra o campo.
    """

    def __init__(self, quantidade, circuitos, sugestao, quadros, teclas=None):
        super().__init__()
        self.setWindowTitle("Definir circuito")
        self.setMinimumWidth(340)

        layout = QtWidgets.QFormLayout()
        layout.addRow(QtWidgets.QLabel(f"{quantidade} ponto(s) selecionado(s)"))

        self.circuito = QtWidgets.QComboBox()
        self.circuito.setEditable(True)
        self.circuito.addItems(list(circuitos))
        self.circuito.setEditText(str(sugestao))
        layout.addRow("Circuito (escolha ou digite um novo):", self.circuito)

        self.quadro = QtWidgets.QComboBox()
        self.quadro.addItems([MANTER_QUADRO, QUALQUER_QUADRO] + list(quadros))
        layout.addRow("Quadro:", self.quadro)

        self.dr = QtWidgets.QComboBox()
        self.dr.addItems([MANTER_DR, AUTOMATICO] + [o for o in OPCOES_DR if o != DR_AUTO])
        self.dr.setToolTip("Vale para todos os pontos do circuito.\nAutomático: DR nas tomadas e nos pontos de uso "
                           "específico; no esquema TT, em todos.\nUm circuito num grupo de DR (coluna da planilha) "
                           "continua protegido pelo DR do grupo.")
        layout.addRow("DR do circuito:", self.dr)

        self.teclas = teclas
        self.tecla = QtWidgets.QComboBox()
        if teclas:
            self.tecla.addItems([MANTER_TECLA] + teclas["teclas"])
            self.tecla.setCurrentIndex(0 if teclas["sugerida"] is None else teclas["sugerida"] + 1)
            self.tecla.setToolTip("Liga também os pontos de luz selecionados a essa tecla do interruptor, "
                                  "como o Ligar interruptor.")
            layout.addRow(f"Tecla de {teclas['interruptor']}:", self.tecla)

        botoes = QtWidgets.QHBoxLayout()
        btn_ok = QtWidgets.QPushButton("Aplicar")
        btn_ok.setDefault(True)
        btn_ok.clicked.connect(self.accept)
        btn_cancelar = QtWidgets.QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)
        botoes.addWidget(btn_ok)
        botoes.addWidget(btn_cancelar)
        layout.addRow(botoes)
        self.setLayout(layout)

    def get_dados(self):
        """``circuito`` (texto), ``quadro`` (None não altera, '' vale para qualquer quadro) ``dr`` (None não altera)
        e ``ligar`` ({'tecla', 'trocar'} ou None)."""
        escolhido = self.quadro.currentText()
        quadro = None if escolhido == MANTER_QUADRO else "" if escolhido == QUALQUER_QUADRO else escolhido
        tecla = self.tecla.currentIndex() - 1
        ligar = None
        if tecla >= 0:  # sem tecla livre, a sugerida troca os pontos dela
            ligar = {"tecla": tecla, "trocar": self.teclas["trocar"] and tecla == self.teclas["sugerida"]}
        return {"circuito": self.circuito.currentText().strip(), "quadro": quadro, "ligar": ligar,
                "dr": {MANTER_DR: None, AUTOMATICO: DR_AUTO}.get(self.dr.currentText(), self.dr.currentText())}


class TeclaDialog(QtWidgets.QDialog):
    """Escolhe qual tecla do interruptor de mais de uma seção comanda as luzes selecionadas.

    Args:
        dados: de ``services.identificacao.teclas_do_interruptor``.
    """

    def __init__(self, dados):
        super().__init__()
        self.setWindowTitle("Ligar interruptor")
        self.setMinimumWidth(380)
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(QtWidgets.QLabel(
            f"{dados['interruptor']}: qual tecla comanda os pontos selecionados ({dados['luzes']})?"))
        self.teclas = []
        for i, texto in enumerate(dados["teclas"]):
            opcao = QtWidgets.QRadioButton(texto)
            opcao.setChecked(i == dados["sugerida"])
            layout.addWidget(opcao)
            self.teclas.append(opcao)
        self.trocar = QtWidgets.QCheckBox("A tecla passa a comandar só os pontos selecionados")
        self.trocar.setChecked(dados["trocar"])
        self.trocar.setToolTip("Desmarcado, os pontos selecionados se juntam aos que a tecla já comanda.\n"
                               "Marcado, os que ela comandava ficam sem comando, a não ser que outro interruptor "
                               "também os comande.")
        layout.addWidget(self.trocar)
        botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.button(QtWidgets.QDialogButtonBox.Ok).setText("Ligar")
        botoes.button(QtWidgets.QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)

    def get_dados(self):
        """``tecla`` (a partir de 0) e ``trocar``."""
        return {"tecla": next(i for i, opcao in enumerate(self.teclas) if opcao.isChecked()),
                "trocar": self.trocar.isChecked()}

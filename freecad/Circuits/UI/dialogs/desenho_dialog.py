"""Janela do Importar DWG/DXF: pavimento, unidade, posição e camadas do desenho."""
from freecad.Circuits.core import dxf
from freecad.Circuits.qt import QtCore, QtWidgets


class DesenhoDialog(QtWidgets.QDialog):
    """
    Args:
        titulo: título da janela.
        arquivo: nome do arquivo.
        desenho: de ``core.dxf.ler``.
        pavimentos: [(nome, cota em mm)].
        atual: nome do pavimento que vem escolhido.
        outros: [(nome, origem em mm)] dos desenhos já importados, o mais novo primeiro.
        anteriores: {pavimento: (unidade, origem em mm)} dos em que este arquivo já está.
    """

    def __init__(self, titulo, arquivo, desenho, pavimentos, atual, outros=(), anteriores=None):
        super().__init__()
        self.setWindowTitle(titulo)
        self.setMinimumWidth(460)
        self.desenho, self.anteriores = desenho, anteriores or {}
        self._caixa = dxf.limites(desenho)
        layout = QtWidgets.QFormLayout(self)
        layout.addRow(QtWidgets.QLabel(f"<b>{arquivo}</b>"))

        self.pavimento = QtWidgets.QComboBox()
        for nome, cota in pavimentos:
            self.pavimento.addItem(f"{nome} ({cota / 1000.0:+.2f} m)".replace(".", ","), nome)
        self.pavimento.setCurrentIndex(max(self.pavimento.findData(atual), 0))
        self.pavimento.setToolTip("O desenho fica no piso deste pavimento, na pasta Desenhos importados dele")
        layout.addRow("Pavimento:", self.pavimento)
        self.revisao = QtWidgets.QLabel("Este arquivo já está neste pavimento: o desenho novo substitui o anterior, no "
                                        "mesmo lugar e com as mesmas cores.")
        self.revisao.setWordWrap(True)
        layout.addRow(self.revisao)

        self.unidade = QtWidgets.QComboBox()
        for nome in dxf.UNIDADES:
            self.unidade.addItem(nome, nome)
        self.unidade.setToolTip("Unidade em que o desenho foi feito no CAD. Confira pelo tamanho ao lado")
        self.tamanho = QtWidgets.QLabel()
        linha = QtWidgets.QHBoxLayout()
        linha.addWidget(self.unidade)
        linha.addWidget(self.tamanho, 1)
        layout.addRow("Unidade do desenho:", linha)

        self.posicao = QtWidgets.QComboBox()
        for nome, origem in outros:
            self.posicao.addItem(f"A mesma do desenho {nome}", tuple(origem))
        self.posicao.addItem("Coordenadas do arquivo", "arquivo")
        self.posicao.addItem("Canto do desenho na origem do projeto", "canto")
        self.posicao.setToolTip("Para os pavimentos ficarem um sobre o outro, use a mesma posição do primeiro desenho")
        layout.addRow("Posição:", self.posicao)

        self.cinza = QtWidgets.QCheckBox("Tudo em cinza, para destacar o projeto elétrico")
        self.cinza.setChecked(True)
        self.textos = QtWidgets.QCheckBox(f"Textos e valores das cotas ({len(desenho['textos'])})")
        self.textos.setChecked(True)
        layout.addRow(self.cinza)
        layout.addRow(self.textos)

        self.camadas = QtWidgets.QListWidget()
        quantos = {nome: len(formas) for nome, formas in desenho["formas"].items()}
        for texto in desenho["textos"]:
            quantos[texto["camada"]] = quantos.get(texto["camada"], 0) + 1
        for nome in sorted(quantos, key=str.lower):
            ligada = desenho["camadas"][nome]["visivel"]
            item = QtWidgets.QListWidgetItem(f"{nome} ({quantos[nome]})" + ("" if ligada else " - desligada no CAD"))
            item.setData(QtCore.Qt.UserRole, nome)
            item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
            item.setCheckState(QtCore.Qt.Checked if ligada else QtCore.Qt.Unchecked)
            self.camadas.addItem(item)
        layout.addRow("Camadas:", self.camadas)
        marcar = QtWidgets.QHBoxLayout()
        for rotulo, estado in (("Marcar todas", QtCore.Qt.Checked), ("Desmarcar todas", QtCore.Qt.Unchecked)):
            botao = QtWidgets.QPushButton(rotulo)
            botao.setAutoDefault(False)
            botao.clicked.connect(lambda *_, e=estado: self._marcar(e))
            marcar.addWidget(botao)
        layout.addRow("", marcar)

        self.botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        self.botoes.button(QtWidgets.QDialogButtonBox.Ok).setText("Importar")
        self.botoes.button(QtWidgets.QDialogButtonBox.Cancel).setText("Cancelar")
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        layout.addRow(self.botoes)

        largura, altura = self._caixa[2] - self._caixa[0], self._caixa[3] - self._caixa[1]
        self.unidade.setCurrentIndex(self.unidade.findData(dxf.sugerir_unidade(desenho["unidade"], largura, altura)))
        if not outros:
            sugerida = dxf.origem_sugerida(self._caixa, dxf.UNIDADES[self.unidade.currentData()])
            self.posicao.setCurrentIndex(self.posicao.findData(sugerida))
        self.pavimento.currentIndexChanged.connect(self._mudou_pavimento)
        self.unidade.currentIndexChanged.connect(self._medir)
        self.camadas.itemChanged.connect(self._medir)
        self._mudou_pavimento()

    def _marcar(self, estado):
        for k in range(self.camadas.count()):
            self.camadas.item(k).setCheckState(estado)

    def _mudou_pavimento(self, *_):
        antes = self.anteriores.get(self.pavimento.currentData())
        self.revisao.setVisible(antes is not None)
        self.posicao.setEnabled(antes is None)
        self.cinza.setEnabled(antes is None)
        if antes is not None:
            self.unidade.setCurrentIndex(max(self.unidade.findData(antes[0]), 0))
        self._medir()

    def _medir(self, *_):
        caixa = dxf.limites(self.desenho, self._escolhidas())
        self.botoes.button(QtWidgets.QDialogButtonBox.Ok).setEnabled(caixa is not None)
        if caixa is None:
            self.tamanho.setText("Marque ao menos uma camada.")
            return
        fator = dxf.UNIDADES[self.unidade.currentData()] / 1000.0
        medidas = " × ".join(f"{(caixa[k + 2] - caixa[k]) * fator:.2f}" for k in (0, 1)).replace(".", ",")
        self.tamanho.setText(f"O desenho fica com {medidas} m")

    def _escolhidas(self):
        itens = [self.camadas.item(k) for k in range(self.camadas.count())]
        return {item.data(QtCore.Qt.UserRole) for item in itens if item.checkState() == QtCore.Qt.Checked}

    def get_dados(self):
        """``pavimento``, ``unidade``, ``origem`` (na unidade do arquivo), ``camadas``, ``textos`` e ``cinza``."""
        pavimento, unidade = self.pavimento.currentData(), self.unidade.currentData()
        antes, posicao = self.anteriores.get(pavimento), self.posicao.currentData()
        em_mm = antes[1] if antes is not None else posicao
        if em_mm == "arquivo":
            origem = (0.0, 0.0)
        elif em_mm == "canto":
            origem = dxf.limites(self.desenho, self._escolhidas())[:2]
        else:
            origem = tuple(v / dxf.UNIDADES[unidade] for v in em_mm)
        return {"pavimento": pavimento, "unidade": unidade, "origem": origem, "camadas": self._escolhidas(),
                "textos": self.textos.isChecked(), "cinza": self.cinza.isChecked()}

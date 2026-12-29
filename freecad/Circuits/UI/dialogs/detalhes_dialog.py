"""Janelas dos detalhamentos (quais detalhes desenhar e se monta as folhas) e do jogo de folhas do projeto."""
from freecad.Circuits.core import folhas as regras_folhas
from freecad.Circuits.qt import QtCore, QtWidgets


def _combo_formato(padrao=regras_folhas.FORMATO_PADRAO):
    combo = QtWidgets.QComboBox()
    for nome, (largura, altura) in regras_folhas.FORMATOS.items():
        combo.addItem(f"{nome} ({largura:g} × {altura:g} mm)", nome)
    combo.setCurrentIndex(list(regras_folhas.FORMATOS).index(padrao))
    return combo


def _combo_destaque(opcoes, atual, padrao):
    """Lista editável: a disciplina ou a fase do catálogo, ou outro nome escrito à mão."""
    combo = QtWidgets.QComboBox()
    combo.setEditable(True)
    combo.addItems(list(opcoes))
    combo.setCurrentText(str(atual or "").strip() or padrao)
    return combo


def _botoes(dialogo, layout):
    botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
    botoes.accepted.connect(dialogo.accept)
    botoes.rejected.connect(dialogo.reject)
    layout.addWidget(botoes)


class DetalhamentosDialog(QtWidgets.QDialog):
    """Lista dos detalhes que o projeto usa, marcados para desenhar, e as opções das folhas."""

    COLUNAS = ["", "Código", "Detalhe", "Onde se aplica", "Escala"]

    def __init__(self, itens, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Detalhamentos")
        self.resize(900, 480)
        self._itens = itens
        layout = QtWidgets.QVBoxLayout(self)
        ajuda = QtWidgets.QLabel("Detalhes típicos achados no projeto. Os marcados são desenhados (cotados) à direita "
                                 "do projeto, entram na planilha Detalhamentos e, se pedir, nas folhas de detalhes. "
                                 "Os já desenhados por outros botões (verticais, mural, prumadas) são só puxados.")
        ajuda.setWordWrap(True)
        layout.addWidget(ajuda)
        self.tabela = QtWidgets.QTableWidget(len(itens), len(self.COLUNAS))
        self.tabela.setHorizontalHeaderLabels(self.COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        for linha, item in enumerate(itens):
            marcador = QtWidgets.QTableWidgetItem()
            marcador.setFlags(QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEnabled)
            marcador.setCheckState(QtCore.Qt.Checked)
            self.tabela.setItem(linha, 0, marcador)
            for coluna, valor in enumerate((item["codigo"], item["titulo"], item["aplicacao"],
                                            f"1:{item['escala']}"), start=1):
                celula = QtWidgets.QTableWidgetItem(str(valor))
                celula.setFlags(QtCore.Qt.ItemIsEnabled)
                self.tabela.setItem(linha, coluna, celula)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.tabela)
        opcoes = QtWidgets.QHBoxLayout()
        self.folhas = QtWidgets.QCheckBox("Montar as folhas de detalhes")
        self.folhas.setChecked(True)
        self.formato = _combo_formato()
        opcoes.addWidget(self.folhas)
        opcoes.addWidget(QtWidgets.QLabel("Formato:"))
        opcoes.addWidget(self.formato)
        opcoes.addStretch(1)
        layout.addLayout(opcoes)
        self.folhas.toggled.connect(self.formato.setEnabled)
        _botoes(self, layout)

    def get_dados(self):
        chaves = [item["chave"] for linha, item in enumerate(self._itens)
                  if self.tabela.item(linha, 0).checkState() == QtCore.Qt.Checked]
        return {"chaves": chaves, "folhas": self.folhas.isChecked(), "formato": self.formato.currentData()}


class FolhasProjetoDialog(QtWidgets.QDialog):
    """O que entra no jogo de folhas do projeto e o formato."""

    def __init__(self, contagem, destaque=None, espessura=regras_folhas.ESPESSURA_NORMAL_MM, parent=None):
        super().__init__(parent)
        destaque = destaque or {}
        self.setWindowTitle("Folhas do projeto")
        layout = QtWidgets.QVBoxLayout(self)
        ajuda = QtWidgets.QLabel("Monta as folhas do projeto com o carimbo preenchido e a escala escolhida sozinha. "
                                 "As folhas que a bancada montou antes são refeitas; as feitas à mão não mudam.")
        ajuda.setWordWrap(True)
        layout.addWidget(ajuda)
        self.plantas = QtWidgets.QCheckBox(f"Planta de cada pavimento, com a legenda e as notas "
                                           f"({contagem.get('plantas', 0)} pavimento(s))")
        self.diagramas = QtWidgets.QCheckBox(f"Diagramas unifilares, multifilares e do gerador "
                                             f"({contagem.get('diagramas', 0)})")
        self.detalhes = QtWidgets.QCheckBox("Detalhamentos (desenha os detalhes típicos e a planilha)")
        self.quantitativos = QtWidgets.QCheckBox("Quantitativo de materiais (tabela)")
        for caixa in (self.plantas, self.diagramas, self.detalhes, self.quantitativos):
            caixa.setChecked(True)
            layout.addWidget(caixa)
        self.diagramas.setChecked(bool(contagem.get("diagramas")))
        linha = QtWidgets.QHBoxLayout()
        self.formato = _combo_formato()
        linha.addWidget(QtWidgets.QLabel("Formato:"))
        linha.addWidget(self.formato)
        linha.addStretch(1)
        layout.addLayout(linha)
        carimbo = QtWidgets.QFormLayout()  # faixa de fundo colorido do carimbo, igual em todas as folhas
        self.disciplina = _combo_destaque(regras_folhas.DISCIPLINAS, destaque.get("disciplina"),
                                          regras_folhas.DISCIPLINA_PADRAO)
        self.fase = _combo_destaque(regras_folhas.FASES, destaque.get("fase"), regras_folhas.FASE_PADRAO)
        self.disciplina.setToolTip("Disciplina do projeto, em destaque no carimbo (cada uma com a sua cor)")
        self.fase.setToolTip("Fase do projeto no carimbo: pré-projeto, executivo, para execução, as built...")
        carimbo.addRow("Disciplina (carimbo):", self.disciplina)
        carimbo.addRow("Fase do projeto:", self.fase)
        self.espessura = QtWidgets.QDoubleSpinBox()
        self.espessura.setRange(0.05, 2.0)
        self.espessura.setSingleStep(0.05)
        self.espessura.setDecimals(2)
        self.espessura.setSuffix(" mm")
        self.espessura.setValue(espessura)
        self.espessura.setToolTip("Da linha normal dos desenhos no papel impresso (padrão 0,35 mm); as mais finas e "
                                  "as mais grossas mudam na mesma proporção.\nDepois, a propriedade Espessura Linha "
                                  "(grupo Impressão) muda uma folha ou um desenho só")
        carimbo.addRow("Espessura das linhas:", self.espessura)
        layout.addLayout(carimbo)
        _botoes(self, layout)

    def get_dados(self):
        return {"formato": self.formato.currentData(), "plantas": self.plantas.isChecked(),
                "com_diagramas": self.diagramas.isChecked(), "com_detalhes": self.detalhes.isChecked(),
                "com_quantitativos": self.quantitativos.isChecked(),
                "disciplina": self.disciplina.currentText().strip(), "fase": self.fase.currentText().strip(),
                "espessura": self.espessura.value()}

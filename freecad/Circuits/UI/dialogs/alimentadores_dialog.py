"""Alimentadores dos quadros: origem, comprimento e cabo de cada um, com a queda total calculada na hora."""
from freecad.Circuits.core import distribuicao as regras
from freecad.Circuits.core.disjuntor_geral import SECOES_ENTRADA
from freecad.Circuits.qt import QtCore, QtWidgets

COLUNAS = ["Quadro", "Alimentado por", "Corrente [A]", "Disjuntor [A]", "Comprimento [m]", "Cabo [mm²]", "Atende com",
           "Até o quadro [%]", "Pior circuito [%]", "Total [%]", "Situação"]
QUADRO, ORIGEM, CORRENTE, DISJUNTOR, COMPRIMENTO, CABO, ATENDE, ATE, CIRCUITO, TOTAL, SITUACAO = range(len(COLUNAS))
COR_OK, COR_FALHA, COR_FALTA = "#188038", "#c5221f", "#b06000"
AJUDA = ("A queda é somada do medidor até o último ponto. Comprimento 0 usa o dos eletrodutos, quando o quadro está "
         "ligado por eles; senão, digite. Cabo automático é o que suporta o disjuntor geral; "
         "disjuntor em branco no quadro é calculado com os quadros que ele alimenta.")


def _texto(valor):
    return f"{valor:g}".replace(".", ",")


class AlimentadoresDialog(QtWidgets.QDialog):
    """Args:
        quadros: de ``services.alimentadores.ler``.
        parametros: do projeto.
        outras_origens: nomes de medições e QTA.
    """

    def __init__(self, quadros, parametros, outras_origens=()):
        super().__init__()
        self.setWindowTitle("Alimentadores")
        self.resize(1320, 460)
        self._parametros, self._outras = parametros, outras_origens
        ordem = [a["id"] for a in regras.calcular(quadros, parametros, outras_origens)["alimentadores"]]
        self._quadros = sorted(quadros, key=lambda q: ordem.index(q["id"]))
        layout = QtWidgets.QVBoxLayout(self)
        ajuda = QtWidgets.QLabel(f"{AJUDA} Limites: {_texto(parametros['queda_terminal'])} % no circuito e "
                                 f"{_texto(parametros['queda_total'])} % no total (Parâmetros do projeto).")
        ajuda.setWordWrap(True)
        layout.addWidget(ajuda)
        self.tabela = QtWidgets.QTableWidget(len(quadros), len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.origens, self.comprimentos, self.cabos, self.situacoes = [], [], [], []
        for linha, q in enumerate(self._quadros):
            self._montar_linha(linha, q)
        layout.addWidget(self.tabela)
        self.avisos = QtWidgets.QPlainTextEdit()
        self.avisos.setReadOnly(True)
        self.avisos.setMaximumHeight(110)
        layout.addWidget(self.avisos)
        botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.button(QtWidgets.QDialogButtonBox.Ok).setText("Gravar")
        botoes.button(QtWidgets.QDialogButtonBox.Cancel).setText("Cancelar")
        self.usar = botoes.addButton("Usar os cabos que atendem", QtWidgets.QDialogButtonBox.ActionRole)
        self.usar.clicked.connect(self.usar_sugeridos)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)
        self.resultado = None
        self.recalcular()
        self.tabela.resizeColumnsToContents()
        self.tabela.setColumnWidth(CABO, 175)
        self.tabela.setColumnWidth(ATENDE, 90)
        self.tabela.horizontalHeader().setStretchLastSection(True)

    def _montar_linha(self, linha, q):
        origem = QtWidgets.QComboBox()
        origem.setEditable(True)
        origem.addItems(["Medidor"] + [outro["nome"] for outro in self._quadros if outro["id"] != q["id"]])
        origem.setCurrentText(q["origem"])
        origem.setMinimumWidth(110)
        origem.currentTextChanged.connect(self.recalcular)
        comprimento = QtWidgets.QDoubleSpinBox()
        comprimento.setRange(0, 9999)
        comprimento.setDecimals(1)
        comprimento.setSuffix(" m")
        comprimento.setValue(q["comprimento"])
        comprimento.valueChanged.connect(self.recalcular)
        cabo = QtWidgets.QComboBox()
        digitado = q["digitado"]["bitola"].strip()
        cabo.addItem("Automático", "")
        for secao in SECOES_ENTRADA:
            cabo.addItem(_texto(secao), f"{secao:g}")
        if digitado:
            indice = cabo.findData(digitado)
            if indice < 0:
                cabo.addItem(digitado, digitado)
                indice = cabo.count() - 1
            cabo.setCurrentIndex(indice)
        cabo.currentIndexChanged.connect(self.recalcular)
        situacao = QtWidgets.QLabel()  # rótulo, e não a cor do item: o tema do FreeCAD troca a cor do texto das tabelas
        situacao.setMargin(3)
        for coluna, campo, lista in ((ORIGEM, origem, self.origens), (COMPRIMENTO, comprimento, self.comprimentos),
                                     (CABO, cabo, self.cabos), (SITUACAO, situacao, self.situacoes)):
            self.tabela.setCellWidget(linha, coluna, campo)
            lista.append(campo)

    def _editados(self):
        """Os quadros com o que está na janela."""
        editados = []
        for linha, q in enumerate(self._quadros):
            cabo = self.cabos[linha].currentData()
            editados.append(dict(q, origem=self.origens[linha].currentText(), comprimento=self.comprimentos[linha].value(),
                                 bitola_automatica=not cabo, dados=dict(q["dados"], bitola=cabo)))
        return editados

    def recalcular(self, *_):
        self.resultado = regras.calcular(self._editados(), self._parametros, self._outras)
        por_id = {a["id"]: a for a in self.resultado["alimentadores"]}
        nomes = {a["id"]: a["nome"] for a in por_id.values()}
        for linha, q in enumerate(self._quadros):
            a = por_id[q["id"]]
            pior, falta = a["pior"], a["falta"]
            circuito = "" if not pior["queda"] else f"{pior['queda']:.2f} " + ("(limite)" if pior["suposta"] else f"(C{pior['numero']})")
            textos = {QUADRO: "    " * a["nivel"] + a["nome"], CORRENTE: f"{a['corrente']:.1f}",
                      DISJUNTOR: f"{a['disjuntor']:g}" if a["disjuntor"] else "",
                      ATE: "" if falta else f"{a['acumulada']:.2f}", CIRCUITO: circuito,
                      TOTAL: "" if falta else f"{a['total']:.2f}",
                      ATENDE: f"{a['sugerida']:g} mm²" if a["sugerida"] > a["secao"] else ""}
            for coluna, texto in textos.items():
                item = QtWidgets.QTableWidgetItem(texto if coluna == QUADRO else texto.replace(".", ","))
                item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
                self.tabela.setItem(linha, coluna, item)
            cor = COR_FALTA if a["ok"] is None or (a["ok"] and a["sugerida"] > a["secao"]) else COR_OK if a["ok"] else COR_FALHA
            texto = regras.situacao(a, nomes)
            self.situacoes[linha].setText(f'<span style="color:{cor}">{texto}</span>')
            self.situacoes[linha].setToolTip(texto)
            dos_eletrodutos = a["comprimento"] if a["fonte"] in ("rede", "circuito") else 0
            self.comprimentos[linha].setSpecialValueText(
                f"auto: {_texto(round(dos_eletrodutos, 1))} m" if dos_eletrodutos else "sem comprimento")
            automatico = self.cabos[linha].currentData() == "" and a["secao"]
            self.cabos[linha].setItemText(0, f"Automático ({_texto(a['secao'])})" if automatico else "Automático")
        self.avisos.setPlainText("\n".join(self.resultado["avisos"]))
        self.avisos.setVisible(bool(self.resultado["avisos"]))
        self.usar.setEnabled(bool(regras.mudancas(self.resultado)))

    def usar_sugeridos(self):
        """Escolhe, nos quadros que precisam, o cabo que atende."""
        for nome, _, _, sugerida in regras.mudancas(self.resultado):
            linha = next(i for i, q in enumerate(self._quadros) if q["id"] == nome)
            indice = self.cabos[linha].findData(f"{sugerida:g}")
            self.cabos[linha].blockSignals(True)
            self.cabos[linha].setCurrentIndex(indice)
            self.cabos[linha].blockSignals(False)
        self.recalcular()

    def get_dados(self):
        """{id do quadro: {campo da planilha: texto}} para ``services.alimentadores.aplicar``."""
        gerais = regras.disjuntores_a_gravar(self.resultado)
        dados = {q["id"]: {"origem": self.origens[i].currentText().strip(), "bitola": self.cabos[i].currentData(),
                          "comprimento_alimentador": f"{self.comprimentos[i].value():g}" if self.comprimentos[i].value()
                          else ""}
                 for i, q in enumerate(self._quadros)}
        for nome, corrente in gerais.items():  # em branco e maior que o que o quadro sozinho pede
            dados[nome]["corrente_nominal_disjuntor"] = f"{corrente:g}"
        return dados

"""Janela da subida vertical: tipo (eletroduto, eletrocalha ou busway), de qual pavimento a qual
pavimento, alturas de saída e de chegada e as medidas do tipo, com a prévia do trecho."""
from freecad.Circuits.core import bandejas, pecas_eletroduto
from freecad.Circuits.core import subidas as regras
from freecad.Circuits.qt import QtWidgets

NOMES_TIPO = {regras.ELETRODUTO: "Eletroduto", regras.ELETROCALHA: "Eletrocalha ou leito",
              regras.BUSWAY: "Busway (barramento blindado)"}


def _combo(opcoes, atual, rotulos=None):
    combo = QtWidgets.QComboBox()
    for opcao in opcoes:
        combo.addItem(str((rotulos or {}).get(opcao, opcao)), opcao)
    indice = combo.findData(atual)
    if indice >= 0:
        combo.setCurrentIndex(indice)
    return combo


def _altura(valor):
    campo = QtWidgets.QDoubleSpinBox()
    campo.setRange(-5000.0, 20000.0)
    campo.setDecimals(0)
    campo.setSingleStep(100.0)
    campo.setSuffix(" mm")
    campo.setValue(float(valor))
    return campo


class SubidaDialog(QtWidgets.QDialog):
    """Devolve em ``get_dados`` as propriedades do objeto ``SubidaVertical``."""

    def __init__(self, pavimentos, atual=None, ativo=None, editando=False):
        super().__init__()
        self.pavimentos = list(pavimentos)
        atual = dict(regras.PADROES, **(atual or {}))
        if not atual.get("PavimentoOrigem"):
            atual["PavimentoOrigem"], atual["PavimentoDestino"] = regras.origem_e_destino_iniciais(self.pavimentos, ativo)
        self.setWindowTitle("Editar subida vertical" if editando else "Subida vertical")
        self.setMinimumWidth(460)
        raiz = QtWidgets.QVBoxLayout(self)
        ajuda = QtWidgets.QLabel(
            "Eletroduto, eletrocalha ou busway de um pavimento a outro, pelo shaft. Depois de confirmar, clique na "
            "planta no ponto da subida (R gira). Se a ponta de um eletroduto ou de uma eletrocalha estiver "
            "selecionada, a subida vai para ela.")
        ajuda.setWordWrap(True)
        raiz.addWidget(ajuda)

        formulario = QtWidgets.QFormLayout()
        self.tipo = _combo(regras.TIPOS, atual["Tipo"], NOMES_TIPO)
        formulario.addRow("Tipo", self.tipo)
        nomes = [nome for nome, _ in self.pavimentos]
        self.origem = _combo(nomes, atual["PavimentoOrigem"])
        self.destino = _combo(nomes, atual["PavimentoDestino"])
        formulario.addRow("Do pavimento", self.origem)
        formulario.addRow("Ao pavimento", self.destino)
        self.saida = _altura(atual["AlturaSaida"])
        self.saida.setToolTip("Altura em que a subida começa, a partir do piso do pavimento de origem "
                              "(0 = no piso; 2800 = no teto, onde chegam os trechos horizontais).")
        self.chegada = _altura(atual["AlturaChegada"])
        self.chegada.setToolTip("Altura em que a subida termina, a partir do piso do pavimento de destino.")
        formulario.addRow("Saída (do piso da origem)", self.saida)
        formulario.addRow("Chegada (do piso do destino)", self.chegada)
        raiz.addLayout(formulario)

        self.paginas = QtWidgets.QStackedWidget()
        # eletroduto
        pagina = QtWidgets.QWidget()
        campos = QtWidgets.QFormLayout(pagina)
        self.diametro = _combo(regras.DIAMETROS, atual["DiametroEletroduto"], {d: f'{d}"' for d in regras.DIAMETROS})
        self.tipo_eletroduto = _combo(regras.TIPOS_ELETRODUTO, atual["TipoEletroduto"])
        self.material = QtWidgets.QComboBox()
        self._listar_materiais(atual["MaterialEletroduto"])
        self.tipo_eletroduto.currentIndexChanged.connect(lambda _: self._listar_materiais(self.material.currentData()))
        self.quantidade = QtWidgets.QSpinBox()
        self.quantidade.setRange(1, 20)
        self.quantidade.setValue(int(atual["Quantidade"]))
        self.quantidade.setToolTip("Eletrodutos lado a lado na mesma subida.")
        campos.addRow("Diâmetro", self.diametro)
        campos.addRow("Tipo", self.tipo_eletroduto)
        campos.addRow("Material", self.material)
        campos.addRow("Quantidade", self.quantidade)
        self.paginas.addWidget(pagina)
        # eletrocalha
        pagina = QtWidgets.QWidget()
        campos = QtWidgets.QFormLayout(pagina)
        self.tipo_eletrocalha = _combo(regras.TIPOS_ELETROCALHA, atual["TipoEletrocalha"], bandejas.TIPOS)
        larguras = [float(v) for v in bandejas.LARGURAS_MM]
        abas = [float(v) for v in bandejas.ABAS_MM]
        self.largura = _combo(larguras, float(atual["LarguraEletrocalha"]), {v: f"{v:g} mm" for v in larguras})
        self.aba = _combo(abas, float(atual["AbaEletrocalha"]), {v: f"{v:g} mm" for v in abas})
        campos.addRow("Tipo", self.tipo_eletrocalha)
        campos.addRow("Largura", self.largura)
        campos.addRow("Aba", self.aba)
        self.paginas.addWidget(pagina)
        # busway
        pagina = QtWidgets.QWidget()
        campos = QtWidgets.QFormLayout(pagina)
        self.corrente = _combo(regras.CORRENTES, str(atual["Corrente"]), {c: f"{c} A" for c in regras.CORRENTES})
        campos.addRow("Corrente nominal", self.corrente)
        self.paginas.addWidget(pagina)
        raiz.addWidget(self.paginas)

        self.previa = QtWidgets.QLabel()
        self.previa.setWordWrap(True)
        raiz.addWidget(self.previa)
        botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.aceitar)
        botoes.rejected.connect(self.reject)
        self.ok = botoes.button(QtWidgets.QDialogButtonBox.Ok)
        raiz.addWidget(botoes)

        for combo in (self.tipo, self.origem, self.destino, self.diametro, self.tipo_eletroduto, self.material,
                      self.tipo_eletrocalha, self.largura, self.aba, self.corrente):
            combo.currentIndexChanged.connect(self.atualizar_previa)
        for campo in (self.saida, self.chegada, self.quantidade):
            campo.valueChanged.connect(self.atualizar_previa)
        self.atualizar_previa()

    def _listar_materiais(self, escolhido):
        """Materiais do tipo de eletroduto atual, com o escolhido mantido se existir nele."""
        tipo = self.tipo_eletroduto.currentData()
        self.material.blockSignals(True)  # a prévia só no fim, com a lista cheia
        self.material.clear()
        for material in pecas_eletroduto.materiais_do_tipo(tipo):
            self.material.addItem(pecas_eletroduto.nome_na_janela(tipo, material), material)
        self.material.setCurrentIndex(max(0, self.material.findData(escolhido)))
        self.material.blockSignals(False)

    def get_dados(self):
        return {
            "Tipo": self.tipo.currentData(), "PavimentoOrigem": self.origem.currentData() or "",
            "PavimentoDestino": self.destino.currentData() or "", "AlturaSaida": float(self.saida.value()),
            "AlturaChegada": float(self.chegada.value()), "DiametroEletroduto": self.diametro.currentData(),
            "TipoEletroduto": self.tipo_eletroduto.currentData(), "MaterialEletroduto": self.material.currentData(),
            "Quantidade": int(self.quantidade.value()), "TipoEletrocalha": self.tipo_eletrocalha.currentData(),
            "LarguraEletrocalha": float(self.largura.currentData()), "AbaEletrocalha": float(self.aba.currentData()),
            "Corrente": self.corrente.currentData(),
        }

    def _trecho(self):
        dados = self.get_dados()
        return dados, regras.trecho(self.pavimentos, dados["PavimentoOrigem"], dados["PavimentoDestino"],
                                    dados["AlturaSaida"], dados["AlturaChegada"])

    def atualizar_previa(self, *_):
        self.paginas.setCurrentIndex(regras.TIPOS.index(self.tipo.currentData()))
        try:
            dados, t = self._trecho()
        except ValueError as erro:
            self.previa.setText(f"<b>{erro}</b>")
            self.ok.setEnabled(False)
            return
        self.ok.setEnabled(True)
        self.previa.setText("<br>".join(regras.resumo(dados, t)))

    def aceitar(self):
        try:
            self._trecho()
        except ValueError as erro:
            QtWidgets.QMessageBox.warning(self, self.windowTitle(), str(erro))
            return
        self.accept()

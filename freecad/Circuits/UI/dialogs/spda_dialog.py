"""Janela do projeto do SPDA (NBR 5419:2026): nível de proteção, método de captação, material, cotas, aterramento e
risco, com a prévia de tudo o que será gerado (``core.spda.dimensionar``)."""
from freecad.Circuits.core import spda as regras
from freecad.Circuits.core import termotecnica
from freecad.Circuits.qt import QtWidgets

DESCRICAO_CLASSE = {
    "I": "I - estruturas com risco de explosão, hospitais, centrais de comunicação",
    "II": "II - grande afluência de público, patrimônio de valor",
    "III": "III - residências, comércio, escritórios, indústrias comuns",
    "IV": "IV - estruturas de risco baixo (galpões, depósitos de material incombustível)",
}
NOMES_DOS_MATERIAIS = {m: termotecnica.nome_do_material(m) for m in regras.MATERIAIS}


def _combo(opcoes, atual, rotulos=None):
    combo = QtWidgets.QComboBox()
    for opcao in opcoes:
        combo.addItem(str((rotulos or {}).get(opcao, opcao)), opcao)
    indice = combo.findData(atual)
    if indice >= 0:
        combo.setCurrentIndex(indice)
    return combo


def _numero(valor, minimo, maximo, casas=2, sufixo=""):
    campo = QtWidgets.QDoubleSpinBox()
    campo.setRange(minimo, maximo)
    campo.setDecimals(casas)
    campo.setSuffix(sufixo)
    campo.setValue(float(valor))
    return campo


class SPDADialog(QtWidgets.QDialog):
    """Devolve em ``get_dados`` as propriedades do objeto ``SPDA`` (comprimentos em mm)."""

    def __init__(self, pontos, atual, editando=False):
        super().__init__()
        self.pontos = pontos
        p = dict(regras.PADROES)
        self.setWindowTitle("Editar SPDA" if editando else "Projeto SPDA")
        self.setMinimumWidth(560)
        raiz = QtWidgets.QVBoxLayout(self)
        ajuda = QtWidgets.QLabel(
            "SPDA externo pela NBR 5419-3:2026: captação em malha ou por captores (esfera rolante), descidas nos cantos e "
            "a cada 10 a 20 m, anel de aterramento com hastes e caixas de inspeção, na cobertura e no terreno. "
            "A frequência de descargas (Nd) segue a NBR 5419-2:2026; a análise de risco completa e o nível de "
            "proteção são do projetista.")
        ajuda.setWordWrap(True)
        raiz.addWidget(ajuda)
        abas = QtWidgets.QTabWidget()
        raiz.addWidget(abas)

        pagina = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(pagina)
        self.classe = _combo(regras.CLASSES, atual.get("Classe", p["classe"]), DESCRICAO_CLASSE)
        self.metodo = _combo(regras.METODOS, atual.get("Metodo", p["metodo"]))
        self.material = _combo(list(regras.MATERIAIS), atual.get("MaterialCondutor", p["material"]), NOMES_DOS_MATERIAIS)
        self.barra = _combo(termotecnica.NOMES_DAS_BARRAS, atual.get("BarraChata", p["barra"]))
        self.barra.setToolTip("No alumínio, a captação e as descidas são em barra chata até o conector de medição; "
                              "dali ao anel, cabo de cobre (o alumínio não pode ser enterrado).")
        self.fixacao = _combo(termotecnica.FIXACOES, atual.get("FixacaoCondutor", p["fixacao"]))
        self.fixacao.setToolTip("Define os parafusos, buchas, isoladores e adesivos do quantitativo e dos detalhes.")
        self.cobertura = _numero(atual.get("CotaCobertura", 3000.0) / 1000.0, -100.0, 500.0, sufixo=" m")
        self.cobertura.setToolTip("Cota absoluta da cobertura, onde fica a captação.")
        self.base = _numero(atual.get("CotaBase", 0.0) / 1000.0, -100.0, 500.0, sufixo=" m")
        self.base.setToolTip("Cota absoluta do terreno, onde ficam as caixas de inspeção e o anel.")
        f.addRow("Nível de proteção (NP)", self.classe)
        f.addRow("Método de captação", self.metodo)
        f.addRow("Material (captação e descidas)", self.material)
        f.addRow("Barra chata (alumínio)", self.barra)
        f.addRow("Fixação dos condutores", self.fixacao)
        f.addRow("Cota da cobertura", self.cobertura)
        f.addRow("Cota do terreno", self.base)
        abas.addTab(pagina, "Projeto")

        pagina = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(pagina)
        self.altura_captor = _numero(atual.get("AlturaCaptor", p["altura_captor"]) / 1000.0, 0.3, 30.0, sufixo=" m")
        self.altura_captor.setToolTip("Altura do mastro do captor tipo Franklin acima da cobertura (método dos captores).")
        self.minicaptores = QtWidgets.QCheckBox("Terminais aéreos nos cantos e ao longo da borda")
        self.minicaptores.setChecked(bool(atual.get("Minicaptores", p["minicaptores"])))
        self.espacamento = _numero(atual.get("EspacamentoMinicaptores", p["espacamento_minicaptores"]) / 1000.0,
                                   1.0, 20.0, 1, " m")
        f.addRow("Altura dos captores", self.altura_captor)
        f.addRow(self.minicaptores)
        f.addRow("Espaçamento dos terminais", self.espacamento)
        abas.addTab(pagina, "Captação")

        pagina = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(pagina)
        self.hastes = QtWidgets.QCheckBox("Uma haste em cada descida")
        self.hastes.setChecked(bool(atual.get("Hastes", p["hastes"])))
        self.haste = _numero(atual.get("ComprimentoHaste", p["comprimento_haste"]) / 1000.0, 1.0, 30.0, 1, " m")
        self.afastamento = _numero(atual.get("AfastamentoAnel", p["afastamento_anel"]) / 1000.0, 0.5, 10.0, 2, " m")
        self.profundidade = _numero(atual.get("ProfundidadeAnel", p["profundidade_anel"]) / 1000.0, 0.5, 3.0, 2, " m")
        self.resistividade = _numero(atual.get("Resistividade", p["resistividade"]), 1.0, 20000.0, 0, " Ω·m")
        self.resistividade.setToolTip("Resistividade do solo: define o comprimento mínimo do eletrodo nos NP I e II.")
        f.addRow(self.hastes)
        f.addRow("Comprimento da haste", self.haste)
        f.addRow("Anel a partir da fachada", self.afastamento)
        f.addRow("Profundidade do anel", self.profundidade)
        f.addRow("Resistividade do solo", self.resistividade)
        abas.addTab(pagina, "Aterramento")

        pagina = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(pagina)
        self.ng = _numero(atual.get("Ng", p["ng"]), 0.1, 60.0, 1, " raios/km²/ano")
        self.ng.setToolTip("Densidade de descargas atmosféricas para a terra: o valor do município no "
                           "anexo F da NBR 5419-2:2026. Os mapas de antes (2015, INPE) não valem mais.")
        self.local = _combo(list(regras.LOCALIZACAO), atual.get("Localizacao", p["local"]))
        f.addRow("Densidade de descargas (Ng)", self.ng)
        f.addRow("Localização", self.local)
        abas.addTab(pagina, "Risco")

        self.previa = QtWidgets.QLabel()
        self.previa.setWordWrap(True)
        raiz.addWidget(self.previa)
        botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        self.ok = botoes.button(QtWidgets.QDialogButtonBox.Ok)
        raiz.addWidget(botoes)
        for combo in (self.classe, self.metodo, self.material, self.barra, self.fixacao, self.local):
            combo.currentIndexChanged.connect(self.atualizar_previa)
        for campo in (self.cobertura, self.base, self.altura_captor, self.espacamento, self.haste, self.afastamento,
                      self.profundidade, self.resistividade, self.ng):
            campo.valueChanged.connect(self.atualizar_previa)
        for caixa in (self.minicaptores, self.hastes):
            caixa.toggled.connect(self.atualizar_previa)
        self.atualizar_previa()

    def get_dados(self):
        return {
            "Classe": self.classe.currentData(), "Metodo": self.metodo.currentData(),
            "MaterialCondutor": self.material.currentData(), "BarraChata": self.barra.currentData(),
            "FixacaoCondutor": self.fixacao.currentData(), "CotaCobertura": self.cobertura.value() * 1000.0,
            "CotaBase": self.base.value() * 1000.0, "AlturaCaptor": self.altura_captor.value() * 1000.0,
            "Minicaptores": self.minicaptores.isChecked(), "EspacamentoMinicaptores": self.espacamento.value() * 1000.0,
            "Hastes": self.hastes.isChecked(), "ComprimentoHaste": self.haste.value() * 1000.0,
            "AfastamentoAnel": self.afastamento.value() * 1000.0, "ProfundidadeAnel": self.profundidade.value() * 1000.0,
            "Resistividade": self.resistividade.value(), "Ng": self.ng.value(), "Localizacao": self.local.currentData(),
        }

    def atualizar_previa(self, *_):
        valores = self.get_dados()
        self.barra.setEnabled(regras.eh_barra(regras.CAPTACAO, valores["MaterialCondutor"]))
        self.altura_captor.setEnabled(valores["Metodo"] == regras.CAPTORES)
        self.espacamento.setEnabled(valores["Minicaptores"])
        self.haste.setEnabled(valores["Hastes"])
        dados = {chave: valores[nome] for nome, chave in regras.PROPRIEDADES.items()}
        try:
            r = regras.dimensionar(self.pontos, valores["CotaCobertura"], valores["CotaBase"], dados)
        except ValueError as erro:
            self.previa.setText(f"<b>{erro}</b>")
            self.ok.setEnabled(False)
            return
        self.ok.setEnabled(True)
        self.previa.setText("<br>".join(regras.resumo(r)))


class CondutorSPDADialog(QtWidgets.QDialog):
    """Função, material e seção dos condutores do SPDA desenhados à mão (como o Eletroduto)."""

    def __init__(self, funcao=regras.CAPTACAO, material="Cobre", fixacao=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Condutor SPDA")
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self.funcao = _combo(regras.FUNCOES_CONDUTOR, funcao)
        self.material = _combo(list(regras.MATERIAIS), material, NOMES_DOS_MATERIAIS)
        self.secao = QtWidgets.QComboBox()
        self.secao.addItems(regras.SECOES_CONDUTOR)
        form.addRow("Função:", self.funcao)
        form.addRow("Material:", self.material)
        form.addRow("Seção [mm²]:", self.secao)
        self.fixacao = _combo(termotecnica.FIXACOES, str(fixacao or termotecnica.PARAFUSO))
        form.addRow("Fixação:", self.fixacao)
        layout.addLayout(form)
        self.dica = QtWidgets.QLabel()
        self.dica.setWordWrap(True)
        layout.addWidget(self.dica)
        botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)
        self.funcao.currentIndexChanged.connect(self._sugerir)
        self.material.currentIndexChanged.connect(self._sugerir)
        self.secao.currentIndexChanged.connect(self._avisar)
        self._sugerir()

    def _sugerir(self, *_):
        """Seção mínima da norma para a função e o material."""
        minima = str(regras.secao_padrao(self.funcao.currentData(), self.material.currentData()))
        if minima in regras.SECOES_CONDUTOR:
            self.secao.setCurrentIndex(regras.SECOES_CONDUTOR.index(minima))
        self._avisar()

    def _avisar(self, *_):
        dados = self.get_dados()
        avisos = regras.avisos_do_condutor(dados["funcao"], dados["material"], dados["secao"])
        estilo = {regras.CAPTACAO: "cheia, na cobertura", regras.DESCIDA: "traço e ponto, na fachada",
                  regras.ANEL: f"tracejada; o 3D fica {regras.PROFUNDIDADE_ANEL_MM:g} mm abaixo da linha (enterrado)",
                  regras.EQUIPOTENCIALIZACAO: "pontilhada, até o BEP"}[dados["funcao"]]
        self.fixacao.setEnabled(dados["funcao"] in (regras.CAPTACAO, regras.DESCIDA))
        condutor = regras.descricao_do_condutor(dados["funcao"], dados["material"], dados["secao"])
        texto = f"Condutor: {condutor}. Linha {estilo}."
        if avisos:
            texto += "\n" + "\n".join(avisos)
        self.dica.setText(texto)

    def get_dados(self):
        return {"funcao": self.funcao.currentData(), "material": self.material.currentData(),
                "secao": int(self.secao.currentText()), "fixacao": self.fixacao.currentData()}

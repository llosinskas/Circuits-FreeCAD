"""Editor do detalhe do quadro: ordem dos dispositivos, tipo de barramento, caixa e apresentação na folha, com a
prévia do desenho refeita a cada mudança."""
from freecad.Circuits.core import detalhe_quadro as regras
from freecad.Circuits.core import folhas as regras_folhas
from freecad.Circuits.core import quadro_3d
from freecad.Circuits.core.quadro import ESPINHA, TIPOS_BARRAMENTO, tipo_barramento
from freecad.Circuits.qt import QtCore, QtGui, QtWidgets

AUTOMATICO = "Automático"
COR_SELECAO = "#1565c0"


class Previa(QtWidgets.QGraphicsView):
    """O desenho do detalhe: roda do mouse aproxima, arrastar move, clicar num dispositivo o escolhe."""

    escolhido = QtCore.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QtWidgets.QGraphicsScene(self))
        self.setRenderHint(QtGui.QPainter.Antialiasing)
        self.setBackgroundBrush(QtGui.QColor("#ffffff"))
        self.setDragMode(QtWidgets.QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QtWidgets.QGraphicsView.AnchorUnderMouse)
        self.setMinimumSize(420, 320)
        self._regioes, self._marca, self._clique, self._mexeu = [], None, None, False
        self._frontal, self.so_o_quadro = None, True

    def desenhar(self, desenho, selecionado=""):
        cena, e = self.scene(), desenho["escala"]
        cena.clear()
        for f in desenho["formas"]:
            caminho = QtGui.QPainterPath()
            for n, (x, y) in enumerate(f["pontos"]):
                (caminho.lineTo if n else caminho.moveTo)(x, -y)
            if f["fechada"]:
                caminho.closeSubpath()
            caneta = QtGui.QPen(QtCore.Qt.NoPen)
            if f["cor"]:
                caneta = QtGui.QPen(QtGui.QColor(f["cor"]), f["espessura"] * e)
                if f["tracejada"]:
                    caneta.setStyle(QtCore.Qt.DashLine)
            cena.addPath(caminho, caneta, QtGui.QBrush(QtGui.QColor(f["cheio"])) if f["cheio"] else QtGui.QBrush())
        for r in desenho["rotulos"]:
            self._texto(cena, r)
        self._regioes = desenho["regioes"]
        folga = 5 * e

        def retangulo(limites):
            x0, y0, x1, y1 = limites
            return QtCore.QRectF(x0 - folga, -y1 - folga, x1 - x0 + 2 * folga, y1 - y0 + 2 * folga)

        cena.setSceneRect(retangulo(regras.limites(desenho)))
        self._frontal = retangulo(desenho["frontal"])
        self._marca = None
        self.marcar(selecionado)
        if not self._mexeu:
            self.enquadrar()

    @staticmethod
    def _texto(cena, r):
        fonte = QtGui.QFont("Sans Serif")
        fonte.setPixelSize(100)  # grande, e reduzida pela transformação: a cena está em mm
        fonte.setBold(r["negrito"])
        item = cena.addSimpleText(r["texto"], fonte)
        item.setBrush(QtGui.QBrush(QtGui.QColor(r["cor"])))
        medidas = QtGui.QFontMetricsF(fonte)
        largura = item.boundingRect().width()
        desloca = {"middle": -largura / 2, "end": -largura}.get(r["ancora"], 0.0)
        t = QtGui.QTransform()
        t.translate(r["x"], -r["y"])
        t.rotate(-r["angulo"])
        fator = r["altura"] / 100.0
        t.scale(fator, fator)
        t.translate(desloca, -medidas.ascent())
        item.setTransform(t)

    def marcar(self, dispositivo):
        """Contorno azul no dispositivo escolhido na lista."""
        if self._marca is not None:
            self.scene().removeItem(self._marca)
            self._marca = None
        for nome, x0, y0, x1, y1 in self._regioes:
            if nome == dispositivo:
                caneta = QtGui.QPen(QtGui.QColor(COR_SELECAO), 3)
                caneta.setCosmetic(True)
                self._marca = self.scene().addRect(x0, -y1, x1 - x0, y1 - y0, caneta)

    def enquadrar(self, so_o_quadro=None):
        """Mostra tudo ou só a vista frontal; continua assim até o usuário aproximar com a roda do mouse."""
        if so_o_quadro is not None:
            self.so_o_quadro = so_o_quadro
        self._mexeu = False
        self.fitInView(self._frontal if self.so_o_quadro and self._frontal else self.sceneRect(),
                       QtCore.Qt.KeepAspectRatio)

    def aproximar(self, fator):
        self._mexeu = True
        self.scale(fator, fator)

    def wheelEvent(self, evento):
        self.aproximar(1.2 if evento.angleDelta().y() > 0 else 1 / 1.2)

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if not self._mexeu:
            self.enquadrar()

    def mousePressEvent(self, evento):
        self._clique = evento.pos()
        super().mousePressEvent(evento)

    def mouseReleaseEvent(self, evento):
        super().mouseReleaseEvent(evento)
        if self._clique is not None and (evento.pos() - self._clique).manhattanLength() < 4:
            ponto = self.mapToScene(evento.pos())
            nome = self.dispositivo_em(ponto.x(), -ponto.y())
            if nome:
                self.escolhido.emit(nome)
        self._clique = None

    def dispositivo_em(self, x, y):
        return next((nome for nome, x0, y0, x1, y1 in self._regioes if x0 <= x <= x1 and y0 <= y <= y1), "")


class DetalheQuadroDialog(QtWidgets.QDialog):
    """Edita a montagem do quadro e a apresentação do detalhe dele.

    Args:
        dados: {'sigla', 'quadro' (linha 3 da planilha, completa), 'circuitos', 'altura_montagem'}.
        config: ``core.quadro_3d.configuracao`` gravada na planilha (dicionário).
        nova: True na primeira vez (sugere a folha própria).
    """

    def __init__(self, dados, config=None, nova=False, parent=None):
        super().__init__(parent)
        self._dados = dict(dados)
        self._config = quadro_3d.configuracao(config)
        if nova:
            self._config["folha"] = regras.FOLHA_PADRAO
        self._montando = True
        self._dispositivos = []
        self._destinos = {quadro_3d.rotulo_do_circuito(c): str(c.get("Destino", "")) for c in dados["circuitos"]}
        self.setWindowTitle(f"Detalhe do quadro {dados.get('sigla', '')}".strip())
        self.resize(1180, 720)
        layout = QtWidgets.QVBoxLayout(self)
        divisor = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        layout.addWidget(divisor, 1)
        self.abas = QtWidgets.QTabWidget()
        self.abas.addTab(self._aba_montagem(), "Montagem")
        self.abas.addTab(self._aba_apresentacao(), "Apresentação na folha")
        divisor.addWidget(self.abas)
        direita = QtWidgets.QWidget()
        coluna = QtWidgets.QVBoxLayout(direita)
        coluna.setContentsMargins(0, 0, 0, 0)
        self.previa = Previa()
        self.previa.escolhido.connect(self._escolher)
        coluna.addWidget(self.previa, 1)
        barra = QtWidgets.QHBoxLayout()
        for texto, acao in (("−", lambda: self.previa.aproximar(1 / 1.25)), ("+", lambda: self.previa.aproximar(1.25)),
                            ("Ver o quadro", lambda: self.previa.enquadrar(True)),
                            ("Ver tudo", lambda: self.previa.enquadrar(False))):
            botao = QtWidgets.QPushButton(texto)
            botao.setAutoDefault(False)
            botao.clicked.connect(lambda *_, a=acao: a())
            barra.addWidget(botao)
        self.situacao = QtWidgets.QLabel()
        self.situacao.setWordWrap(True)
        barra.addWidget(self.situacao, 1)
        coluna.addLayout(barra)
        divisor.addWidget(direita)
        divisor.setStretchFactor(0, 0)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([400, 780])
        botoes = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        botoes.button(QtWidgets.QDialogButtonBox.Ok).setText("Gerar detalhe")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addWidget(botoes)
        self._montando = False
        self.atualizar()
        # na montagem, o quadro de perto; na apresentação, a folha inteira
        self.abas.currentChanged.connect(lambda aba: self.previa.enquadrar(aba == 0))

    # --- abas -------------------------------------------------------------------------------------------

    def _ligar(self, campo):
        """Refaz a prévia quando o campo muda."""
        for nome in ("valueChanged", "currentIndexChanged", "toggled", "textChanged", "currentTextChanged"):
            sinal = getattr(campo, nome, None)
            if sinal is not None:
                sinal.connect(lambda *_: self.atualizar())
                break
        return campo

    def _medida(self, chave, maximo, dica):
        campo = QtWidgets.QSpinBox()
        campo.setRange(0, maximo)
        campo.setSingleStep(10)
        campo.setSuffix(" mm")
        campo.setSpecialValueText("Automática")
        campo.setValue(int(self._config[chave]))
        campo.setToolTip(dica)
        campo.setKeyboardTracking(False)
        return self._ligar(campo)

    def _lista(self, opcoes, atual, dica="", editavel=False):
        """Combo de (texto, valor)."""
        combo = QtWidgets.QComboBox()
        for texto, valor in opcoes:
            combo.addItem(texto, valor)
        combo.setToolTip(dica)
        if editavel:
            combo.setEditable(True)
            combo.setCurrentText(str(atual))
            combo.currentTextChanged.connect(lambda *_: self.atualizar())
            return combo
        combo.setCurrentIndex(max(0, combo.findData(atual)))
        return self._ligar(combo)

    def _aba_montagem(self):
        aba = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(aba)
        form = QtWidgets.QFormLayout()
        self.barramento = self._lista([(t, t) for t in TIPOS_BARRAMENTO], tipo_barramento(self._dados["quadro"]),
                                      "Pente: disjuntores em fileiras, ligados por cima. Espinha de peixe: barras no "
                                      "centro e disjuntores dos dois lados. Fica gravado na planilha do quadro")
        form.addRow("Barramento:", self.barramento)
        layout.addLayout(form)
        ajuda = QtWidgets.QLabel("Dispositivos na ordem de montagem. Arraste ou use os botões; clique num deles na "
                                 "prévia para achá-lo aqui.")
        ajuda.setWordWrap(True)
        layout.addWidget(ajuda)
        self.lista = QtWidgets.QListWidget()
        self.lista.setDragDropMode(QtWidgets.QAbstractItemView.InternalMove)
        self.lista.setAlternatingRowColors(True)
        self.lista.model().rowsMoved.connect(lambda *_: QtCore.QTimer.singleShot(0, self._ordem_da_lista))
        self.lista.currentRowChanged.connect(lambda *_: self._mudou_a_escolha())
        layout.addWidget(self.lista, 1)
        linha = QtWidgets.QGridLayout()
        self.subir = QtWidgets.QPushButton("▲ Antes")
        self.descer = QtWidgets.QPushButton("▼ Depois")
        self.quebra = QtWidgets.QPushButton("Nova fileira aqui")
        self.lado = QtWidgets.QPushButton("Trocar de lado")
        self.restaurar = QtWidgets.QPushButton("Ordem automática")
        self.quebra.setCheckable(True)
        self.quebra.setToolTip("O dispositivo escolhido começa uma fileira nova")
        self.lado.setToolTip("Espinha de peixe: leva o disjuntor para o outro lado das barras")
        self.restaurar.setToolTip("Volta à ordem, às fileiras e aos lados que a bancada escolhe")
        for n, (botao, acao) in enumerate(((self.subir, lambda: self._mover(-1)), (self.descer, lambda: self._mover(1)),
                                           (self.quebra, self._alternar_quebra), (self.lado, self._trocar_lado),
                                           (self.restaurar, self._restaurar))):
            botao.setAutoDefault(False)
            botao.clicked.connect(lambda *_, a=acao: a())
            linha.addWidget(botao, n // 2, n % 2)
        layout.addLayout(linha)
        caixa = QtWidgets.QGroupBox("Caixa")
        form = QtWidgets.QFormLayout(caixa)
        self.por_fileira = self._lista([(AUTOMATICO, 0)] + [(f"{n} módulos", n) for n in (8, 12, 16, 18, 24, 36)],
                                       self._config["modulos_por_fileira"], "Largura útil de cada fileira DIN")
        self.fileiras = QtWidgets.QSpinBox()
        self.fileiras.setRange(0, 20)
        self.fileiras.setSpecialValueText("As necessárias")
        self.fileiras.setValue(self._config["fileiras"])
        self.fileiras.setToolTip("Fileiras da caixa no barramento tipo pente (as que sobram ficam livres)")
        self._ligar(self.fileiras)
        self.largura = self._medida("largura", 3000, "Largura da caixa escolhida; nunca menor que a da montagem")
        self.altura = self._medida("altura", 3000, "Altura da caixa escolhida; nunca menor que a da montagem")
        self.profundidade = self._medida("profundidade", 1000, "Profundidade da caixa escolhida")
        self.instalacao = self._lista([(t, t) for t in quadro_3d.INSTALACOES], self._config["instalacao"],
                                      "Embutida na parede ou de sobrepor (aparece no corte)")
        self.porta = self._lista([(t, t) for t in quadro_3d.PORTAS], self._config["porta"])
        self.ip = self._lista([(t, t) for t in regras.GRAUS_DE_PROTECAO], self._config["ip"],
                              "Grau de proteção do invólucro; em branco, não sai no detalhe", editavel=True)
        for rotulo, campo in (("Por fileira:", self.por_fileira), ("Fileiras:", self.fileiras),
                              ("Largura:", self.largura), ("Altura:", self.altura),
                              ("Profundidade:", self.profundidade), ("Instalação:", self.instalacao),
                              ("Porta:", self.porta), ("Proteção (IP):", self.ip)):
            form.addRow(rotulo, campo)
        layout.addWidget(caixa)
        return aba

    def _aba_apresentacao(self):
        aba = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(aba)
        form = QtWidgets.QFormLayout()
        escalas = sorted(set(regras.ESCALAS) | {self._config["escala"] or regras.ESCALA_PADRAO})
        self.escala = self._lista([(f"1:{n}", n) for n in escalas], self._config["escala"] or regras.ESCALA_PADRAO,
                                  "Escala do desenho na folha; os textos saem do mesmo tamanho em todas")
        self.folha = self._lista([(texto, chave) for chave, texto in regras.FOLHAS.items()], self._config["folha"])
        self.cores = self._lista([("Colorido", True), ("Preto e branco", False)], self._config["cores"])
        form.addRow("Escala:", self.escala)
        form.addRow("Folha:", self.folha)
        form.addRow("Cores:", self.cores)
        layout.addLayout(form)
        grupo = QtWidgets.QGroupBox("O que sai no detalhe, além da vista frontal")
        coluna = QtWidgets.QVBoxLayout(grupo)
        self.partes = {}
        for chave, texto in (("corte", "Corte A-A"), ("vista_porta", "Porta (com a sigla e a advertência)"),
                             ("dados", "Dados do quadro"), ("circuitos", "Relação de circuitos com a posição"),
                             ("componentes", "Lista de componentes"), ("com_notas", "Notas")):
            caixa = QtWidgets.QCheckBox(texto)
            caixa.setChecked(self._config[chave])
            self._ligar(caixa)
            coluna.addWidget(caixa)
            self.partes[chave] = caixa
        layout.addWidget(grupo)
        layout.addWidget(QtWidgets.QLabel("Notas (uma por linha; em branco, as da bancada, em cinza):"))
        self.notas = QtWidgets.QPlainTextEdit()
        self.notas.setPlainText(self._config["notas"])
        self._ligar(self.notas)
        layout.addWidget(self.notas, 1)
        self.editar_notas = QtWidgets.QPushButton("Editar as notas da bancada")
        self.editar_notas.setAutoDefault(False)
        self.editar_notas.setToolTip("Copia as notas da bancada para o campo, para você mudar o texto")
        self.editar_notas.clicked.connect(lambda *_: self.notas.setPlainText(self.notas.placeholderText()))
        layout.addWidget(self.editar_notas)
        return aba

    # --- edição da ordem --------------------------------------------------------------------------------

    def _escolhido(self):
        item = self.lista.currentItem()
        return item.data(QtCore.Qt.UserRole) if item is not None else ""

    def _dispositivo(self, nome):
        return next((d for d in self._dispositivos if d["id"] == nome), None)

    def _escolher(self, nome):
        for n in range(self.lista.count()):
            if self.lista.item(n).data(QtCore.Qt.UserRole) == nome:
                self.abas.setCurrentIndex(0)
                self.lista.setCurrentRow(n)
                return

    def _mudou_a_escolha(self):
        nome = self._escolhido()
        d = self._dispositivo(nome)
        self.previa.marcar(nome)
        self.subir.setEnabled(self.lista.currentRow() > 0)
        self.descer.setEnabled(0 <= self.lista.currentRow() < self.lista.count() - 1)
        self.quebra.setEnabled(d is not None and not d["lado"])
        self.quebra.setChecked(nome in self._config["quebras"])
        self.lado.setEnabled(d is not None and bool(d["lado"]))

    def _ordem_da_lista(self):
        self._config["ordem"] = [self.lista.item(n).data(QtCore.Qt.UserRole) for n in range(self.lista.count())]
        self.atualizar()

    def _mover(self, passo):
        linha = self.lista.currentRow()
        destino = linha + passo
        if linha < 0 or not 0 <= destino < self.lista.count():
            return
        ids = [self.lista.item(n).data(QtCore.Qt.UserRole) for n in range(self.lista.count())]
        ids.insert(destino, ids.pop(linha))
        self._config["ordem"] = ids
        self.atualizar()

    def _alternar_quebra(self):
        nome = self._escolhido()
        if not nome:
            return
        quebras = self._config["quebras"]
        self._config["quebras"] = [q for q in quebras if q != nome] if nome in quebras else quebras + [nome]
        self.atualizar()

    def _trocar_lado(self):
        d = self._dispositivo(self._escolhido())
        if d is not None and d["lado"]:
            self._config["lados"] = dict(self._config["lados"], **{d["id"]: "D" if d["lado"] == "E" else "E"})
            self.atualizar()

    def _restaurar(self):
        self._config.update(ordem=[], quebras=[], lados={})
        self.atualizar()

    # --- prévia -----------------------------------------------------------------------------------------

    def _quadro(self):
        return dict(self._dados["quadro"], tipo_barramento=self.barramento.currentData())

    def get_config(self):
        config = dict(self._config, modulos_por_fileira=self.por_fileira.currentData(), fileiras=self.fileiras.value(),
                      largura=self.largura.value(), altura=self.altura.value(), profundidade=self.profundidade.value(),
                      instalacao=self.instalacao.currentData(), porta=self.porta.currentData(),
                      ip=self.ip.currentText().strip(), escala=self.escala.currentData(), folha=self.folha.currentData(),
                      cores=self.cores.currentData(), notas=self.notas.toPlainText().strip())
        config.update({chave: caixa.isChecked() for chave, caixa in self.partes.items()})
        return quadro_3d.configuracao(config)

    def atualizar(self):
        """Refaz a montagem, a lista e a prévia com o que está nos campos."""
        if self._montando:
            return
        config = self.get_config()
        montagem = quadro_3d.montar(self._quadro(), self._dados["circuitos"], config)
        desenho = regras.desenho(dict(self._dados, quadro=self._quadro(), montagem=montagem))
        self._dispositivos = montagem["dispositivos"]
        escolhido = self._escolhido()
        self.lista.blockSignals(True)
        self.lista.clear()
        for d in self._dispositivos:
            texto = f"{d['posicao']}  ·  {self._nome(d)}"
            if d["id"] in config["quebras"] and not d["lado"]:
                texto = f"↵ {texto}"
            item = QtWidgets.QListWidgetItem(texto)
            item.setData(QtCore.Qt.UserRole, d["id"])
            self.lista.addItem(item)
            if d["id"] == escolhido:
                self.lista.setCurrentItem(item)
        self.lista.blockSignals(False)
        pente = montagem["tipo_barramento"] != ESPINHA
        self.fileiras.setEnabled(pente)
        self.lado.setVisible(not pente)
        self.notas.setPlaceholderText("\n".join(regras.notas_padrao(montagem, self._dados.get("altura_montagem"))))
        self.notas.setEnabled(config["com_notas"])
        self.editar_notas.setEnabled(config["com_notas"])
        self.previa.desenhar(desenho, escolhido)
        self._mudou_a_escolha()
        self.situacao.setText(self._texto_da_situacao(montagem, desenho, config))

    def _nome(self, d):
        """O dispositivo na lista: o circuito com o destino e o disjuntor, ou o que o DR protege."""
        if d["tipo"] == "disjuntor":
            return f"{', '.join(d['circuitos'])}  {d['especificacao']}  {self._destinos.get(d['circuitos'][0], '')}".rstrip()
        if d["tipo"] == "dr":
            return f"{d['especificacao']}  ({', '.join(d['circuitos'])})"
        return {"geral": "Geral  ", "idr": "IDR geral  "}.get(d["tipo"], "") + d["especificacao"]

    def _texto_da_situacao(self, montagem, desenho, config):
        largura, prof, altura = montagem["dimensoes"]
        x0, y0, x1, y1 = regras.limites(desenho)
        cabe = regras.formato_que_cabe((x1 - x0, y1 - y0), config["escala"], f"DT-01 - Quadro {self._dados['sigla']}")
        texto = (f"Caixa de {largura:.0f} x {altura:.0f} x {prof:.0f} mm, {montagem['modulos']} módulos. No papel, "
                 f"{(x1 - x0) / config['escala']:.0f} x {(y1 - y0) / config['escala']:.0f} mm: cabe num {cabe}.")
        avisos = list(desenho["avisos"])
        if config["folha"] in regras_folhas.FORMATOS and list(regras_folhas.FORMATOS).index(cabe) < list(
                regras_folhas.FORMATOS).index(config["folha"]):
            avisos.append(f"Não cabe na folha {config['folha']} nesta escala: use a {cabe} ou uma escala menor")
        return "\n".join([texto] + [f"Atenção: {a}." for a in avisos])

    def get_dados(self):
        return {"config": self.get_config(), "tipo_barramento": self.barramento.currentData()}

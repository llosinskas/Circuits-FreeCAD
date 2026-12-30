"""Vista GPU (protótipo): aba do FreeCAD que mostra o modelo desenhado pela placa de vídeo com o wgpu.

Sem ferramenta: o clique seleciona a face, a aresta ou o vértice (de novo, o objeto inteiro; Ctrl soma), e arrastar um
objeto selecionado com o botão esquerdo o move, com snap. Arrastar fora dele desenha a área de seleção (com o botão
"Selecionar área" ou Shift+B nos estilos de navegação em que o esquerdo gira a vista). Tudo o mais é a navegação do FreeCAD, no estilo do usuário, e
o cubo dele (``navegacao_gpu``).
Com uma ferramenta esperando o mouse (inserção de símbolos, Draft, ambientes), o botão esquerdo e o movimento vão
para ela pela ``ponte_gpu``.
Este módulo só pode ser importado com os pacotes de ``services.dependencias.VISTA_GPU`` instalados.
"""
import statistics
import time

import FreeCAD as App
import FreeCADGui as Gui
import numpy as np

from freecad.Circuits.core import cena_gpu as regras, manipulacao_gpu, selecao_gpu
from freecad.Circuits.qt import QtCore, QtGui, QtWidgets
from freecad.Circuits.services import alinhamento, andamento, cena_gpu, manipulacao, render_gpu
from freecad.Circuits.UI import navegacao_gpu, ponte_gpu, snap_conexao
from freecad.Circuits.UI.dialogs.ComponentInserter import ComponentInsertionMode

MEDIDAS_ATLAS = ((2048, 48), (4096, 48), (4096, 32), (4096, 22))  # (largura da imagem, altura das letras) [px]
ALTURA_MAXIMA_ATLAS = 8192
ESPERA_MS = 300  # depois de uma mudança no documento
ESPERA_REALCE_MS = 30
ESPERA_FERRAMENTA_MS = 80  # de quanto em quanto tempo olha a ferramenta ativa e a câmera da vista normal
ESPERA_NAVEGACAO_MS = 16  # enquanto a vista gira sozinha (cubo, animação)
PARADA_NAVEGACAO = 30  # tantas esperas sem mudança encerram o acompanhamento
ESPERA_DA_ARVORE_S = 1.0
FOLGA_CLIQUE_PX = 4
# a partir do 26.3 a vista normal junta os movimentos do mouse e só os entrega à ferramenta no quadro seguinte
VERSAO_QUE_JUNTA, ESPERA_MOVIMENTO_MS = 26, 15
COR_AREA_DENTRO, COR_AREA_TOCA = (30, 100, 220), (30, 150, 60)
FUNDO = (0.95, 0.96, 0.98, 1.0)
QUADROS_COMPARACAO = 40
_janelas = {}


def fonte_do_atlas(nome, pixels):
    """``QFont`` do nome usado nos textos: a família e, se for o caso, ``|negrito``."""
    familia, _, peso = nome.partition("|")
    fonte = QtGui.QFont()
    if familia:
        fonte.setFamily(familia)
    fonte.setPixelSize(pixels)
    fonte.setBold(peso == "negrito")
    return fonte


def desenhar_atlas(textos):
    """Imagem de 8 bits com cada texto diferente uma vez só, as medidas para ``retangulos_dos_textos`` e a altura
    das letras nela. Com muito texto, a imagem cresce e depois as letras diminuem, até caber (``MEDIDAS_ATLAS``)."""
    chaves = sorted({(t["fonte"], linha) for t in textos for linha in t["linhas"] if linha.strip()})
    for largura, pixels in MEDIDAS_ATLAS:
        fontes, tamanhos = {}, []
        for nome in {nome for nome, _ in chaves}:
            fonte = fonte_do_atlas(nome, pixels)
            fontes[nome] = (fonte, QtGui.QFontMetricsF(fonte))
        for nome, linha in chaves:
            metrica = fontes[nome][1]
            tamanhos.append((int(metrica.horizontalAdvance(linha)) + 2, int(metrica.ascent() + metrica.descent()) + 2))
        maximo = largura - 2 * regras.FOLGA_ATLAS
        estreitos = all(w <= maximo for w, _ in tamanhos)
        tamanhos = [(min(w, maximo), h) for w, h in tamanhos]
        lugares, (largura, altura) = regras.arrumar_atlas(tamanhos, largura)
        if estreitos and altura <= ALTURA_MAXIMA_ATLAS:
            break
    altura = min(altura, ALTURA_MAXIMA_ATLAS)
    imagem = QtGui.QImage(largura, altura, QtGui.QImage.Format_RGB32)
    imagem.fill(QtGui.QColor(0, 0, 0))
    pintor, medidas = QtGui.QPainter(imagem), {}
    pintor.setPen(QtGui.QColor(255, 255, 255))
    pintor.setRenderHint(QtGui.QPainter.TextAntialiasing)
    for (nome, linha), (x, y), (w, h) in zip(chaves, lugares, tamanhos):
        if y + h > altura:
            continue  # não coube: fica sem o texto
        fonte, metrica = fontes[nome]
        pintor.setFont(fonte)
        pintor.drawText(QtCore.QPointF(x + 1, y + 1 + metrica.ascent()), linha)
        medidas[nome, linha] = (float(w), float(h), 1.0 + metrica.ascent(),
                                (x / largura, y / altura, (x + w) / largura, (y + h) / altura))
    pintor.end()
    dados = np.frombuffer(bytes(imagem.constBits()), "u1").reshape(altura, imagem.bytesPerLine())
    return dados[:, :largura * 4:4].copy(), medidas, pixels


def _com_o_que_tem_dentro(obj):
    saida = [obj]
    for filho in getattr(obj, "Group", ()):
        saida += _com_o_que_tem_dentro(filho)
    return saida


class _Quadro(QtWidgets.QWidget):
    """Mostra a imagem que a placa de vídeo desenhou, pela pintura normal do Qt.

    Se a placa desenhasse direto na tela, o quadro seria uma janela do sistema, e os painéis flutuantes do FreeCAD 1.1
    mostrariam embaixo deles a vista normal no lugar dele.
    """

    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.setAttribute(QtCore.Qt.WA_OpaquePaintEvent, True)

    def paintEvent(self, _evento):  # noqa: N802
        if self.janela._fechada or self.janela.desenhista.cena is None:
            return
        imagem, _dados = self.janela.imagem()
        pintor = QtGui.QPainter(self)
        pintor.drawImage(0, 0, imagem)
        if self.janela._area is not None:
            tocar = self.janela._area_toca()
            cor = QtGui.QColor(*(COR_AREA_TOCA if tocar else COR_AREA_DENTRO))
            pintor.setPen(QtGui.QPen(cor, 1, QtCore.Qt.DashLine if tocar else QtCore.Qt.SolidLine))
            cor.setAlpha(40)
            pintor.setBrush(cor)
            pintor.drawRect(QtCore.QRectF(*(QtCore.QPointF(*p) for p in self.janela._area)).normalized())
        if self.janela._nome_snap:
            self._escrever_snap(pintor, *self.janela._nome_snap)
        pintor.end()

    def _escrever_snap(self, pintor, nome, cursor):
        medida = pintor.fontMetrics()
        largura, altura = medida.horizontalAdvance(nome) + 10, medida.height() + 4
        x, y = manipulacao_gpu.lugar_do_nome(cursor, (largura, altura), (self.width(), self.height()))
        cor = QtGui.QColor(*(int(255 * v) for v in manipulacao_gpu.COR_SNAP))
        pintor.fillRect(QtCore.QRectF(x, y, largura, altura), cor)
        pintor.setPen(QtGui.QColor(255, 255, 255))
        pintor.drawText(QtCore.QPointF(x + 5, y + 2 + medida.ascent()), nome)


class Janela(QtWidgets.QWidget):
    """Uma por documento."""

    def __init__(self, doc):
        super().__init__()
        self.aba = None  # QMdiSubWindow, criada na primeira vez que aparece
        # guardada: quando o PySide descarta a área pedida pela aba, dá a própria aba por apagada
        self.area = Gui.getMainWindow().findChild(QtWidgets.QMdiArea)
        self.doc, self.nome_doc = doc, doc.Name
        self.setWindowTitle(f"Vista GPU (teste) - {doc.Label}")
        self.leitor, self.camera = cena_gpu.Leitor(doc), regras.Camera()
        self._sujos, self._tudo, self._aparencia, self._fechada = set(), False, False, False
        self._textos_do_atlas = None
        self._cursor = None
        self._clique = None  # onde o botão esquerdo foi apertado, enquanto ainda pode ser um clique
        self._navegando = False  # botão apertado que pertence à navegação
        self._area = None  # [(x, y) do começo, (x, y) do cursor] da área de seleção sendo desenhada
        self._marcando = True  # falso enquanto muitos objetos entram na seleção de uma vez
        self.ponte = ponte_gpu.Ponte(doc.Name)
        self._apontado = (None, "")  # (nome do objeto, elemento) realçado sob o cursor
        self._agarrado = self._arraste = None  # objeto selecionado sob o clique; movimento em andamento
        self._levados = []  # [(peça da cena, base do objeto)] do que está sendo movido
        self._na_mao, self._peca_na_mao = (), None  # nomes do objeto em inserção: fora da cena, desenhado por cima
        self._havia_ferramenta, self._camera_posta = False, None
        self._selecionou_em = -ESPERA_DA_ARVORE_S  # hora da última mudança na seleção
        self._clique_na_ferramenta = False  # o botão foi apertado nela e ainda não foi solto
        self._cursor_na_ferramenta, self._nome_snap = None, None  # (x, y); (nome, (x, y)) escrito ao lado do cursor
        self._invadida, self._perdidos = None, []  # vista normal que a árvore pôs na frente; o mouse que caiu nela
        self.tempos = {}

        self.desenhista = render_gpu.Desenhista("bgra8unorm")
        self.canvas = _Quadro(self)
        self.canvas.setMouseTracking(True)
        self.canvas.setMinimumSize(320, 240)
        self.canvas.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.navegacao = navegacao_gpu.Navegacao(self.canvas, self.area, FUNDO)
        self.navegacao.area.installEventFilter(self)
        self.canvas.installEventFilter(self)

        barra = QtWidgets.QHBoxLayout()
        for rotulo, acao, dica in (
                ("Ver tudo", lambda: self.mostrar(None), "Enquadra o modelo inteiro"),
                ("Atualizar", self.recarregar, "Lê o documento inteiro de novo"),
                ("Comparar", self.comparar, "Gira o modelo aqui e na vista normal e compara o tempo de cada quadro")):
            botao = QtWidgets.QPushButton(rotulo)
            botao.setToolTip(dica)
            botao.setFocusPolicy(QtCore.Qt.NoFocus)
            botao.clicked.connect(lambda *_, f=acao: f())
            barra.addWidget(botao)
        self.botao_area = QtWidgets.QPushButton("Selecionar área")
        self.botao_area.setCheckable(True)
        self.botao_area.setFocusPolicy(QtCore.Qt.NoFocus)
        self.botao_area.setToolTip("Arraste um retângulo (Shift+B): da esquerda para a direita, só o que está inteiro "
                                   "dentro; da direita para a esquerda, tudo o que ele toca. Ctrl soma à seleção")
        barra.addWidget(self.botao_area)
        barra.addStretch(1)
        self.situacao = QtWidgets.QLabel()
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addLayout(barra)
        layout.addWidget(self.canvas, 1)
        layout.addWidget(self.situacao)

        self._espera = QtCore.QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.timeout.connect(self.atualizar)
        self._espera_realce = QtCore.QTimer(self)
        self._espera_realce.setSingleShot(True)
        self._espera_realce.timeout.connect(self._realcar)

        self._espera_movimento = QtCore.QTimer(self)
        self._espera_movimento.setSingleShot(True)
        self._espera_movimento.timeout.connect(self._movimento_entregue)
        self._junta_movimentos = int(App.Version()[0]) >= VERSAO_QUE_JUNTA

        self._ronda = QtCore.QTimer(self)
        self._ronda.timeout.connect(self._rondar)
        self._ronda.start(ESPERA_FERRAMENTA_MS)

        self._parada, self._navegacao_em = 0, None
        self._segue = QtCore.QTimer(self)
        self._segue.timeout.connect(self._seguir_navegacao)

        self.recarregar(enquadrar=True)
        self._observador = _Observador(self)
        App.addDocumentObserver(self._observador)
        self._observador_da_vista = _ObservadorDaVista(self)
        Gui.addDocumentObserver(self._observador_da_vista)
        Gui.Selection.addObserver(self._observador)

    # --- cena -----------------------------------------------------------------------------------
    def _tamanho(self):
        escala = self.canvas.devicePixelRatioF()
        return (max(int(self.canvas.width() * escala), 1), max(int(self.canvas.height() * escala), 1)), escala

    def _limites(self):
        centro = self.desenhista.cena["centro"]
        return [tuple(v - c for v, c in zip(ponto, centro)) for ponto in self.desenhista.cena["limites"]]

    def _montar(self):
        inicio = time.perf_counter()
        for nome in self._na_mao:
            self.leitor.pecas.pop(nome, None)
            self.leitor.textos.pop(nome, None)
        textos = list(self.leitor.textos.values())
        usados = {(t["fonte"], linha) for t in textos for linha in t["linhas"]}
        if self._textos_do_atlas is None or not usados <= self._textos_do_atlas:
            imagem, self._medidas, self._pixels = desenhar_atlas(textos)
            self.desenhista.carregar_atlas(imagem)
            self._textos_do_atlas = usados
        antigo = self.desenhista.cena["centro"] if self.desenhista.cena else None
        cena = regras.montar(self.leitor.todas(),
                             regras.retangulos_dos_textos(textos, self._medidas, self._pixels))
        self.desenhista.carregar(cena, len(self.leitor.nomes) - 1)
        if antigo is not None:  # o centro dos blocos mudou: a câmera continua olhando para o mesmo lugar
            passo = np.array(antigo) - np.array(cena["centro"])
            self.camera.centro = self.camera.centro + passo
            minimo, maximo = (np.array(v) for v in self._limites())
            self.camera.abranger(minimo, maximo)
        self._apontar()  # o elemento apontado pode ter mudado de lugar ou de número
        self.tempos["montar"] = time.perf_counter() - inicio
        self._marcar_selecao()
        self.canvas.update()

    def recarregar(self, enquadrar=False):
        """Lê o documento inteiro."""
        inicio = time.perf_counter()
        self._sujos, self._tudo = set(), False
        self.leitor.ler()
        self.tempos["ler"] = time.perf_counter() - inicio
        self._montar()
        if enquadrar:
            (largura, altura), _ = self._tamanho()
            self.camera.enquadrar(self._limites(), largura / altura)
        self.situacao.setText(self.resumo())

    def resumo(self):
        cena = self.desenhista.cena
        falhas = f" {len(self.leitor.falhas)} objeto(s) não puderam ser lidos." if self.leitor.falhas else ""
        objetos = len(self.leitor.pecas) + len(self.leitor.textos)
        return (f"{objetos} objetos, {len(cena['indices']) // 3} triângulos e {len(cena['linhas'])} linhas em {self.desenhista.adaptador.info['device']} "
                f"({self.desenhista.adaptador.info['backend_type']}).{falhas}")

    def mostrar(self, vista):
        if vista:
            self.camera.vista(vista)
        (largura, altura), _ = self._tamanho()
        self.camera.enquadrar(self._limites(), largura / altura)
        self.canvas.update()

    def imagem(self):
        """A cena na vista atual, no tamanho do quadro."""
        tamanho, escala = self._tamanho()
        dados = self.desenhista.imagem(self.camera, tamanho, escala=escala, fundo=FUNDO)
        imagem = QtGui.QImage(dados.data, tamanho[0], tamanho[1], 4 * tamanho[0], QtGui.QImage.Format_RGB32)
        imagem.setDevicePixelRatio(escala)
        return imagem, dados  # os dados precisam durar tanto quanto a imagem

    # --- documento e seleção ----------------------------------------------------------------------
    def agendar(self, nome=None, tudo=False, aparencia=False):
        if nome:
            self._sujos.add(nome)
        self._aparencia = self._aparencia or aparencia
        self._tudo = self._tudo or tudo
        if not self._espera.isActive():  # sem recomeçar a contagem: mudanças seguidas não adiam sem fim
            self._espera.start(ESPERA_MS)

    def atualizar(self):
        """Depois das mudanças: lê de novo só os objetos mudados (ou tudo, se um grupo mudou)."""
        if self._fechada:
            return
        if andamento.rodando():  # um comando está no meio: espera ele acabar
            self._espera.start(ESPERA_MS)
            return
        if self._aparencia and not self._tudo:
            self._sujos |= self.leitor.mudaram_de_aparencia()
        self._aparencia = False
        if self._tudo or self.leitor.grupo_mudou(self._sujos):
            self.recarregar()
        elif self._sujos:
            nomes, self._sujos = self._sujos, set()
            inicio = time.perf_counter()
            self.leitor.ler(nomes)
            self.tempos["ler"] = time.perf_counter() - inicio
            self._montar()

    def _marcar_selecao(self):
        if not self._marcando:
            return
        escolhidos = self._selecao()
        self.desenhista.marcar([self.leitor.numeros[nome] for nome, elementos in escolhidos.items()
                                if not elementos and nome in self.leitor.numeros], render_gpu.SELECIONADO)
        self._destacar([(nome, e) for nome, elementos in escolhidos.items() for e in elementos],
                       render_gpu.SELECIONADO, selecao_gpu.COR_SELECAO)
        self.canvas.update()

    def _selecao(self):
        """{nome do objeto: [faces, arestas e vértices selecionados]}; a lista vazia é o objeto inteiro."""
        saida = {}
        for item in Gui.Selection.getSelectionEx(self.nome_doc):
            if item.Object is not None and item.Object.Document.Name == self.nome_doc:
                saida[item.ObjectName] = [n for n in item.SubElementNames if n]
        return saida

    def _objetos_selecionados(self):
        return [self.doc.getObject(nome) for nome in self._selecao()]

    def _destacar(self, itens, estado, cor):
        pecas = [(peca, elemento) for nome, elemento in itens for peca in self.leitor.pecas.get(nome, ())]
        self.desenhista.destacar(*selecao_gpu.destaque(pecas, cor, self.desenhista.cena["centro"]), estado)

    def objeto_em(self, x, y):
        """Objeto do documento no ponto da janela (pixels do Qt), ou None."""
        tamanho, escala = self._tamanho()
        numero = self.desenhista.objeto_em(self.camera, x * escala, y * escala, tamanho, escala)
        nome = self.leitor.nomes[numero] if numero < len(self.leitor.nomes) else None
        return self.doc.getObject(nome) if nome else None

    def elemento_em(self, x, y):
        """(objeto ou None, "Face1", "Edge1", "Vertex1" ou "" para o objeto inteiro, ponto global ou None)."""
        obj = self.objeto_em(x, y)
        pecas = self.leitor.pecas.get(obj.Name, ()) if obj is not None else ()
        achado = None
        if len(pecas) == 1:
            largura, altura = max(self.canvas.width(), 1), max(self.canvas.height(), 1)
            achado = selecao_gpu.elemento(pecas[0], self.camera, self.desenhista.cena["centro"], 2.0 * x / largura - 1.0,
                                          1.0 - 2.0 * y / altura, largura / altura, self._mm_por_px())
        return (obj, *achado) if achado else (obj, "", None)

    def _realcar(self):
        if self._fechada or self._cursor is None or self._navegando or self._havia_ferramenta:
            return
        obj, elemento, _ponto = self.elemento_em(*self._cursor)
        if self._apontar(obj.Name if obj else None, elemento):
            self.situacao.setText(f"{obj.Label}{'.' if elemento else ''}{elemento}" if obj else self.resumo())

    def _apontar(self, nome=None, elemento=""):
        """Realça o elemento, ou o objeto inteiro; devolve se mudou."""
        if self._apontado == (nome, elemento):
            return False
        self._apontado = (nome, elemento)
        self.desenhista.marcar([self.leitor.numeros[nome]] if nome and not elemento else [], render_gpu.REALCADO)
        self._destacar([(nome, elemento)] if elemento else [], render_gpu.REALCADO, selecao_gpu.COR_REALCE)
        self.canvas.update()
        return True

    def selecionar(self, x, y, somar=False):
        """Seleciona o que está sob o cursor, com o ponto clicado, como na vista normal."""
        obj, elemento, ponto = self.elemento_em(x, y)
        if obj is None:
            if not somar:
                Gui.Selection.clearSelection()
            return
        acao, elemento = selecao_gpu.clique(self._selecao(), obj.Name, elemento, somar)
        topo, caminho = manipulacao.caminho(obj, elemento)
        if acao == "tira":
            Gui.Selection.removeSelection(*((topo, caminho) if caminho else (topo,)))
            return
        if acao == "so":
            Gui.Selection.clearSelection()
        if ponto is None:
            Gui.Selection.addSelection(self.nome_doc, topo.Name, caminho)
        else:
            Gui.Selection.addSelection(self.nome_doc, topo.Name, caminho, *(float(v) for v in ponto))

    # --- área de seleção --------------------------------------------------------------------------
    def _area_toca(self):
        """Da direita para a esquerda, basta tocar; da esquerda para a direita, só o que está inteiro dentro."""
        return self._area[1][0] < self._area[0][0]

    def _esticar_area(self, x, y):
        self._area[1] = (x, y)
        self.situacao.setText("Área: tudo o que ela toca." if self._area_toca() else
                              "Área: só o que está inteiro dentro.")
        self.canvas.update()

    def _fechar_area(self, somar=False, aplicar=True):
        area, tocar, self._area = self._area, self._area_toca(), None
        self.botao_area.setChecked(False)
        self.canvas.update()
        if not aplicar:
            self.situacao.setText(self.resumo())
        elif sum(abs(a - b) for a, b in zip(*area)) <= FOLGA_CLIQUE_PX:  # foi só um clique
            self.selecionar(*area[0], somar)
        else:
            self.selecionar_area(*area, tocar, somar)

    def selecionar_area(self, canto, oposto, tocar, somar=False):
        """Seleciona os objetos no retângulo da janela [px do Qt]; devolve quantos."""
        largura, altura = max(self.canvas.width(), 1), max(self.canvas.height(), 1)
        cantos = [(2.0 * x / largura - 1.0, 1.0 - 2.0 * y / altura) for x, y in (canto, oposto)]
        cena = self.desenhista.cena
        numeros = selecao_gpu.na_area(self.leitor.todas(), cena["textos"], self.camera, cena["centro"], *cantos,
                                      largura / altura, tocar)
        self._marcando = False
        try:
            if not somar:
                Gui.Selection.clearSelection()
            atual = self._selecao()
            for numero in sorted(numeros):
                obj = self.doc.getObject(self.leitor.nomes[numero])
                if obj is None or atual.get(obj.Name) == []:
                    continue
                topo, caminho = manipulacao.caminho(obj)
                Gui.Selection.addSelection(self.nome_doc, topo.Name, caminho)
        finally:
            self._marcando = True
        self._marcar_selecao()
        self.situacao.setText(f"{len(numeros)} objeto(s) na área.")
        return len(numeros)

    # --- ferramentas do FreeCAD e da bancada -------------------------------------------------------
    def _na_frente(self):
        return self.aba is not None and self.area.activeSubWindow() is self.aba

    def _mm_por_px(self):
        return self.camera.altura / max(self.canvas.height(), 1)

    def _lugar_da_camera(self):
        return self.camera.giro, self.camera.inclinacao, self.camera.torcao, self.camera.altura, tuple(
            self.camera.centro + np.array(self.desenhista.cena["centro"]))

    def _rondar(self):
        """Percebe a ferramenta que começou ou acabou e as vistas escolhidas pelos comandos do FreeCAD."""
        if self._fechada or not self._na_frente() or andamento.rodando():
            return
        ferramenta, centro = self.ponte.ferramenta(), self.desenhista.cena["centro"]
        if self.ponte.adotar(self.camera, centro, so_giro=ferramenta):
            self._camera_posta = None if ferramenta else self._lugar_da_camera()
            self.canvas.update()
        elif not ferramenta and not self._navegando and not self._segue.isActive() and self._camera_posta != self._lugar_da_camera():
            self.ponte.sincronizar(self.camera, centro)
            self._camera_posta = self._lugar_da_camera()
        if ferramenta or self._havia_ferramenta:
            self._mostrar_ferramenta(ferramenta)
        if not self._navegando and not self._segue.isActive():
            self.navegacao.arrumar()
            self._levar_navegacao()

    # --- navegação do FreeCAD -----------------------------------------------------------------------
    def _levar_navegacao(self, ponto=None):
        """O cubo e a próxima navegação partem da vista atual."""
        lugar = (self._lugar_da_camera(), self.canvas.width(), self.canvas.height())
        if ponto is not None or lugar != self._navegacao_em:
            self.navegacao.limites(*self.desenhista.cena["limites"])
            self.navegacao.por(self.camera, np.array(self.desenhista.cena["centro"]), ponto)
            self._navegacao_em = lugar

    def _navegar(self, entregar, ponto=None):
        """``entregar`` passa o evento à navegação; a cena acompanha na hora e enquanto houver animação."""
        if not self._segue.isActive() and not self._navegando:
            self._levar_navegacao(ponto)
        entregar()
        self._ler_navegacao()
        self._acompanhar()

    def _acompanhar(self):
        self._parada = 0
        if not self._segue.isActive():
            self._segue.start(ESPERA_NAVEGACAO_MS)

    def _ler_navegacao(self):
        if not self.navegacao.ler(self.camera, self.desenhista.cena["centro"]):
            return False
        self._navegacao_em = (self._lugar_da_camera(), self.canvas.width(), self.canvas.height())
        self.canvas.update()
        return True

    def _seguir_navegacao(self):
        self._parada = 0 if self._fechada or self._ler_navegacao() else self._parada + 1
        if self._fechada or self._parada >= PARADA_NAVEGACAO:
            self._segue.stop()

    def _mostrar_ferramenta(self, ferramenta):
        """Desenha por cima da cena o que a ferramenta mostra; ao acabar, limpa."""
        if ferramenta and not self._havia_ferramenta:
            self._apontar()
            self.canvas.setCursor(QtCore.Qt.CrossCursor)
        elif self._havia_ferramenta and not ferramenta:
            self.canvas.unsetCursor()
        self._havia_ferramenta = ferramenta
        modo = ComponentInsertionMode._active_instance
        obj = modo.obj if ferramenta and modo is not None and modo.is_active else None
        partes = _com_o_que_tem_dentro(obj) + modo.acompanhantes if obj is not None else []
        nomes = tuple(o.Name for o in partes)
        if nomes != self._na_mao:
            self._sujos |= set(self._na_mao) | set(nomes)
            self._na_mao, self._peca_na_mao = nomes, None
            self._espera.start(0)  # o símbolo fixado entra logo na cena
        if not ferramenta:
            self._nome_snap = self._cursor_na_ferramenta = None
            self._por_cima([])
            self._camera_posta = None
            return
        preso = self.ponte.snap()
        self._nomear_snap(preso[0] if preso else None, self._cursor_na_ferramenta)
        desenhos = self.ponte.desenhos(self.camera, self._mm_por_px(), preso)
        if partes and hasattr(obj, "Placement"):
            desenhos.append(self._desenho_na_mao(obj, partes))
        self._por_cima(desenhos)

    def _movimento_entregue(self):
        if not self._fechada and self._na_frente():
            self._mostrar_ferramenta(self.ponte.ferramenta())

    def _nomear_snap(self, tipo, cursor):
        nome = manipulacao_gpu.NOMES_SNAP.get(tipo)
        self._nome_snap = (nome, cursor) if nome and cursor else None

    def _desenho_na_mao(self, obj, partes):
        """O objeto que segue o cursor; a forma só é lida de novo quando ele gira."""
        base, giro = obj.Placement.Base, tuple(obj.Placement.Rotation.Q)
        if self._peca_na_mao is None or self._peca_na_mao[0] != giro:
            pecas = [p for parte in partes for p in cena_gpu.pecas_do_objeto(parte, 0)]
            self._peca_na_mao = (giro, base, pecas)
        _, lida, pecas = self._peca_na_mao
        passo = (base.x - lida.x, base.y - lida.y, base.z - lida.z)
        return {"linhas": [linha for p in pecas for linha in manipulacao_gpu.arestas(p, passo)],
                "cor": manipulacao_gpu.COR_MOVENDO, "largura": 2.0}

    def _por_cima(self, desenhos):
        self.desenhista.rascunho(manipulacao_gpu.bloco(desenhos, self.desenhista.cena["centro"]))
        self.canvas.update()

    # --- mover os selecionados --------------------------------------------------------------------
    def _no_plano(self, x, y, z):
        """(x, y) global da cota ``z`` sob o cursor, ou None com a vista de lado."""
        largura, altura = max(self.canvas.width(), 1), max(self.canvas.height(), 1)
        centro = self.desenhista.cena["centro"]
        ponto = manipulacao_gpu.ponto_no_plano(self.camera, 2.0 * x / largura - 1.0, 1.0 - 2.0 * y / altura,
                                               largura / altura, z - centro[2])
        return None if ponto is None else (float(ponto[0]) + centro[0], float(ponto[1]) + centro[1])

    def _agarrar(self, x, y):
        """O objeto selecionado sob o clique, se der para movê-lo nesta vista."""
        selecionados = self._selecao()
        if not selecionados:
            return None
        obj = self.objeto_em(x, y)
        while obj is not None and obj.Name not in selecionados:
            obj = obj.getParentGeoFeatureGroup()  # a peça selecionada que contém o que está sob o cursor
        if obj is None or not manipulacao.moveis([obj]):
            return None
        cursor = self._no_plano(x, y, manipulacao.base_global(obj).z)
        return (obj, cursor) if cursor else None

    def _comecar_a_mover(self):
        obj, cursor = self._agarrado
        objetos = manipulacao.moveis(self._objetos_selecionados())
        if obj not in objetos:
            objetos.append(obj)
        self._levados, partes = [], []
        for levado in objetos:
            base = manipulacao.base_global(levado)
            for parte in _com_o_que_tem_dentro(levado):
                partes.append(parte)
                self._levados += [(peca, (base.x, base.y)) for peca in self.leitor.pecas.get(parte.Name, ())]
        base = manipulacao.base_global(obj)
        self._arraste = manipulacao_gpu.Arraste(
            (base.x, base.y), cursor, alinhamento.alvos_de_snap(self.doc, exceto=partes),
            alinhamento.posicoes_dos_simbolos(self.doc, exceto=partes))
        self._cota = base.z

    def _levar(self, x, y, eixo):
        arraste, cursor = self._arraste, self._no_plano(x, y, self._cota)
        if cursor is None:
            return
        arraste.mover(cursor, snap_conexao.raio_px() * self._mm_por_px(), eixo)
        linhas = [linha for peca, base in self._levados
                  for linha in manipulacao_gpu.arestas(peca, (arraste.dx, arraste.dy, 0.0), arraste.graus, base)]
        desenhos = [{"linhas": linhas, "cor": manipulacao_gpu.COR_MOVENDO, "largura": 2.0}]
        self._nomear_snap(arraste.tipo, (x, y))
        if arraste.tipo:
            ponto = (arraste.base[0] + arraste.dx, arraste.base[1] + arraste.dy, self._cota)
            desenhos.append({"linhas": manipulacao_gpu.marcador(ponto, self.camera, self._mm_por_px(), arraste.tipo),
                             "cor": manipulacao_gpu.COR_SNAP, "largura": 2.0})
        self._por_cima(desenhos)
        self.situacao.setText(f"Mover: {arraste.dx:.0f}; {arraste.dy:.0f} mm. "
                              + (manipulacao_gpu.ROTULOS[arraste.tipo] if arraste.tipo else
                                 "R gira, Shift mantém o eixo, S, L e G mudam o snap, ESC cancela."))

    def _soltar(self, aplicar):
        arraste, self._arraste, self._agarrado, self._levados = self._arraste, None, None, []
        self._nome_snap = None
        self._por_cima([])
        if aplicar and (arraste.dx or arraste.dy or arraste.graus):
            quantos = manipulacao.mover(self.doc, self._objetos_selecionados(), arraste.dx, arraste.dy,
                                        arraste.graus)
            self.situacao.setText(f"{quantos} objeto(s) movido(s): {arraste.dx:.0f}; {arraste.dy:.0f} mm.")
            self._espera.start(0)
        else:
            self.situacao.setText("Movimento cancelado.")

    # --- mouse e teclado ----------------------------------------------------------------------------
    def eventFilter(self, alvo, evento):  # noqa: N802
        if self._fechada or (alvo is self.canvas and self.navegacao.entregando):
            return False
        tipo, eventos = evento.type(), QtCore.QEvent
        if alvo is self._invadida:
            return self._guardar_perdido(evento)
        if alvo is not self.canvas:  # o mouse no cubo: ele faz o trabalho, a cena só acompanha
            if tipo in (eventos.MouseButtonPress, eventos.MouseButtonRelease, eventos.Wheel):
                if tipo == eventos.MouseButtonPress and not self._segue.isActive():
                    self._levar_navegacao()
                self._acompanhar()
            return False
        if tipo in (eventos.MouseButtonPress, eventos.MouseMove, eventos.MouseButtonRelease,
                    eventos.MouseButtonDblClick):
            ponto = evento.position() if hasattr(evento, "position") else evento.localPos()
            if not self._para_a_ferramenta(evento, ponto.x(), ponto.y()):
                self._mouse(evento, ponto.x(), ponto.y())
            return True
        if tipo == eventos.Wheel:
            self._navegar(lambda: self.navegacao.roda(evento))
            return True
        if tipo == eventos.Resize:
            self.navegacao.arrumar()
        if tipo in (eventos.ShortcutOverride, eventos.KeyPress, eventos.KeyRelease):
            return self._tecla(evento)
        if tipo == eventos.Leave:
            self._cursor = None
            self._apontar()
        return False

    def _para_a_ferramenta(self, evento, x, y):
        """Com uma ferramenta ativa, o botão esquerdo e o movimento são dela."""
        esquerdo, movimento = QtCore.Qt.LeftButton, evento.type() == QtCore.QEvent.MouseMove
        if self._navegando or self._arraste is not None or self._area is not None:
            return False
        # quem recebeu o apertar recebe o soltar, mesmo que o clique tenha encerrado a ferramenta: sem ele, a vista
        # normal do 26.3 perde o clique seguinte
        if not (self._clique_na_ferramenta or self.ponte.ferramenta()):
            return False
        if not (evento.button() == esquerdo or (movimento and evento.buttons() in (QtCore.Qt.NoButton, esquerdo))):
            return False
        if not movimento:
            self._clique_na_ferramenta = evento.type() != QtCore.QEvent.MouseButtonRelease
        # no 1.1, a vista normal pede o foco no clique e a aba dela vem para a frente: volta sem piscar
        self.area.setUpdatesEnabled(False)
        try:
            self.ponte.mouse(evento, x, y, (self.canvas.width(), self.canvas.height()), self.camera,
                             self.desenhista.cena["centro"])
        finally:
            self._voltar_para_a_frente()
        self._cursor_na_ferramenta = (x, y)
        self._mostrar_ferramenta(self.ponte.ferramenta())
        if movimento and self._junta_movimentos and not self._espera_movimento.isActive():
            self._espera_movimento.start(ESPERA_MOVIMENTO_MS)
        return True

    def _mouse(self, evento, x, y):
        tipo, eventos, esquerdo, nenhum = evento.type(), QtCore.QEvent, QtCore.Qt.LeftButton, QtCore.Qt.NoButton
        self._cursor = (x, y)
        if self._arraste is not None:  # movendo os selecionados: a navegação fica parada
            if tipo == eventos.MouseMove:
                self._levar(x, y, bool(evento.modifiers() & QtCore.Qt.ShiftModifier))
            elif tipo == eventos.MouseButtonRelease and evento.button() == esquerdo:
                self._soltar(aplicar=True)
            return
        if self._area is not None:
            if tipo == eventos.MouseMove:
                self._esticar_area(x, y)
            elif tipo == eventos.MouseButtonRelease and evento.button() == esquerdo:
                if self._navegando:  # ela recebeu o apertar do botão
                    self._navegando = False
                    self._navegar(lambda: self.navegacao.mouse(evento, x, y))
                self._fechar_area(bool(evento.modifiers() & QtCore.Qt.ControlModifier))
            return
        if tipo == eventos.MouseMove:
            if self._clique and abs(x - self._clique[0]) + abs(y - self._clique[1]) > FOLGA_CLIQUE_PX:
                comeco, self._clique = self._clique, None
                if self._agarrado:
                    self._comecar_a_mover()
                    self._levar(x, y, bool(evento.modifiers() & QtCore.Qt.ShiftModifier))
                    return
                if evento.buttons() == esquerdo and self.navegacao.esquerdo_livre():
                    self._area = [comeco, (x, y)]
                    self._esticar_area(x, y)
                    return
            if self._agarrado:
                return
            if evento.buttons() == nenhum and not self._espera_realce.isActive():
                self._espera_realce.start(ESPERA_REALCE_MS)
            if evento.buttons() != nenhum or evento.modifiers() != QtCore.Qt.NoModifier or self._segue.isActive():
                self._navegar(lambda: self.navegacao.mouse(evento, x, y))  # há estilos que giram só com uma tecla
            return
        if tipo != eventos.MouseButtonRelease:
            sozinho = evento.buttons() in (esquerdo, nenhum) and evento.button() == esquerdo
            if sozinho and self.botao_area.isChecked():
                self._area = [(x, y), (x, y)]
                self._apontar()
                return
            self._clique = (x, y) if sozinho else None
            self._agarrado = self._agarrar(x, y) if sozinho else None
            if self._agarrado is None:
                self._navegar(lambda: self.navegacao.mouse(evento, x, y), self._ponto_sob(x, y))
                self._navegando = True
            return
        clicou, self._clique = self._clique is not None and evento.button() == esquerdo, None
        if self._agarrado is None:
            self._navegar(lambda: self.navegacao.mouse(evento, x, y))
        self._agarrado = None
        self._navegando = evento.buttons() != nenhum
        if clicou:
            self.selecionar(x, y, bool(evento.modifiers() & QtCore.Qt.ControlModifier))

    def _ponto_sob(self, x, y):
        """Lugar global, sob o cursor, da face, aresta ou vértice que está ali, ou None."""
        ponto = self.elemento_em(x, y)[2]
        if ponto is None:
            return None
        centro, largura, altura = np.array(self.desenhista.cena["centro"]), self.canvas.width(), self.canvas.height()
        return manipulacao_gpu.sob_o_cursor(self.camera, 2.0 * x / largura - 1.0, 1.0 - 2.0 * y / altura,
                                            largura / altura, np.asarray(ponto) - centro) + centro

    def _tecla(self, evento):
        """Teclas do movimento em andamento; com uma ferramenta ativa, vão para ela."""
        if self._area is not None or self.botao_area.isChecked():
            if evento.key() == QtCore.Qt.Key_Escape:
                if evento.type() == QtCore.QEvent.ShortcutOverride:
                    evento.accept()
                elif evento.type() == QtCore.QEvent.KeyPress and self._area is None:
                    self.botao_area.setChecked(False)
                elif evento.type() == QtCore.QEvent.KeyPress:
                    self._fechar_area(aplicar=False)
                return True
        if (evento.key() == QtCore.Qt.Key_B and evento.modifiers() == QtCore.Qt.ShiftModifier and self._arraste is None
                and not self.ponte.ferramenta()):  # o atalho do FreeCAD desenharia a área na vista normal, escondida
            if evento.type() == QtCore.QEvent.ShortcutOverride:
                evento.accept()
            elif evento.type() == QtCore.QEvent.KeyPress and self._area is None:
                self.botao_area.toggle()
            return True
        if self._arraste is None:
            if evento.type() != QtCore.QEvent.ShortcutOverride and self.ponte.ferramenta():
                self.ponte.tecla(evento)
                self._mostrar_ferramenta(self.ponte.ferramenta())
                return True
            if evento.type() != QtCore.QEvent.ShortcutOverride and evento.key() != QtCore.Qt.Key_Escape:
                self._navegar(lambda: self.navegacao.tecla(evento))
            return False
        if evento.type() == QtCore.QEvent.ShortcutOverride:
            evento.accept()  # senão "R, O" e outros atalhos do FreeCAD ficam com a tecla
        elif evento.type() == QtCore.QEvent.KeyPress:
            if evento.key() == QtCore.Qt.Key_Escape:
                self._soltar(aplicar=False)
            else:
                shift = bool(evento.modifiers() & QtCore.Qt.ShiftModifier)
                aviso = self._arraste.tecla(QtGui.QKeySequence(evento.key()).toString().upper(), shift)
                if aviso:
                    self._levar(*self._cursor, False)
                    self.situacao.setText(aviso)
        return True

    # --- comparação -------------------------------------------------------------------------------
    def medir(self, quadros=QUADROS_COMPARACAO):
        """Gira o modelo inteiro, na isométrica, aqui e na vista normal, com o mesmo tamanho de imagem.

        Returns:
            Tempo mediano de um quadro [ms]: (vista GPU, só a parte do processador, vista normal ou None).
        """
        documento = Gui.getDocument(self.nome_doc)
        vistas = documento.mdiViewsOfType("Gui::View3DInventor")
        vista = vistas[0] if vistas else None
        tamanho = tuple(vista.getSize()) if vista else self._tamanho()[0]
        camera = regras.Camera()
        camera.enquadrar(self._limites(), tamanho[0] / tamanho[1])
        inicial, total, processador = camera.giro, [], []
        for n in range(quadros + 3):
            camera.giro = inicial + n * 360.0 / quadros
            inicio = time.perf_counter()
            gasto = self.desenhista.imagem(camera, tamanho, ler=False)
            total.append((time.perf_counter() - inicio) * 1000.0)
            processador.append(gasto * 1000.0)
        self.canvas.update()
        return (statistics.median(total[3:]), statistics.median(processador[3:]),
                self._medir_coin(vista, quadros) if vista else None)

    def _medir_coin(self, vista, quadros):
        from pivy import coin

        guardada = vista.getCamera()
        tempos = []
        try:
            self._troca_pedida()
            self.ponte.mostrar_vista(self.area)  # atrás de outra aba ela não desenha
            vista.viewIsometric()
            vista.fitAll()
            for _ in range(5):
                QtWidgets.QApplication.processEvents()
            no = vista.getCameraNode()
            distancia, partida = no.focalDistance.getValue(), no.orientation.getValue()
            alvo = no.position.getValue() + partida.multVec(coin.SbVec3f(0, 0, -distancia))
            for n in range(quadros + 3):
                giro = partida * coin.SbRotation(coin.SbVec3f(0, 0, 1), float(np.radians(n * 360.0 / quadros)))
                inicio = time.perf_counter()
                no.orientation.setValue(giro)
                no.position.setValue(alvo - giro.multVec(coin.SbVec3f(0, 0, -distancia)))
                vista.redraw()
                QtWidgets.QApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
                tempos.append((time.perf_counter() - inicio) * 1000.0)
        finally:
            vista.setCamera(guardada)
        return statistics.median(tempos[3:])

    def comparar(self):
        self.setEnabled(False)
        try:
            gpu, processador, coin = self.medir()
        finally:
            self.setEnabled(True)
            self.mostrar_aba()
        texto = f"Vista GPU: {gpu:.1f} ms por quadro ({processador:.1f} ms do processador)."
        if coin is not None:
            texto += f" Vista normal: {coin:.1f} ms."
        self.situacao.setText(texto)
        App.Console.PrintMessage(f"Vista GPU (teste): {self.resumo()} {texto}\n")

    # --- fim --------------------------------------------------------------------------------------
    def parar(self):
        """Deixa de acompanhar o documento."""
        if not self._fechada:
            self._fechada = True
            self._espera.stop()
            self._espera_realce.stop()
            self._espera_movimento.stop()
            self._proteger_vista(False)
            self._ronda.stop()
            self._segue.stop()
            self.navegacao.fechar()
            App.removeDocumentObserver(self._observador)
            Gui.removeDocumentObserver(self._observador_da_vista)
            Gui.Selection.removeObserver(self._observador)
            self.canvas.removeEventFilter(self)
            self.navegacao.area.removeEventFilter(self)
            _janelas.pop(self.nome_doc, None)

    def mostrar_aba(self):
        """Traz a aba para a frente; na primeira vez, cria a aba na área das vistas do FreeCAD."""
        if self.aba is None:
            self.aba = self.area.addSubWindow(self)
            self.aba.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
            self.area.subWindowActivated.connect(self._aba_ativada)
            for abas in self.area.findChildren(QtWidgets.QTabBar):
                abas.tabBarClicked.connect(self._troca_pedida)
            self.aba.showMaximized()
        self.area.setActiveSubWindow(self.aba)
        self.canvas.setFocus()

    def _aba_ativada(self, aba):
        """Os comandos agem no documento ativo: o desta aba."""
        if self._fechada or aba is None:
            return
        if aba is self.aba:
            if App.ActiveDocument is None or App.ActiveDocument.Name != self.nome_doc:
                App.setActiveDocument(self.nome_doc)
        elif time.perf_counter() - self._selecionou_em < ESPERA_DA_ARVORE_S and self.ponte.e_a_vista(aba, self.area):
            # no 1.1, a árvore traz para a frente a vista 3D do objeto que acabou de ser selecionado
            self.area.setUpdatesEnabled(False)  # sem piscar
            self._proteger_vista(True)
            QtCore.QTimer.singleShot(0, self._voltar_da_vista)

    def _voltar_da_vista(self):
        self.area.setUpdatesEnabled(True)
        self._proteger_vista(False)
        perdidos, self._perdidos = self._perdidos, []
        if not self._fechada and self.ponte.e_a_vista(self.area.activeSubWindow(), self.area):
            self._voltar_com_o_foco()  # só se, nesse meio tempo, não veio outra aba
            for tipo, lugar, *resto in perdidos:
                local = QtCore.QPointF(self.canvas.mapFromGlobal(lugar.toPoint()))
                QtWidgets.QApplication.sendEvent(self.canvas, QtGui.QMouseEvent(tipo, local, lugar, *resto))

    def _proteger_vista(self, sim):
        """O mouse que cair na vista normal enquanto ela está na frente sem ninguém pedir fica guardado para a aba.

        A câmera dela está onde a ponte a deixou, então a ferramenta prenderia longe do cursor.
        """
        if self._invadida is not None:
            try:
                self._invadida.removeEventFilter(self)
            except RuntimeError:
                pass  # a vista normal já foi fechada
            self._invadida = None
        if sim:
            self._invadida = self.ponte.area()
            if self._invadida is not None:
                self._invadida.installEventFilter(self)

    def _guardar_perdido(self, evento):
        eventos = QtCore.QEvent
        if self.ponte.entregando or evento.type() not in (eventos.MouseButtonPress, eventos.MouseMove,
                                                          eventos.MouseButtonRelease, eventos.MouseButtonDblClick):
            return False
        lugar = evento.globalPosition() if hasattr(evento, "globalPosition") else evento.screenPos()
        self._perdidos.append((evento.type(), lugar, evento.button(), evento.buttons(), evento.modifiers()))
        return True

    def _voltar_com_o_foco(self):
        """A aba volta para a frente sem tirar o foco do campo em que o usuário digita (o comprimento, no Draft)."""
        foco = QtWidgets.QApplication.focusWidget()
        self.mostrar_aba()
        if foco is not None and not self.area.isAncestorOf(foco):
            foco.setFocus()

    def _voltar_para_a_frente(self):
        self.area.setUpdatesEnabled(True)
        if not self._fechada and not self._na_frente():
            self._voltar_com_o_foco()

    def _troca_pedida(self, *_):
        """O usuário clicou numa aba: a próxima troca é dele."""
        self._selecionou_em = -ESPERA_DA_ARVORE_S

    def ceder_ao_sketch(self):
        """O Sketch é editado na vista normal, que tem as ferramentas dele."""
        em_edicao = None if self._fechada else Gui.getDocument(self.nome_doc).getInEdit()
        vista = self.ponte.vista() if em_edicao is not None else None
        if vista is not None and em_edicao.Object.isDerivedFrom("Sketcher::SketchObject") and self._na_frente():
            self._troca_pedida()
            self.ponte.mostrar_vista(self.area)

    def fechar(self):
        self.parar()
        if self.aba is not None:
            self.aba.close()

    def closeEvent(self, evento):  # noqa: N802
        self.parar()
        super().closeEvent(evento)


class _Observador:
    """Avisa a janela das mudanças no documento e na seleção."""

    def __init__(self, janela):
        self.janela = janela

    def _mudou(self, obj, prop):
        janela = self.janela
        if prop not in cena_gpu.PROPRIEDADES or getattr(obj, "Document", None) != janela.doc:
            return
        if obj.Name in janela._na_mao:
            return  # segue o cursor: é desenhado por cima
        janela.agendar(obj.Name)

    def slotChangedObject(self, obj, prop):  # noqa: N802
        try:
            self._mudou(obj, prop)
        except (ReferenceError, RuntimeError):
            pass  # objeto sendo apagado

    def slotDeletedObject(self, obj):  # noqa: N802
        try:
            if obj.Document == self.janela.doc:
                self.janela.agendar(obj.Name)
        except (ReferenceError, RuntimeError, AttributeError):
            self.janela.agendar(tudo=True)

    def slotDeletedDocument(self, doc):  # noqa: N802
        if getattr(doc, "Name", None) == self.janela.nome_doc or getattr(doc, "Document", None) == self.janela.doc:
            self.janela.parar()
            QtCore.QTimer.singleShot(0, self.janela.fechar)

    def addSelection(self, doc=None, *_):  # noqa: N802
        if doc and doc != self.janela.nome_doc:
            return
        self.janela._selecionou_em = time.perf_counter()
        self.janela._marcar_selecao()

    removeSelection = setSelection = clearSelection = addSelection  # noqa: N815


class _ObservadorDaVista:
    """Avisa que a aparência de algum objeto mudou.

    O FreeCAD avisa também das vistas ainda em construção, e perguntar o ``Object`` de uma delas derruba o
    programa (conferido no 1.0.0 e no 1.1.3). Por isso o argumento não é tocado: quem mudou é achado depois,
    comparando os valores.
    """

    def __init__(self, janela):
        self.janela = janela

    def slotChangedObject(self, _vista, prop):  # noqa: N802
        if prop in cena_gpu.APARENCIA or prop == "ShapeAppearance":
            self.janela.agendar(aparencia=True)

    def slotInEdit(self, _vista):  # noqa: N802
        QtCore.QTimer.singleShot(0, self.janela.ceder_ao_sketch)


def abrir(doc):
    """Abre a vista do documento, ou traz para a frente a que já está aberta."""
    janela = _janelas.get(doc.Name)
    if janela is None:
        janela = _janelas[doc.Name] = Janela(doc)
        janela.mostrar_aba()
        janela.mostrar(None)  # a aba já tem o tamanho dela
    else:
        janela.recarregar()
        janela.mostrar_aba()
    return janela

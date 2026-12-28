"""Vista GPU (protótipo): janela que mostra o modelo desenhado pela placa de vídeo com o wgpu.

Botão esquerdo gira (clique sem arrastar seleciona; Ctrl soma), botão do meio ou direito arrasta, a roda
aproxima. A janela só lê o documento e a seleção: a edição continua na vista normal do FreeCAD.
Este módulo só pode ser importado com os pacotes de ``services.dependencias.VISTA_GPU`` instalados.
"""
import statistics
import time

import FreeCAD as App
import FreeCADGui as Gui
import numpy as np

from freecad.Circuits.core import cena_gpu as regras
from freecad.Circuits.qt import QtCore, QtGui, QtWidgets
from freecad.Circuits.services import andamento, cena_gpu, render_gpu

import rendercanvas.qt  # depois do Qt: ele usa o PySide já carregado

MEDIDAS_ATLAS = ((2048, 48), (4096, 48), (4096, 32), (4096, 22))  # (largura da imagem, altura das letras) [px]
ALTURA_MAXIMA_ATLAS = 8192
ESPERA_MS = 300  # depois de uma mudança no documento
ESPERA_REALCE_MS = 30
FOLGA_CLIQUE_PX = 4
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


class Janela(QtWidgets.QWidget):
    """Uma por documento."""

    def __init__(self, doc):
        super().__init__(Gui.getMainWindow(), QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
        self.doc, self.nome_doc = doc, doc.Name
        self.setWindowTitle(f"Vista GPU (teste) - {doc.Label}")
        self.leitor, self.camera = cena_gpu.Leitor(doc), regras.Camera()
        self._sujos, self._tudo, self._aparencia, self._fechada = set(), False, False, False
        self._textos_do_atlas = None
        self._arrasto = self._cursor = None
        self._andou = 0
        self.tempos = {}

        self.canvas = rendercanvas.qt.QRenderWidget(self, update_mode="ondemand", max_fps=120, present_method="screen")
        self.contexto = self.canvas.get_context("wgpu")
        self.desenhista = render_gpu.Desenhista("bgra8unorm")
        self.contexto.configure(device=self.desenhista.dispositivo, format="bgra8unorm")
        self.canvas.setMouseTracking(True)
        self.canvas.setMinimumSize(320, 240)
        self.canvas.installEventFilter(self)

        barra = QtWidgets.QHBoxLayout()
        for rotulo, acao, dica in (
                ("Topo", lambda: self.mostrar("topo"), "Planta, vista de cima"),
                ("Frente", lambda: self.mostrar("frente"), "Vista de frente"),
                ("Direita", lambda: self.mostrar("direita"), "Vista da direita"),
                ("Isométrica", lambda: self.mostrar("iso"), "Vista isométrica"),
                ("Ver tudo", lambda: self.mostrar(None), "Enquadra o modelo inteiro"),
                ("Atualizar", self.recarregar, "Lê o documento inteiro de novo"),
                ("Comparar", self.comparar, "Gira o modelo aqui e na vista normal e compara o tempo de cada quadro")):
            botao = QtWidgets.QPushButton(rotulo)
            botao.setToolTip(dica)
            botao.setFocusPolicy(QtCore.Qt.NoFocus)
            botao.clicked.connect(lambda *_, f=acao: f())
            barra.addWidget(botao)
        barra.addStretch(1)
        self.situacao = QtWidgets.QLabel()
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addLayout(barra)
        layout.addWidget(self.canvas, 1)
        layout.addWidget(self.situacao)
        self.resize(1100, 750)

        self._espera = QtCore.QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.timeout.connect(self.atualizar)
        self._espera_realce = QtCore.QTimer(self)
        self._espera_realce.setSingleShot(True)
        self._espera_realce.timeout.connect(self._realcar)

        self.recarregar(enquadrar=True)
        self.canvas.request_draw(self._desenhar)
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
        self.tempos["montar"] = time.perf_counter() - inicio
        self._marcar_selecao()
        self.canvas.request_draw()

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
        return (f"{len(self.leitor.pecas) + len(self.leitor.textos)} objetos, {len(cena['indices']) // 3} triângulos e "
                f"{len(cena['linhas'])} linhas em {self.desenhista.adaptador.info['device']} "
                f"({self.desenhista.adaptador.info['backend_type']}).{falhas}")

    def mostrar(self, vista):
        if vista:
            self.camera.vista(vista)
        (largura, altura), _ = self._tamanho()
        self.camera.enquadrar(self._limites(), largura / altura)
        self.canvas.request_draw()

    def _desenhar(self):
        if self._fechada:
            return
        textura = self.contexto.get_current_texture()
        self.desenhista.desenhar(self.camera, textura.create_view(), textura.size[:2], self._tamanho()[1], FUNDO)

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
        nomes = [o.Name for o in Gui.Selection.getSelection(self.nome_doc)]
        numeros = [self.leitor.numeros[n] for n in nomes if n in self.leitor.numeros]
        if self.desenhista.marcar(numeros, render_gpu.SELECIONADO):
            self.canvas.request_draw()

    def objeto_em(self, x, y):
        """Objeto do documento no ponto da janela (pixels do Qt), ou None."""
        tamanho, escala = self._tamanho()
        numero = self.desenhista.objeto_em(self.camera, x * escala, y * escala, tamanho, escala)
        nome = self.leitor.nomes[numero] if numero < len(self.leitor.nomes) else None
        return self.doc.getObject(nome) if nome else None

    def _realcar(self):
        if self._fechada or self._cursor is None or self._arrasto is not None:
            return
        obj = self.objeto_em(*self._cursor)
        if self.desenhista.marcar([self.leitor.numeros[obj.Name]] if obj else [], render_gpu.REALCADO):
            self.canvas.request_draw()
            self.situacao.setText(obj.Label if obj else self.resumo())

    def selecionar(self, x, y, somar=False):
        obj = self.objeto_em(x, y)
        if not somar:
            Gui.Selection.clearSelection()
        if obj is not None:
            if somar and Gui.Selection.isSelected(obj):
                Gui.Selection.removeSelection(obj)
            else:
                Gui.Selection.addSelection(self.nome_doc, obj.Name)

    # --- mouse ------------------------------------------------------------------------------------
    def eventFilter(self, alvo, evento):  # noqa: N802
        if alvo is not self.canvas or self._fechada:
            return False
        tipo, eventos = evento.type(), QtCore.QEvent
        if tipo in (eventos.MouseButtonPress, eventos.MouseMove, eventos.MouseButtonRelease, eventos.MouseButtonDblClick):
            ponto = evento.position() if hasattr(evento, "position") else evento.localPos()
            x, y = ponto.x(), ponto.y()
            if tipo == eventos.MouseMove:
                self._mover(x, y)
            elif tipo == eventos.MouseButtonRelease:
                botao, self._arrasto = self._arrasto and self._arrasto[0], None
                if botao == evento.button() == QtCore.Qt.LeftButton and self._andou <= FOLGA_CLIQUE_PX:
                    self.selecionar(x, y, bool(evento.modifiers() & QtCore.Qt.ControlModifier))
            else:
                self._arrasto, self._andou = (evento.button(), x, y), 0
            return True
        if tipo == eventos.Wheel:
            ponto = evento.position()
            largura, altura = max(self.canvas.width(), 1), max(self.canvas.height(), 1)
            self.camera.aproximar(0.85 ** (evento.angleDelta().y() / 120.0), 2.0 * ponto.x() / largura - 1.0,
                                  1.0 - 2.0 * ponto.y() / altura, largura / altura)
            self.canvas.request_draw()
            return True
        if tipo == eventos.Leave:
            self._cursor = None
            if self.desenhista.marcar([], render_gpu.REALCADO):
                self.canvas.request_draw()
        return False

    def _mover(self, x, y):
        self._cursor = (x, y)
        if self._arrasto is None:
            if not self._espera_realce.isActive():
                self._espera_realce.start(ESPERA_REALCE_MS)
            return
        botao, x0, y0 = self._arrasto
        self._andou += abs(x - x0) + abs(y - y0)
        self._arrasto = (botao, x, y)
        if botao == QtCore.Qt.LeftButton:
            if self._andou > FOLGA_CLIQUE_PX:
                self.camera.girar(x - x0, y - y0)
        else:
            self.camera.mover(x - x0, y - y0, self.canvas.height())
        self.canvas.request_draw()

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
        self.canvas.request_draw()
        return (statistics.median(total[3:]), statistics.median(processador[3:]),
                self._medir_coin(vista, quadros) if vista else None)

    def _medir_coin(self, vista, quadros):
        from pivy import coin

        principal = Gui.getMainWindow()
        ativa, guardada = principal.getActiveWindow(), vista.getCamera()
        tempos = []
        try:
            principal.setActiveWindow(vista)  # atrás de outra aba ela não desenha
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
            if ativa is not None:
                principal.setActiveWindow(ativa)
        return statistics.median(tempos[3:])

    def comparar(self):
        self.setEnabled(False)
        try:
            gpu, processador, coin = self.medir()
        finally:
            self.setEnabled(True)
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
            App.removeDocumentObserver(self._observador)
            Gui.removeDocumentObserver(self._observador_da_vista)
            Gui.Selection.removeObserver(self._observador)
            self.canvas.removeEventFilter(self)
            _janelas.pop(self.nome_doc, None)

    def closeEvent(self, evento):  # noqa: N802
        self.parar()
        self.canvas.close()
        super().closeEvent(evento)


class _Observador:
    """Avisa a janela das mudanças no documento e na seleção."""

    def __init__(self, janela):
        self.janela = janela

    def _mudou(self, obj, prop):
        janela = self.janela
        if prop not in cena_gpu.PROPRIEDADES or getattr(obj, "Document", None) != janela.doc:
            return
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
            QtCore.QTimer.singleShot(0, self.janela.close)

    def addSelection(self, *_):  # noqa: N802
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


def abrir(doc):
    """Abre a vista do documento, ou traz para a frente a que já está aberta."""
    janela = _janelas.get(doc.Name)
    if janela is None:
        janela = _janelas[doc.Name] = Janela(doc)
        janela.show()
    else:
        janela.recarregar()
    janela.raise_()
    janela.activateWindow()
    return janela

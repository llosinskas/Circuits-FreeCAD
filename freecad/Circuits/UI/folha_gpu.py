"""Folha GPU (protótipo): janela que mostra as folhas do TechDraw desenhadas pela placa de vídeo com o wgpu.

Arrastar com qualquer botão move a folha, a roda aproxima e o clique seleciona a vista (Ctrl soma). A janela
só lê o documento: mover vistas, cotar e exportar o PDF continuam na página do TechDraw.
Este módulo só pode ser importado com os pacotes de ``services.dependencias.VISTA_GPU`` instalados.
"""
import statistics
import time

import FreeCAD as App
import FreeCADGui as Gui
import numpy as np

from freecad.Circuits.core import cena_gpu, folha_gpu as regras
from freecad.Circuits.qt import QtCore, QtGui, QtWidgets, modulo
from freecad.Circuits.services import andamento, folha_gpu, render_gpu
from freecad.Circuits.UI.vista_gpu import desenhar_atlas, fonte_do_atlas

import rendercanvas.qt  # depois do Qt: ele usa o PySide já carregado

ESPERA_MS = 300  # depois de uma mudança no documento
TENTATIVAS_PENDENTES = 40  # o TechDraw calcula as projeções dele em segundo plano
ESPERA_PAGINA_S = 0.4
MINIMO_MS = 0.05  # menos que isto por quadro: o Qt não desenhou (página escondida)
FOLGA_CLIQUE_PX = 4
FUNDO = (0.36, 0.39, 0.44, 1.0)
QUADROS_COMPARACAO = 30
LADO_MAXIMO_IMAGEM = 320  # px do logotipo na folha
# números dos itens da página do TechDraw (QGraphicsItem.type() - 65536) que só servem para editar na tela:
# borda, legenda da moldura, marca de centro, vértice e guia do mouse
SO_NA_TELA = {135, 136, 105, 171, 210}  # FreeCAD 1.0
SO_NA_TELA_NOVO = {0, 3, 14, 33, 46}  # do 1.1 em diante (QGIUserTypes.h)
ITEM_DO_USUARIO = 65536
VISTA, IMAGEM = "QGIV", {2, 201}  # a imagem direto na vista é o cadeado de posição travada
VISTAS_DE_IMAGEM = {200, 40}
ARESTA = {103, 19}
_janelas = {}


class Regua:
    """O que o Qt sabe medir: o mesmo Qt com que o TechDraw desenha."""

    def __init__(self):
        self._svg = modulo("QtSvg")

    def svg(self, texto):
        """(x, y, largura, altura, ampliação) do desenho, como o TechDraw o centra na vista."""
        leitor = self._svg.QSvgRenderer(QtCore.QByteArray(texto.encode("utf-8")))
        caixa, padrao = leitor.viewBoxF(), leitor.defaultSize()
        ampliacao = padrao.width() / caixa.width() if caixa.width() > 1 and padrao.width() > 1 else 1.0
        if abs(ampliacao - 1.0) * caixa.width() < 2:  # é só o arredondamento do tamanho
            ampliacao = 1.0
        return caixa.x(), caixa.y(), caixa.width(), caixa.height(), ampliacao

    def letra(self, nome):
        """(subida, descida, entrelinha, altura das maiúsculas) da fonte com altura 1."""
        metrica = QtGui.QFontMetricsF(fonte_do_atlas(nome, 100))
        maiuscula = metrica.capHeight() or 0.72 * 100
        return metrica.ascent() / 100.0, metrica.descent() / 100.0, metrica.lineSpacing() / 100.0, maiuscula / 100.0

    def largura(self, nome, texto):
        return QtGui.QFontMetricsF(fonte_do_atlas(nome, 100)).horizontalAdvance(texto) / 100.0

    def cena(self, folha):
        """{nome da vista: [{"svg", "recorte", "arestas", "solta"}]} com o que o TechDraw desenha, em décimos de mm.

        Os itens da página existem mesmo com ela fechada. Eles são pintados em SVG, na ordem da página; ``recorte`` é
        o contorno da face que corta a hachura; ``arestas`` diz se a parte só tem arestas da peça; ``solta``, se a cota
        ainda não foi presa à vista dela (página nunca aberta).

        **Nunca use ``parentItem`` nem ``childItems`` nestes itens:** com eles o PySide se acha dono dos itens e os
        apaga da página do TechDraw quando as variáveis somem (conferido no 1.0, no 1.1 e no 26.3).
        """
        cena = _cena_do_techdraw(folha)
        if cena is None:
            return {}
        escolhidos = cena.selectedItems()
        cena.blockSignals(True)  # a vista selecionada fica verde: pinta como se nada estivesse selecionado
        try:
            for item in escolhidos:
                item.setSelected(False)
            # só a busca por área devolve os itens na ordem de pintura (a página do TechDraw não tem índice)
            return self._separar([item for item in cena.items() if item.data(0) == VISTA],
                                 cena.items(cena.itemsBoundingRect(), QtCore.Qt.IntersectsItemBoundingRect,
                                            QtCore.Qt.AscendingOrder))
        finally:
            for item in escolhidos:
                item.setSelected(True)
            cena.blockSignals(False)

    def _separar(self, vistas, itens):
        """Os itens de cada vista, em partes seguidas com o mesmo recorte."""
        # quem está dentro de quem: a cota fica dentro da vista cotada
        fundo = {id(v): sum(outra.isAncestorOf(v) for outra in vistas) for v in vistas}
        vistas.sort(key=lambda v: -fundo[id(v)])
        faces = [item for item in itens if item.flags() & QtWidgets.QGraphicsItem.ItemClipsChildrenToShape
                 and item.data(0) != VISTA]
        contornos, partes = {}, {}
        for item in itens:
            numero = item.type() - ITEM_DO_USUARIO
            if item.data(0) == VISTA or not item.isVisible() or numero in SO_NA_TELA or numero in SO_NA_TELA_NOVO:
                continue
            vista = next((v for v in vistas if v.isAncestorOf(item)), None)
            if vista is None:  # o modelo da folha
                continue
            face = next((n for n, f in enumerate(faces) if f.isAncestorOf(item)), None)
            if numero in IMAGEM and face is None and vista.type() - ITEM_DO_USUARIO not in VISTAS_DE_IMAGEM:
                continue  # o cadeado da posição travada
            grupos = partes.setdefault(str(vista.data(1)), (not fundo[id(vista)], []))[1]
            chave = (face, numero in ARESTA)
            if not grupos or grupos[-1][0] != chave:
                grupos.append((chave, []))
            grupos[-1][1].append(item)
            if face is not None and face not in contornos:
                contornos[face] = [[(p.x(), p.y()) for p in poligono]
                                   for poligono in faces[face].shape().toSubpathPolygons(faces[face].sceneTransform())]
        return {nome: [{"svg": self._pintar(grupo), "recorte": contornos.get(face), "arestas": arestas, "solta": solta}
                       for (face, arestas), grupo in grupos] for nome, (solta, grupos) in partes.items()}

    def _pintar(self, itens):
        destino = QtCore.QBuffer()
        destino.open(QtCore.QIODevice.WriteOnly)
        gerador = self._svg.QSvgGenerator()
        gerador.setOutputDevice(destino)
        pintor, opcao = QtGui.QPainter(gerador), QtWidgets.QStyleOptionGraphicsItem()
        for item in itens:
            pintor.save()
            pintor.setTransform(item.sceneTransform())
            item.paint(pintor, opcao, None)
            pintor.restore()
        pintor.end()
        return bytes(destino.data()).decode("utf-8")

    def imagem(self, dados):
        """Pixels RGBA da imagem do logotipo, sobre o papel branco, ou None."""
        if dados.lstrip()[:5] in (b"<?xml", b"<svg "):
            leitor = self._svg.QSvgRenderer(QtCore.QByteArray(dados))
            tamanho = leitor.defaultSize()
            tamanho.scale(LADO_MAXIMO_IMAGEM, LADO_MAXIMO_IMAGEM, QtCore.Qt.KeepAspectRatio)
            imagem = QtGui.QImage(tamanho, QtGui.QImage.Format_ARGB32)
            imagem.fill(0)
            pintor = QtGui.QPainter(imagem)
            leitor.render(pintor)
            pintor.end()
        else:
            imagem = QtGui.QImage.fromData(QtCore.QByteArray(dados))
        if imagem.isNull():
            return None
        if max(imagem.width(), imagem.height()) > LADO_MAXIMO_IMAGEM:
            imagem = imagem.scaled(LADO_MAXIMO_IMAGEM, LADO_MAXIMO_IMAGEM, QtCore.Qt.KeepAspectRatio,
                                   QtCore.Qt.SmoothTransformation)
        imagem = imagem.convertToFormat(QtGui.QImage.Format_RGBA8888)
        linhas = np.frombuffer(bytes(imagem.constBits()), "u1").reshape(imagem.height(), imagem.bytesPerLine())
        return folha_gpu.sem_transparencia(linhas[:, :imagem.width() * 4].reshape(imagem.height(), imagem.width(), 4))


def _cena_do_techdraw(folha):
    """A QGraphicsScene da página, achada por um item posto nela (``getSceneForPage`` falha em algumas versões)."""
    import TechDrawGui

    item = QtWidgets.QGraphicsRectItem(0, 0, 1, 1)
    TechDrawGui.addQGIToScene(folha, item)
    cena = item.scene()
    if cena is not None:
        cena.removeItem(item)
    return cena


class Janela(QtWidgets.QWidget):
    """Uma por documento; a lista escolhe a folha."""

    def __init__(self, doc):
        super().__init__(Gui.getMainWindow(), QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
        self.doc, self.nome_doc = doc, doc.Name
        self.setWindowTitle(f"Folha GPU (teste) - {doc.Label}")
        self.regua, self.camera = Regua(), cena_gpu.Camera()
        self.camera.vista("topo")
        self.folha = self.leitor = self.nome_folha = None  # o nome: a folha pode ser apagada
        self._textos_do_atlas, self._medidas, self._pixels = None, {}, 48
        self._fechada, self._tentativas = False, 0
        self._arrasto, self._andou, self._sob_o_cursor = None, 0, 0
        self.tempos = {}

        self.canvas = rendercanvas.qt.QRenderWidget(self, update_mode="ondemand", max_fps=120, present_method="screen")
        self.contexto = self.canvas.get_context("wgpu")
        self.desenhista = render_gpu.Desenhista("bgra8unorm")
        self.contexto.configure(device=self.desenhista.dispositivo, format="bgra8unorm")
        self.canvas.setMouseTracking(True)
        self.canvas.setMinimumSize(320, 240)
        self.canvas.installEventFilter(self)

        barra = QtWidgets.QHBoxLayout()
        self.lista = QtWidgets.QComboBox()
        self.lista.setMinimumWidth(260)
        self.lista.setToolTip("Folha mostrada")
        self.lista.activated.connect(self._escolher)
        barra.addWidget(self.lista)
        for rotulo, acao, dica in (
                ("Folha inteira", self.enquadrar, "Enquadra a folha inteira"),
                ("Vista selecionada", self.enquadrar_vista, "Enquadra a vista selecionada"),
                ("Atualizar", self.recarregar, "Lê a folha inteira de novo"),
                ("Abrir no TechDraw", self.abrir_no_techdraw, "Abre a página do TechDraw, para editar ou exportar o PDF"),
                ("Comparar", self.comparar, "Move e aproxima a folha aqui e no TechDraw e compara o tempo de cada quadro")):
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
        self.resize(1200, 850)

        self._espera = QtCore.QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.timeout.connect(self.atualizar)
        self._observador = _Observador(self)
        App.addDocumentObserver(self._observador)
        Gui.Selection.addObserver(self._observador)

    # --- folha ------------------------------------------------------------------------------------
    def _tamanho(self):
        escala = self.canvas.devicePixelRatioF()
        return max(int(self.canvas.width() * escala), 1), max(int(self.canvas.height() * escala), 1)

    def _preencher_lista(self):
        paginas = folha_gpu.folhas_do_documento(self.doc)
        self.lista.clear()
        for pagina in paginas:
            self.lista.addItem(pagina.Label, pagina.Name)
        if self.folha is not None:
            self.lista.setCurrentIndex(self.lista.findData(self.nome_folha))
        return paginas

    def _escolher(self, indice):
        pagina = self.doc.getObject(self.lista.itemData(indice))
        if pagina is not None:
            self.mostrar(pagina)

    def mostrar(self, pagina):
        """Troca a folha mostrada."""
        self.folha, self.nome_folha = pagina, pagina.Name
        self.leitor = folha_gpu.Leitor(pagina, self.regua, App.Version())
        self._tentativas = 0
        self._preencher_lista()
        self.recarregar()
        self.enquadrar()
        self.canvas.request_draw(self._desenhar)

    def recarregar(self):
        """Lê a folha e a manda para a placa de vídeo."""
        inicio = time.perf_counter()
        self.leitor.ler()
        self.tempos["ler"] = time.perf_counter() - inicio
        inicio = time.perf_counter()
        textos = folha_gpu.textos_usados(self.leitor.itens)
        usados = {(t["fonte"], linha) for t in textos for linha in t["linhas"]}
        if self._textos_do_atlas is None or not usados <= self._textos_do_atlas:
            imagem, self._medidas, self._pixels = desenhar_atlas(textos)
            self.desenhista.carregar_atlas(imagem)
            self._textos_do_atlas = usados
        self._primeira_moldura = len(self.leitor.nomes)
        cena = regras.montar(self.leitor.itens, self.leitor.tamanho, self._medidas, self._pixels,
                             [(n + self._primeira_moldura, caixa) for n, caixa in self.leitor.caixas.items()])
        self.desenhista.carregar(cena, 2 * self._primeira_moldura)
        minimo, maximo = (np.array(v) for v in self._limites())
        self.camera.abranger(minimo, maximo)
        self.tempos["montar"] = time.perf_counter() - inicio
        self._sob_o_cursor = 0
        self._marcar_selecao()
        self.situacao.setText(self.resumo())
        self.canvas.request_draw()
        if self.leitor.pendentes and self._tentativas < TENTATIVAS_PENDENTES:
            self._tentativas += 1
            self.agendar()

    def _limites(self):
        centro = self.desenhista.cena["centro"]
        return [tuple(v - c for v, c in zip(ponto, centro)) for ponto in self.desenhista.cena["limites"]]

    def resumo(self):
        cena = self.desenhista.cena
        fora = self.leitor.nao_mostradas
        texto = (f"{self.folha.Label}: {len(self.leitor.caixas)} vistas, {len(cena['linhas'])} traços, "
                 f"{len(cena['indices']) // 3} triângulos e {len(cena['textos'])} textos em "
                 f"{self.desenhista.adaptador.info['device']} ({self.desenhista.adaptador.info['backend_type']}).")
        return texto + (f" Só no TechDraw: {', '.join(fora[:4])}{'...' if len(fora) > 4 else ''}." if fora else "")

    def enquadrar(self):
        largura, altura = self._tamanho()
        self.camera.enquadrar(self._limites(), largura / altura)
        self.canvas.request_draw()

    def enquadrar_vista(self):
        numeros = self._selecionadas()
        if not numeros:
            self.situacao.setText("Clique numa vista da folha e depois em Vista selecionada.")
            return
        caixas = np.array([self.leitor.caixas[n] for n in numeros])
        x0, y0 = caixas[:, :2].min(axis=0)
        x1, y1 = caixas[:, 2:].max(axis=0)
        cx, cy, _ = self.desenhista.cena["centro"]
        largura, altura = self._tamanho()
        self.camera.enquadrar(((x0 - cx, y0 - cy, 0.0), (x1 - cx, y1 - cy, 0.0)), largura / altura)
        minimo, maximo = (np.array(v) for v in self._limites())
        self.camera.abranger(minimo, maximo)
        self.canvas.request_draw()

    def _desenhar(self):
        if self._fechada or self.desenhista.cena is None:
            return
        textura = self.contexto.get_current_texture()
        tamanho = textura.size[:2]
        self.desenhista.desenhar(self.camera, textura.create_view(), tamanho, tamanho[1] / self.camera.altura, FUNDO,
                                 plano=True)

    # --- documento e seleção --------------------------------------------------------------------------
    def agendar(self):
        if not self._espera.isActive():  # sem recomeçar a contagem: mudanças seguidas não adiam sem fim
            self._espera.start(ESPERA_MS)

    def atualizar(self):
        """Depois das mudanças no documento."""
        if self._fechada:
            return
        if andamento.rodando():  # um comando está no meio: espera ele acabar
            self._espera.start(ESPERA_MS)
            return
        paginas = self._preencher_lista()
        if any(pagina.Name == self.nome_folha for pagina in paginas):
            self.recarregar()
        elif paginas:
            self.mostrar(paginas[0])
        else:
            self.close()

    def _numero(self, nome):
        """Número da vista do objeto, também do que está dentro de um recorte."""
        if nome in self.leitor.nomes:
            return self.leitor.nomes.index(nome)
        for vista in getattr(self.folha, "Views", []):
            if vista.Name in self.leitor.nomes and any(f.Name == nome for f in getattr(vista, "Views", [])):
                return self.leitor.nomes.index(vista.Name)
        return 0

    def _selecionadas(self):
        numeros = {self._numero(o.Name) for o in Gui.Selection.getSelection(self.nome_doc)}
        return sorted(numeros & set(self.leitor.caixas))

    def _marcar_selecao(self):
        if self.leitor is None:
            return
        primeira, escolhidas = self._primeira_moldura, self._selecionadas()
        visiveis = {*escolhidas, self._sob_o_cursor}
        mudou = self.desenhista.marcar([n + primeira for n in self.leitor.caixas if n not in visiveis],
                                       render_gpu.ESCONDIDO)
        mudou |= self.desenhista.marcar([n + primeira for n in escolhidas], render_gpu.SELECIONADO)
        if mudou:
            self.canvas.request_draw()

    def vista_em(self, x, y):
        """Número da vista no ponto da janela (pixels do Qt), ou 0."""
        largura, altura = max(self.canvas.width(), 1), max(self.canvas.height(), 1)
        mm = self.camera.altura / altura
        centro = self.camera.centro + np.array(self.desenhista.cena["centro"])
        return regras.vista_no_ponto(self.leitor.caixas, centro[0] + (x - largura / 2.0) * mm,
                                     centro[1] - (y - altura / 2.0) * mm)

    def selecionar(self, x, y, somar=False):
        numero = self.vista_em(x, y)
        obj = self.doc.getObject(self.leitor.nomes[numero]) if numero else None
        if not somar:
            Gui.Selection.clearSelection()
        if obj is not None:
            if somar and Gui.Selection.isSelected(obj):
                Gui.Selection.removeSelection(obj)
            else:
                Gui.Selection.addSelection(self.nome_doc, obj.Name)

    def abrir_no_techdraw(self):
        self.folha.ViewObject.doubleClicked()
        Gui.getMainWindow().activateWindow()

    # --- mouse ------------------------------------------------------------------------------------
    def eventFilter(self, alvo, evento):  # noqa: N802
        if alvo is not self.canvas or self._fechada or self.leitor is None:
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
            self._realcar(0)
        return False

    def _realcar(self, numero):
        if numero != self._sob_o_cursor:
            self._sob_o_cursor = numero
            obj = self.doc.getObject(self.leitor.nomes[numero]) if numero else None
            self.situacao.setText(obj.Label if obj is not None else self.resumo())
            self._marcar_selecao()

    def _mover(self, x, y):
        if self._arrasto is None:
            self._realcar(self.vista_em(x, y))
            return
        botao, x0, y0 = self._arrasto
        self._andou += abs(x - x0) + abs(y - y0)
        self._arrasto = (botao, x, y)
        self.camera.mover(x - x0, y - y0, self.canvas.height())
        self.canvas.request_draw()

    # --- comparação -------------------------------------------------------------------------------
    def medir(self, quadros=QUADROS_COMPARACAO):
        """Folha inteira, movida e aproximada um pouco a cada quadro, aqui e na página do TechDraw.

        Returns:
            Tempo mediano de um quadro [ms]: (GPU, só a parte do processador, TechDraw ou None), e os segundos que o
            TechDraw levou para abrir a página (None se já estava aberta).
        """
        principal = Gui.getMainWindow()
        ativa, antes = principal.getActiveWindow(), set(principal.findChildren(QtWidgets.QMdiSubWindow))
        inicio = time.perf_counter()
        self.folha.ViewObject.doubleClicked()
        for _ in range(5):
            QtWidgets.QApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
        abrir = time.perf_counter() - inicio
        novas = set(principal.findChildren(QtWidgets.QMdiSubWindow)) - antes
        pagina = self._pagina_do_techdraw()
        while time.perf_counter() - inicio < abrir + ESPERA_PAGINA_S:  # a janela nova demora a aparecer de fato
            QtWidgets.QApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
            time.sleep(0.01)
        area = pagina.viewport() if pagina is not None else self.canvas
        tamanho = max(area.width(), 1), max(area.height(), 1)
        try:
            techdraw = self._medir_techdraw(pagina, quadros) if pagina is not None else None
        finally:
            if ativa is not None:
                principal.setActiveWindow(ativa)
        camera = cena_gpu.Camera()
        camera.vista("topo")
        camera.enquadrar(self._limites(), tamanho[0] / tamanho[1])
        total, processador, inicial = [], [], camera.altura
        for n in range(quadros + 3):
            camera.altura = inicial * (1.0 + 0.02 * (n % 5))
            camera.mover(3 if n % 2 else -3, 0, tamanho[1])
            inicio = time.perf_counter()
            gasto = self.desenhista.imagem(camera, tamanho, ler=False, escala=tamanho[1] / camera.altura, plano=True)
            total.append((time.perf_counter() - inicio) * 1000.0)
            processador.append(gasto * 1000.0)
        self.canvas.request_draw()
        return (statistics.median(total[3:]), statistics.median(processador[3:]), techdraw), abrir if novas else None

    def _pagina_do_techdraw(self):
        janela = Gui.getMainWindow().findChild(QtWidgets.QMdiArea).activeSubWindow()
        paginas = janela.findChildren(QtWidgets.QGraphicsView) if janela is not None else []
        return paginas[0] if paginas else None

    def _medir_techdraw(self, pagina, quadros):
        guardada = pagina.transform()
        tempos = []
        try:
            pagina.fitInView(pagina.scene().itemsBoundingRect(), QtCore.Qt.KeepAspectRatio)
            base = pagina.transform()
            for n in range(quadros + 3):
                inicio = time.perf_counter()
                pagina.setTransform(base)
                pagina.scale(1.0 / (1.0 + 0.02 * (n % 5)), 1.0 / (1.0 + 0.02 * (n % 5)))
                pagina.viewport().repaint()
                tempos.append((time.perf_counter() - inicio) * 1000.0)
        finally:
            pagina.setTransform(guardada)
        mediana = statistics.median(tempos[3:])
        return mediana if mediana > MINIMO_MS else None

    def comparar(self):
        self.setEnabled(False)
        try:
            (gpu, processador, techdraw), abrir = self.medir()
        finally:
            self.setEnabled(True)
        texto = f"Folha GPU: {gpu:.1f} ms por quadro ({processador:.1f} ms do processador)."
        if techdraw is not None:
            texto += f" TechDraw: {techdraw:.1f} ms."
        if abrir is not None:
            texto += f" Abrir: {self.tempos['ler'] + self.tempos['montar']:.2f} s aqui, {abrir:.2f} s no TechDraw."
        self.raise_()
        self.activateWindow()
        self.situacao.setText(texto)
        App.Console.PrintMessage(f"Folha GPU (teste): {self.resumo()} {texto}\n")

    # --- fim --------------------------------------------------------------------------------------
    def parar(self):
        """Deixa de acompanhar o documento."""
        if not self._fechada:
            self._fechada = True
            self._espera.stop()
            App.removeDocumentObserver(self._observador)
            Gui.Selection.removeObserver(self._observador)
            self.canvas.removeEventFilter(self)
            _janelas.pop(self.nome_doc, None)

    def closeEvent(self, evento):  # noqa: N802
        self.parar()
        self.canvas.close()
        super().closeEvent(evento)


class _Observador:
    """Avisa a janela das mudanças na folha e na seleção."""

    def __init__(self, janela):
        self.janela = janela

    def slotChangedObject(self, obj, prop):  # noqa: N802
        try:
            janela = self.janela
            if obj.Document == janela.doc and folha_gpu.acompanha(janela.folha, obj, prop):
                janela.agendar()
        except (ReferenceError, RuntimeError, AttributeError):
            pass  # objeto sendo apagado

    def slotDeletedObject(self, obj):  # noqa: N802
        try:
            if obj.Document == self.janela.doc and obj.TypeId.startswith("TechDraw::"):
                self.janela.agendar()
        except (ReferenceError, RuntimeError, AttributeError):
            self.janela.agendar()

    def slotDeletedDocument(self, doc):  # noqa: N802
        if getattr(doc, "Name", None) == self.janela.nome_doc or getattr(doc, "Document", None) == self.janela.doc:
            self.janela.parar()
            QtCore.QTimer.singleShot(0, self.janela.close)

    def addSelection(self, *_):  # noqa: N802
        self.janela._marcar_selecao()

    removeSelection = setSelection = clearSelection = addSelection  # noqa: N815


def abrir(doc, folha):
    """Mostra a folha na janela do documento, que é criada na primeira vez."""
    janela = _janelas.get(doc.Name)
    if janela is None:
        janela = _janelas[doc.Name] = Janela(doc)
        janela.show()
    janela.mostrar(folha)
    janela.raise_()
    janela.activateWindow()
    return janela

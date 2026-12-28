"""Folha GPU (protótipo): lê as folhas do TechDraw pelo que as vistas guardam (SVG, textos, arestas).

A página não precisa estar aberta no TechDraw, e nada é gravado no documento. As medidas que dependem do Qt
(tamanho do desenho de um SVG, da letra, os pixels de uma imagem) vêm da ``regua`` que a janela passa, e também a
``cena``: as cotas, os balões, as projeções e as hachuras como o TechDraw as desenha.
"""
import numpy as np

from freecad.Circuits.core import folha_gpu as regras
from freecad.Circuits.core import folhas

PROPRIEDADES = {"X", "Y", "Scale", "Rotation", "Symbol", "Text", "TextSize", "Font", "TextStyle", "TextColor", "LineSpace",
                "Width", "Height", "ShowFrame", "Views", "Template", "EditableTexts", "PageResult", "Visibility",
                "LineWidth", "Source", "Label"}
SIMBOLOS = ("TechDraw::DrawViewSymbol", "TechDraw::DrawViewDraft", "TechDraw::DrawViewArch", "TechDraw::DrawViewSpreadsheet")
SEM_CENA = (*SIMBOLOS, "TechDraw::DrawViewAnnotation", "TechDraw::DrawViewClip", "TechDraw::DrawProjGroup")
HACHURAS = ("TechDraw::DrawHatch", "TechDraw::DrawGeomHatch")
MATRIZ_DA_CENA = (0.1, 0.0, 0.0, -0.1, 0.0, 0.0)  # a cena do TechDraw usa décimos de mm, com o Y para baixo
LARGURA_MOLDURA_DO_RECORTE = 0.35
DESVIO_ARESTA_MM = 0.02


def _numero(valor):
    return float(getattr(valor, "Value", valor))


def folhas_do_documento(doc):
    """Todas as páginas do TechDraw, também as que não são da bancada."""
    return [obj for obj in doc.Objects if obj.TypeId.startswith("TechDraw::DrawPage")]


def folha_da_selecao(doc, selecao):
    """A página selecionada, ou a da vista selecionada; senão a primeira; None se não há."""
    paginas = folhas_do_documento(doc)
    for obj in selecao:
        for pagina in paginas:
            if obj == pagina or obj == pagina.Template or obj in todas_as_vistas(pagina):
                return pagina
    return paginas[0] if paginas else None


def todas_as_vistas(folha):
    """As vistas da folha e as de dentro dos recortes e grupos de projeção."""
    saida, fila = [], list(getattr(folha, "Views", []))
    while fila:
        vista = fila.pop(0)
        if vista not in saida:
            saida.append(vista)
            fila += list(getattr(vista, "Views", []))
    return saida


def _tipo(obj):
    return obj.TypeId.removesuffix("Python")


def acompanha(folha, obj, propriedade):
    """A mudança muda o desenho da folha?"""
    if not obj.TypeId.startswith("TechDraw::"):
        return False
    if obj.TypeId.startswith("TechDraw::DrawPage"):
        return propriedade in PROPRIEDADES
    vistas = todas_as_vistas(folha)
    if _tipo(obj) in HACHURAS:
        origem = obj.Source[0] if obj.Source else None
        return origem in vistas
    if obj in vistas and _tipo(obj) not in SEM_CENA:
        return True
    return propriedade in PROPRIEDADES and (obj in vistas or obj == folha.Template)


def texto_do_modelo(modelo):
    """SVG do modelo da folha (a cópia que o FreeCAD guarda dentro do projeto)."""
    for nome in ("PageResult", "Template"):
        try:
            with open(getattr(modelo, nome), encoding="utf-8") as arquivo:
                return arquivo.read()
        except (OSError, AttributeError, TypeError, UnicodeDecodeError):
            continue
    return ""


class Leitor:
    """As partes de cada vista de uma folha, em mm.

    Attributes:
        itens: [(número, formas)] para ``core.folha_gpu.montar``; 0 é o carimbo.
        nomes: nome do objeto de cada número (``nomes[0]`` é None).
        caixas: {número: (xmin, ymin, xmax, ymax)} de cada vista.
        nao_mostradas: rótulos do que não sabemos desenhar.
        pendentes: há vista que o TechDraw ainda não calculou.
    """

    def __init__(self, folha, regua, versao=("1", "1")):
        self.folha, self.regua = folha, regua
        self.unidade = 1.0 / folhas.unidades_por_mm(versao)
        self.itens, self.nomes, self.caixas = [], [None], {}
        self.nao_mostradas, self.pendentes, self.tamanho = [], False, (420.0, 297.0)
        self._guardados = {}

    def ler(self):
        """Lê a folha; o que não mudou desde a última leitura é reaproveitado."""
        self.itens, self.nomes, self.caixas = [(0, self._carimbo())], [None], {}
        self.nao_mostradas, self.pendentes = [], False
        antigos, self._guardados = self._guardados, {}
        self._antigos = antigos
        vistas = list(getattr(self.folha, "Views", []))
        precisa = any(_tipo(vista) not in SEM_CENA for vista in todas_as_vistas(self.folha))
        self._cena = self.regua.cena(self.folha) if precisa else {}
        # a cota fica por cima da vista cotada, qualquer que seja a ordem na folha
        vistas.sort(key=lambda vista: _tipo(vista) not in SEM_CENA and not hasattr(vista, "getVisibleEdges"))
        dentro = [filha for vista in vistas for filha in getattr(vista, "Views", [])]
        for vista in vistas:
            if vista in dentro or not getattr(vista.ViewObject, "Visibility", True):
                continue
            try:
                lida = self._vista(vista, 0.0, 0.0)
            except Exception:  # uma vista com defeito não pode esconder as outras
                lida = None
            if lida is None:
                self.nao_mostradas.append(vista.Label)
                continue
            formas, caixa = lida
            numero = len(self.nomes)
            self.nomes.append(vista.Name)
            self.itens.append((numero, formas))
            if caixa:
                self.caixas[numero] = caixa

    def _carimbo(self):
        modelo = getattr(self.folha, "Template", None)
        if modelo is None:
            return []
        self.tamanho = (_numero(modelo.Width) or 420.0, _numero(modelo.Height) or 297.0)
        svg = texto_do_modelo(modelo)
        _, _, matriz = regras.pagina(svg)
        return self._com_imagens(regras.ler_svg(svg, matriz, dict(getattr(modelo, "EditableTexts", None) or {})))

    def _com_imagens(self, formas):
        for forma in formas:
            if forma["tipo"] == "imagem":
                forma["pixels"] = self.regua.imagem(forma["dados"])
        return formas

    def _vista(self, vista, x0, y0):
        """(formas, caixa) da vista, ou None se não sabemos desenhar o tipo dela."""
        tipo = _tipo(vista)
        x, y = x0 + _numero(vista.X), y0 + _numero(vista.Y)
        if tipo in SIMBOLOS:
            return self._simbolo(vista, tipo, x, y)
        if tipo == "TechDraw::DrawViewAnnotation":
            return self._titulo(vista, x, y)
        if tipo == "TechDraw::DrawViewClip":
            meia, meia_altura = _numero(vista.Width) / 2.0, _numero(vista.Height) / 2.0
            caixa = (x - meia, y - meia_altura, x + meia, y + meia_altura)
            formas = regras.recortar(self._filhas(vista, x, y), caixa)
            if getattr(vista, "ShowFrame", False):
                borda = [(caixa[0], caixa[1]), (caixa[2], caixa[1]), (caixa[2], caixa[3]), (caixa[0], caixa[3])]
                formas.append(_linhas([(borda + borda[:1], True)], LARGURA_MOLDURA_DO_RECORTE))
            return formas, caixa
        if tipo not in SEM_CENA and self._cena.get(vista.Name):
            return self._da_cena(vista)
        if hasattr(vista, "getVisibleEdges"):
            return self._arestas(vista, x, y)
        if tipo == "TechDraw::DrawProjGroup":
            formas = self._filhas(vista, x, y)
            return formas, regras.limites(formas)
        return None

    def _da_cena(self, vista):
        """O que o próprio TechDraw desenha: cota, balão, projeção com as faces, as hachuras e as linhas ocultas."""
        formas, arestas, matriz = [], [], MATRIZ_DA_CENA
        dona = _vista_dona(vista)
        if dona is not None and self._cena[vista.Name][0]["solta"]:
            matriz = regras.compor((1.0, 0.0, 0.0, 1.0, _numero(dona.X), _numero(dona.Y)), matriz)
        for parte in self._cena[vista.Name]:
            lidas = self._com_imagens(regras.ler_svg(parte["svg"], matriz))
            if parte["recorte"]:
                lidas = regras.recortar_na_face(lidas, [[regras.aplicar(matriz, *p) for p in contorno]
                                                        for contorno in parte["recorte"]])
            formas += lidas
            if parte["arestas"]:
                arestas += [forma for forma in lidas if forma["tipo"] == "linha"]
        if hasattr(vista.ViewObject, "LineWidth"):
            largura = _numero(vista.ViewObject.LineWidth)
            if hasattr(vista, "getVisibleEdges"):
                _acertar_largura(arestas, largura)
            else:  # cota e balão: na página nunca aberta, parte das linhas ainda está fina
                for forma in formas:
                    if forma["tipo"] == "linha":
                        forma["largura"] = largura
        if hasattr(vista, "getVisibleEdges"):
            self.pendentes = self.pendentes or not vista.getVisibleEdges()
        return formas, regras.limites(formas)

    def _filhas(self, vista, x, y):
        formas = []
        for filha in vista.Views:
            if getattr(filha.ViewObject, "Visibility", True):
                lida = self._vista(filha, x, y)
                formas += lida[0] if lida else []
        return formas

    def _simbolo(self, vista, tipo, x, y):
        giro, escala = _numero(getattr(vista, "Rotation", 0.0)), _numero(vista.Scale)
        chave = (vista.Symbol, escala, x, y, giro)
        guardado = self._antigos.get(vista.Name)
        if guardado is None or guardado[0] != chave:
            unidade = 1.0 / folhas.PX_POR_MM if tipo.endswith("Spreadsheet") else self.unidade
            *caixa, ampliacao = self.regua.svg(vista.Symbol)
            matriz = regras.matriz_da_vista(caixa, unidade * ampliacao * escala, x, y, giro)
            formas = self._com_imagens(regras.ler_svg(vista.Symbol, matriz))
            cantos = [regras.aplicar(matriz, caixa[0] + dx * caixa[2], caixa[1] + dy * caixa[3])
                      for dx in (0, 1) for dy in (0, 1)]
            xs, ys = zip(*cantos)
            guardado = (chave, formas, (min(xs), min(ys), max(xs), max(ys)))
        self._guardados[vista.Name] = guardado
        return guardado[1], guardado[2]

    def _titulo(self, vista, x, y):
        """As linhas alinhadas à esquerda, com o bloco centrado no X, Y; o ``TextSize`` é a altura das maiúsculas."""
        linhas = [str(linha) for linha in vista.Text]
        nome = regras.fonte(str(vista.Font), "bold" if "Bold" in str(getattr(vista, "TextStyle", "")) else "")
        subida, descida, entrelinha, maiuscula = self.regua.letra(nome)
        altura = _numero(vista.TextSize) / maiuscula
        passo = entrelinha * altura * _numero(getattr(vista, "LineSpace", 100)) / 100.0
        cor = (*tuple(getattr(vista, "TextColor", (0.0, 0.0, 0.0)))[:3], 1.0)
        meia = max([self.regua.largura(nome, linha) for linha in linhas] or [0.0]) * altura / 2.0
        meia_altura = len(linhas) * passo / 2.0
        base = y + meia_altura - (passo - (subida + descida) * altura) / 2.0 - subida * altura
        formas = [{"tipo": "texto", "texto": linha, "matriz": (1.0, 0.0, 0.0, -1.0, x - meia, base - n * passo),
                   "altura": altura, "ancora": "start", "fonte": nome, "cor": cor}
                  for n, linha in enumerate(linhas) if linha.strip()]
        return formas, (x - meia, y - meia_altura, x + meia, y + meia_altura)

    def _arestas(self, vista, x, y):
        """Vista de projeção do próprio TechDraw: as arestas visíveis, já na escala e com o Y para baixo."""
        arestas = vista.getVisibleEdges()
        self.pendentes = self.pendentes or not arestas
        largura = _numero(getattr(vista.ViewObject, "LineWidth", 0.7))
        linhas = [([(x + p.x, y - p.y) for p in aresta.discretize(Deflection=DESVIO_ARESTA_MM)], False)
                  for aresta in arestas]
        formas = [_linhas(linhas, largura)] if linhas else []
        return formas, regras.limites(formas)


def _vista_dona(vista):
    """A vista cotada, ou apontada pelo balão: a posição da cota é a partir dela."""
    referencias = getattr(vista, "References2D", None)
    if referencias:
        return referencias[0][0]
    return getattr(vista, "SourceView", None) or getattr(vista, "LeaderParent", None)


def _acertar_largura(arestas, largura):
    """O FreeCAD 26.3 muda a espessura das arestas com a aproximação da página: volta à da vista."""
    cheias = [forma["largura"] for forma in arestas if not forma["traco"]]
    if not cheias or any(abs(valor - largura) < 0.01 * largura for valor in cheias):
        return
    fator = largura / max(set(cheias), key=cheias.count)
    for forma in arestas:
        forma["largura"] *= fator
        forma["traco"] = tuple(passo * fator for passo in forma["traco"])


def _linhas(linhas, largura):
    return {"tipo": "linha", "linhas": linhas, "cor": (0.0, 0.0, 0.0, 1.0), "largura": largura, "traco": (), "ponta": "round"}


def textos_usados(itens):
    """{(fonte, linha)} para o atlas, no formato dos textos de ``core.cena_gpu``."""
    return [{"fonte": fonte, "linhas": [texto]} for fonte, texto in
            sorted({(f["fonte"], f["texto"]) for _, formas in itens for f in formas if f["tipo"] == "texto"})]


def sem_transparencia(pixels):
    """Imagem RGBA sobre o papel branco; o que é quase transparente some."""
    pixels = pixels.astype("f4")
    alfa = pixels[:, :, 3:] / 255.0
    cores = np.round(pixels[:, :, :3] * alfa + 255.0 * (1.0 - alfa))
    return np.dstack([cores, np.where(alfa > 0.02, 255, 0)]).astype("u1")

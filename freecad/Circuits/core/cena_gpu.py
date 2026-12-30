"""Vista GPU (protótipo): a cena do FreeCAD em poucos blocos para a placa de vídeo, e a câmera.

O Coin3D percorre os nós de cada objeto a cada quadro. Aqui todos os objetos viram três blocos
(triângulos, linhas e textos), e cada vértice leva o número do objeto dele: a placa desenha tudo em
quatro chamadas, qualquer que seja a quantidade de objetos.
"""
import math

import numpy as np

VERTICE = np.dtype([("pos", "f4", 3), ("normal", "f4", 3), ("cor", "u1", 4), ("ident", "u4")])
LINHA = np.dtype([("p0", "f4", 3), ("p1", "f4", 3), ("cor", "u1", 4), ("ident", "u4"), ("largura", "f4"),
                  ("traco", "u4")])
# retângulo do texto: canto de baixo à esquerda, lado (largura) e altura, e o recorte no atlas (u0, v0, u1, v1)
TEXTO = np.dtype([("pos", "f4", 3), ("lado", "f4", 3), ("alto", "f4", 3), ("uv", "f4", 4), ("cor", "u1", 4),
                  ("ident", "u4")])
VISTAS = {"topo": (0.0, 90.0), "frente": (0.0, 0.0), "direita": (90.0, 0.0),
          "iso": (45.0, math.degrees(math.atan(1 / math.sqrt(2))))}  # giro, inclinação [graus]
MARGEM = 1.05
TAMANHO_BLOCO = 256  # triângulos, linhas ou textos que são mostrados ou pulados juntos
MAXIMO_BLOCOS = 4096
MAXIMO_CHAMADAS = 48  # trechos por quadro: cada chamada à placa custa mais que desenhar um vão pequeno
TRACOS = {"Dashed": 1, "Dotted": 2, "Dashdot": 3}  # DrawStyle do FreeCAD; o resto é linha cheia
FOLGA_ATLAS = 8  # px entre os textos do atlas


# --- Leitura dos campos do Coin -------------------------------------------------------------------
def ler_campo(texto, tipo, largura=None):
    """Campo múltiplo do Coin (``SoMField.get()``: ``[ 0 0 0, 1 2 3 ]``) em um vetor do numpy.

    Ler o texto de uma vez é muito mais rápido que pedir valor por valor ao pivy.
    """
    valores = np.array(texto.replace("[", " ").replace("]", " ").replace(",", " ").split(), dtype="f8").astype(tipo)
    return valores if largura is None else valores.reshape(-1, largura)


def triangulos(indices):
    """``coordIndex`` do SoBrepFaceSet (três índices e -1) em uma linha por triângulo."""
    indices = np.asarray(indices)
    n = len(indices) // 4
    return indices[:n * 4].reshape(-1, 4)[:, :3]


def segmentos(indices):
    """``coordIndex`` do SoBrepEdgeSet (polilinhas separadas por -1) em pares de pontos."""
    indices = np.asarray(indices)
    if len(indices) < 2:
        return np.zeros((0, 2), "i4")
    pares = np.stack([indices[:-1], indices[1:]], axis=1)
    return pares[(pares >= 0).all(axis=1)]


def arestas_dos_segmentos(indices):
    """Número da aresta (a partir de 0) de cada par de ``segmentos``."""
    indices = np.asarray(indices)
    if len(indices) < 2:
        return np.zeros(0, "i4")
    return np.cumsum(indices < 0)[:-1][(indices[:-1] >= 0) & (indices[1:] >= 0)]


# --- Montagem -------------------------------------------------------------------------------------
def _rgba(cor):
    cor = tuple(cor)
    return [int(round(min(max(v, 0.0), 1.0) * 255)) for v in (cor if len(cor) == 4 else (*cor[:3], 1.0))]


def _vertices(peca):
    v = np.zeros(len(peca["pontos"]), VERTICE)
    v["pos"], v["normal"], v["ident"] = peca["pontos"], peca["normais"], peca["ident"]
    cores = np.array([_rgba(cor) for cor in peca["cores"]], "u1")
    v["cor"] = cores[0]
    if len(cores) > 1 and len(cores) == len(peca["partes"]):  # as faces do Part não dividem vértices
        por_triangulo = np.repeat(cores, peca["partes"], axis=0)
        n = min(len(por_triangulo), len(peca["triangulos"]))
        v["cor"][peca["triangulos"][:n].ravel()] = np.repeat(por_triangulo[:n], 3, axis=0)
    return v


def _linhas(peca):
    pares = peca["segmentos"]
    linhas = np.zeros(len(pares), LINHA)
    linhas["p0"], linhas["p1"] = peca["pontos"][pares[:, 0]], peca["pontos"][pares[:, 1]]
    linhas["cor"], linhas["ident"], linhas["largura"] = _rgba(peca["cor_linha"]), peca["ident"], peca["largura"]
    linhas["traco"] = TRACOS.get(peca.get("tracejado"), 0)
    return linhas


def arrumar_atlas(tamanhos, largura):
    """Lugar (x, y) de cada texto (largura, altura) [px] numa imagem só, em fileiras, e o tamanho dela."""
    lugares, x, y, fileira = [], FOLGA_ATLAS, FOLGA_ATLAS, 0
    for w, h in tamanhos:
        if x > FOLGA_ATLAS and x + w + FOLGA_ATLAS > largura:
            x, y, fileira = FOLGA_ATLAS, y + fileira + FOLGA_ATLAS, 0
        lugares.append((x, y))
        x, fileira = x + w + FOLGA_ATLAS, max(fileira, h)
    altura = y + fileira + FOLGA_ATLAS
    return lugares, (largura, -(-altura // 16) * 16)


def retangulos_dos_textos(textos, medidas, pixels):
    """Vetor ``TEXTO`` com um retângulo por linha de texto.

    Args:
        textos: de ``services.cena_gpu.texto`` (a base das letras da primeira linha na posição do objeto).
        medidas: {(fonte, linha): (largura, altura, subida, recorte no atlas)} em pixels do atlas.
        pixels: altura da fonte no atlas.
    """
    saida = []
    for t in textos:
        eixo_x, eixo_y, origem = t["matriz"][:3, 0], t["matriz"][:3, 1], t["matriz"][:3, 3]
        escala = t["altura"] / pixels
        for n, linha in enumerate(t["linhas"]):
            if (t["fonte"], linha) not in medidas:
                continue
            largura, altura, subida, uv = medidas[t["fonte"], linha]
            x = {"Center": -0.5, "Right": -1.0}.get(t["alinhamento"], 0.0) * largura * escala
            y = -n * t["passo"] - (altura - subida) * escala
            saida.append((origem + eixo_x * x + eixo_y * y, eixo_x * largura * escala, eixo_y * altura * escala, uv,
                          _rgba(t["cor"]), t["ident"]))
    return np.array(saida, TEXTO) if saida else np.zeros(0, TEXTO)


def montar(pecas, textos=None):
    """Junta as peças em blocos.

    Args:
        pecas: dicionários com ``ident`` (número do objeto, a partir de 1), ``pontos`` (n, 3) em mm, já
            na posição global, ``normais``, ``triangulos``, ``segmentos``, ``cores`` (RGBA de 0 a 1, uma,
            ou uma por face), ``partes`` (triângulos de cada face), ``cor_linha``, ``largura`` [px] e, se
            houver, ``tracejado`` (DrawStyle).
        textos: vetor ``TEXTO`` com as posições globais.

    Returns:
        ``vertices``, ``indices`` (os ``opacos`` primeiros são os opacos), ``linhas``, ``textos``,
        ``centro`` (já descontado das posições) e ``limites`` globais.
    """
    textos = np.zeros(0, TEXTO) if textos is None else textos.copy()
    pecas = [p for p in pecas if len(p["pontos"])]
    extremos = [(p["pontos"].min(axis=0), p["pontos"].max(axis=0)) for p in pecas]
    if len(textos):
        extremos.append((textos["pos"].min(axis=0), textos["pos"].max(axis=0)))
    minimo = np.min([e[0] for e in extremos], axis=0) if extremos else np.zeros(3)
    maximo = np.max([e[1] for e in extremos], axis=0) if extremos else np.zeros(3)
    centro = (minimo + maximo) / 2.0

    com_faces = [p for p in pecas if len(p["triangulos"])]
    com_faces.sort(key=lambda p: min(tuple(cor)[3] if len(cor) == 4 else 1.0 for cor in p["cores"]) < 1.0)
    vertices, indices, inicio, opacos = [], [], {}, 0
    total = 0
    for p in pecas:  # na ordem dada: o vértice não muda de lugar por ser transparente
        if len(p["triangulos"]):
            inicio[id(p)] = total
            vertices.append(_vertices(p))
            total += len(p["pontos"])
    for p in com_faces:
        indices.append((p["triangulos"] + inicio[id(p)]).ravel())
        if all(len(cor) < 4 or tuple(cor)[3] >= 1.0 for cor in p["cores"]):
            opacos += len(indices[-1])
    linhas = [_linhas(p) for p in pecas if len(p["segmentos"])]
    vertices = np.concatenate(vertices) if vertices else np.zeros(0, VERTICE)
    linhas = np.concatenate(linhas) if linhas else np.zeros(0, LINHA)
    vertices["pos"] -= centro.astype("f4")
    linhas["p0"] -= centro.astype("f4")
    linhas["p1"] -= centro.astype("f4")
    textos["pos"] -= centro.astype("f4")
    return {"vertices": vertices, "indices": np.concatenate(indices).astype("u4") if indices else np.zeros(0, "u4"),
            "opacos": opacos, "linhas": linhas, "textos": textos, "centro": tuple(float(v) for v in centro),
            "limites": (tuple(float(v) for v in minimo), tuple(float(v) for v in maximo))}


# --- Só o que está na tela ------------------------------------------------------------------------
def _caixas(pontas, inicio, tamanho):
    """Blocos seguidos de ``tamanho`` elementos: (começos, fins, meios, metades). ``pontas``: (n, pontos, 3)."""
    n = len(pontas)
    if not n:
        return None
    comecos = np.arange(0, n, tamanho)
    minimos = np.minimum.reduceat(pontas.min(axis=1), comecos).astype(float)
    maximos = np.maximum.reduceat(pontas.max(axis=1), comecos).astype(float)
    return (inicio + comecos, inicio + np.append(comecos[1:], n), (minimos + maximos) / 2.0, (maximos - minimos) / 2.0)


def blocos(cena, tamanho=None):
    """Divide a cena de ``montar`` em blocos de elementos seguidos, com a caixa de cada um, para ``na_tela``.

    Args:
        tamanho: elementos por bloco; sem ele, ``TAMANHO_BLOCO``, ou mais numa cena muito grande.
    """
    def por_bloco(quantos):
        return tamanho or max(TAMANHO_BLOCO, quantos // MAXIMO_BLOCOS + 1)

    triangulos_, opacos = cena["indices"].reshape(-1, 3), cena["opacos"] // 3
    linhas, textos = cena["linhas"], cena["textos"]
    saida = {}
    for nome, inicio, fim in (("indices", 0, opacos), ("vidros", opacos, len(triangulos_))):
        partes = triangulos_[inicio:fim]
        saida[nome] = _caixas(cena["vertices"]["pos"][partes], inicio, por_bloco(len(partes)))
    saida["linhas"] = _caixas(np.stack([linhas["p0"], linhas["p1"]], axis=1), 0, por_bloco(len(linhas)))
    pos, lado, alto = textos["pos"], textos["lado"], textos["alto"]
    saida["textos"] = _caixas(np.stack([pos, pos + lado, pos + alto, pos + lado + alto], axis=1), 0,
                              por_bloco(len(textos)))
    return saida


def _juntar(comecos, fins):
    """Trechos seguidos num só; com mais de ``MAXIMO_CHAMADAS``, fecha também os menores vãos entre eles."""
    vaos = comecos[1:] - fins[:-1]
    corte = 0
    if np.count_nonzero(vaos) >= MAXIMO_CHAMADAS:
        corte = np.partition(vaos, -MAXIMO_CHAMADAS)[-MAXIMO_CHAMADAS]
    quebras = np.nonzero(vaos > corte)[0]
    return list(zip(comecos[np.r_[0, quebras + 1]].tolist(), fins[np.r_[quebras, len(fins) - 1]].tolist()))


def na_tela(divisao, matriz, mira=(0.0, 0.0, 1.0, 1.0), folga=(0.0, 0.0)):
    """O que tocar a janela: {"indices", "vidros", "linhas", "textos"} com os trechos (começo, fim) a desenhar.

    Args:
        divisao: de ``blocos``.
        matriz: de ``Camera.matriz``.
        mira: (x, y, ampliação em x, em y) da parte da janela que será vista.
        folga: quanto passar da borda em x e em y (de -1 a 1): a espessura das linhas.
    """
    eixos, resto = matriz[:2, :3], matriz[:2, 3]
    limite = 1.0 / np.array(mira[2:]) + np.array(folga)
    saida = {}
    for nome, caixas in divisao.items():
        saida[nome] = []
        if caixas is None:
            continue
        comecos, fins, meios, metades = caixas
        longe = np.abs(meios @ eixos.T + resto - np.array(mira[:2]))
        vistos = (longe <= metades @ np.abs(eixos).T + limite).all(axis=1)
        if vistos.any():
            vezes = 3 if nome in ("indices", "vidros") else 1
            saida[nome] = [(a * vezes, b * vezes) for a, b in _juntar(comecos[vistos], fins[vistos])]
    return saida


# --- Câmera ---------------------------------------------------------------------------------------
class Camera:
    """Câmera ortográfica que gira em volta de um centro (coordenadas já sem o centro da cena)."""

    def __init__(self):
        self.giro, self.inclinacao = VISTAS["iso"]
        self.torcao = 0.0  # graus que a vista está tombada em volta do eixo do olhar
        self.centro = np.zeros(3)
        self.altura = 1000.0  # mm mostrados na altura da janela
        self._meio, self._raio = np.zeros(3), 1000.0

    def eixos(self):
        """(direita, para cima, para a frente) da câmera."""
        g, i = math.radians(self.giro), math.radians(self.inclinacao)
        direita = np.array([math.cos(g), math.sin(g), 0.0])
        chao = np.array([-math.sin(g), math.cos(g), 0.0])
        z = np.array([0.0, 0.0, 1.0])
        cima, frente = chao * math.sin(i) + z * math.cos(i), chao * math.cos(i) - z * math.sin(i)
        if self.torcao:
            c, s = math.cos(math.radians(self.torcao)), math.sin(math.radians(self.torcao))
            direita, cima = direita * c + cima * s, cima * c - direita * s
        return direita, cima, frente

    def orientar(self, direita, frente):
        """Vira para os eixos dados (unitários), que podem vir tombados da navegação do FreeCAD."""
        self.inclinacao = math.degrees(math.asin(max(min(-float(frente[2]), 1.0), -1.0)))
        self.torcao = 0.0
        if math.hypot(frente[0], frente[1]) < 1e-4:  # em planta não há o que tombar: é tudo giro
            self.inclinacao = math.copysign(90.0, self.inclinacao)
            self.giro = math.degrees(math.atan2(direita[1], direita[0])) % 360.0
            return
        self.giro = math.degrees(math.atan2(-frente[0], frente[1])) % 360.0
        de_pe, cima, _ = self.eixos()
        torcao = math.degrees(math.atan2(float(cima @ direita), float(de_pe @ direita)))
        self.torcao = 0.0 if abs(torcao) < 1e-3 else torcao

    def olhar_para(self, ponto):
        """Põe ``ponto`` no meio da janela; o centro fica na profundidade do modelo."""
        frente = self.eixos()[2]
        self.centro = np.asarray(ponto, float) + frente * float((self._meio - ponto) @ frente)

    def matriz(self, proporcao):
        """Matriz 4 x 4 do modelo para o recorte da GPU (x e y de -1 a 1, z de 0, perto, a 1)."""
        direita, cima, frente = self.eixos()
        fundo = self._raio + float(np.linalg.norm(self.centro - self._meio)) + 1.0
        m = np.eye(4)
        for linha, eixo, escala in ((0, direita, 2.0 / (self.altura * proporcao)), (1, cima, 2.0 / self.altura),
                                    (2, frente, 0.5 / fundo)):
            m[linha, :3] = eixo * escala
            m[linha, 3] = -float(eixo @ self.centro) * escala
        m[2, 3] += 0.5
        return m

    def vista(self, nome):
        self.giro, self.inclinacao = VISTAS[nome]
        self.torcao = 0.0

    def mover(self, dx, dy, altura_px):
        """Arrasta a cena com o mouse [px]."""
        direita, cima, _ = self.eixos()
        self.centro = self.centro + (cima * dy - direita * dx) * self.altura / max(altura_px, 1)

    def aproximar(self, fator, x, y, proporcao):
        """Muda a escala mantendo parado o ponto sob o cursor (x, y de -1 a 1)."""
        direita, cima, _ = self.eixos()
        nova = min(max(self.altura * fator, 0.1), 1e8)
        self.centro = self.centro + (direita * x * proporcao + cima * y) * (self.altura - nova) / 2.0
        self.altura = nova

    def abranger(self, minimo, maximo):
        """Diz o tamanho do modelo, para nada ser cortado na frente nem atrás; não move a câmera."""
        self._meio = (minimo + maximo) / 2.0
        self._raio = max(float(np.linalg.norm(maximo - minimo)) / 2.0, 1.0)

    def enquadrar(self, limites, proporcao):
        minimo, maximo = (np.array(v, float) for v in limites)
        cantos = np.array([[x, y, z] for x in (minimo[0], maximo[0]) for y in (minimo[1], maximo[1])
                           for z in (minimo[2], maximo[2])])
        self.abranger(minimo, maximo)
        self.centro = self._meio
        direita, cima, _ = self.eixos()
        largura, altura = (float(np.ptp(cantos @ eixo)) for eixo in (direita, cima))
        self.altura = max(altura, largura / proporcao, 1.0) * MARGEM


def mais_perto_do_centro(imagem):
    """Número do objeto mais perto do meio da imagem de números (0 = nenhum)."""
    ys, xs = np.nonzero(imagem)
    if not len(ys):
        return 0
    cy, cx = (imagem.shape[0] - 1) / 2.0, (imagem.shape[1] - 1) / 2.0
    k = int(np.argmin((ys - cy) ** 2 + (xs - cx) ** 2))
    return int(imagem[ys[k], xs[k]])

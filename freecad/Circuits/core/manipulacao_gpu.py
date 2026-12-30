"""Vista GPU: contas de quem edita nela. O ponto sob o cursor, o arraste com snap e o que é desenhado por cima."""
import math

import numpy as np

from freecad.Circuits.core import alinhamento, cena_gpu

INCLINACAO_MINIMA = 0.3  # seno do ângulo com o chão: mais deitada que isto, a vista não serve para mover na planta
MARCADOR_PX = 7.0
BORDA_PX = 30  # da vista normal, para o snap procurar em volta do cursor
CANTO_PX = 170  # o cubo de navegação, num dos cantos dela, fica com os cliques que caem nele
FOLGA_CUBO_PX = 12
PASSO_GRADE_MM = 100.0
COR_SNAP = (0.85, 0.1, 0.75)
COR_MOVENDO = (0.11, 0.55, 0.95)
ROTULOS = {"vertice": "Snap: vértice", "meio": "Snap: ponto médio", "aresta": "Snap: aresta/parede",
           "alinhado": "Snap: alinhado a símbolo", "grade": f"Snap: grade {PASSO_GRADE_MM:g} mm"}

AFASTAMENTO_NOME_PX = 16  # do cursor ao nome do snap
# tipo do snap (os do Draft, ``Snapper.cursorMode``, e os de ``ROTULOS``) -> nome ao lado do cursor
NOMES_SNAP = {
    "endpoint": "Extremidade", "midpoint": "Meio", "center": "Centro", "angle": "Quadrante",
    "intersection": "Interseção", "perpendicular": "Perpendicular", "passive": "Próximo", "extension": "Extensão",
    "parallel": "Paralelo", "ortho": "Ortogonal", "grid": "Grade", "special": "Ligação",
    "vertice": "Extremidade", "meio": "Meio", "aresta": "Próximo", "alinhado": "Alinhado", "grade": "Grade"}
_CIRCULO = [(math.cos(a * math.pi / 8.0), math.sin(a * math.pi / 8.0)) for a in range(17)]
_QUADRADO = [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
_XIS = [[(-1, -1), (1, 1)], [(-1, 1), (1, -1)]]
# nome -> linhas do marcador, de -1 a 1: um desenho por snap, os usuais nos programas de CAD
_MARCADORES = {
    "Extremidade": [_QUADRADO],
    "Meio": [[(-1, -0.8), (1, -0.8), (0, 1), (-1, -0.8)]],
    "Centro": [_CIRCULO],
    "Quadrante": [[(-1, 0), (0, -1), (1, 0), (0, 1), (-1, 0)]],
    "Interseção": _XIS,
    "Perpendicular": [[(-1, 1), (-1, -1), (1, -1)], [(-1, 0), (0, 0), (0, -1)]],
    "Próximo": [[(-1, 1), (1, 1), (-1, -1), (1, -1), (-1, 1)]],
    "Extensão": [[(-1, 0), (-0.5, 0)], [(-0.2, 0), (0.2, 0)], [(0.5, 0), (1, 0)], [(0, -0.4), (0, 0.4)]],
    "Paralelo": [[(-1, -0.6), (0.4, 1)], [(-0.4, -1), (1, 0.6)]],
    "Ortogonal": [[(-1, 1), (-1, -1), (1, -1)]],
    "Grade": [[(-1, 0), (1, 0)], [(0, -1), (0, 1)]],
    "Ligação": [_CIRCULO, *([(x * 0.7, y * 0.7) for x, y in linha] for linha in _XIS)],
    "Alinhado": [[(-1, 0), (1, 0)], [(0, -1), (0, 1)], _QUADRADO],
}


def raio(camera, x, y, proporcao):
    """Ponto do plano da tela que passa pelo centro da câmera, sob o cursor (x, y de -1 a 1)."""
    direita, cima, _ = camera.eixos()
    return camera.centro + (direita * x * proporcao + cima * y) * camera.altura / 2.0


def sob_o_cursor(camera, x, y, proporcao, ponto):
    """Lugar na linha do cursor com a mesma profundidade de ``ponto`` (nas coordenadas da câmera)."""
    frente = camera.eixos()[2]
    lugar = raio(camera, x, y, proporcao)
    return lugar + frente * float((np.asarray(ponto, float) - lugar) @ frente)


def ponto_no_plano(camera, x, y, proporcao, z):
    """Ponto da cota ``z`` sob o cursor, ou None se a vista está de lado (nas coordenadas da câmera)."""
    frente = camera.eixos()[2]
    if abs(frente[2]) < INCLINACAO_MINIMA:
        return None
    ponto = raio(camera, x, y, proporcao)
    return ponto + frente * (z - ponto[2]) / frente[2]


def lugar_na_vista(x, y, tamanho):
    """Pixel da vista normal que recebe o cursor (x, y) da Vista GPU.

    Longe dos cantos (``CANTO_PX``) e diferente em cada ponto: o Draft encerra a linha quando dois cliques caem no
    mesmo pixel.
    """
    def lugar(v, lado):
        margem = max(min(CANTO_PX, lado // 2 - 20), BORDA_PX)
        return lado // 2 if lado <= 2 * margem else margem + int(v) % (lado - 2 * margem)

    return lugar(x, tamanho[0]), lugar(y, tamanho[1])


def lugar_do_cubo(canto, lado, largura, altura):
    """(x, y, largura, altura) do quadro do cubo de navegação na aba.

    Args:
        canto: a preferência do FreeCAD: 0 e 1 em cima (esquerda, direita), 2 e 3 embaixo.
        lado: tamanho do cubo [px].
    """
    w, h = min(lado + FOLGA_CUBO_PX, largura), min(lado + FOLGA_CUBO_PX, altura)
    return (largura - w if canto in (1, 3) else 0), (altura - h if canto in (2, 3) else 0), w, h


class Arraste:
    """Objetos sendo levados com o mouse: a base do que foi agarrado prende nos alvos do snap.

    Attributes:
        dx, dy: deslocamento de todos os objetos [mm].
        graus: giro de cada objeto em volta da base dele.
        tipo: o que prendeu a base (chave de ``ROTULOS``) ou None.
    """

    def __init__(self, base, cursor, alvos=None, referencias=()):
        self.base, self.cursor = base, cursor
        self.alvos, self.referencias = alvos or {}, list(referencias)
        self.geometria, self.alinhado, self.grade = True, True, False
        self.dx = self.dy = self.graus = 0.0
        self.tipo = None

    def mover(self, cursor, tolerancia, eixo=False):
        """Args:
            tolerancia: alcance do snap [mm].
            eixo: anda só na horizontal ou só na vertical, a direção em que andou mais.
        """
        solto = (self.base[0] + cursor[0] - self.cursor[0], self.base[1] + cursor[1] - self.cursor[1])
        preso = alinhamento.snap_ponto(
            solto, tolerancia, vertices=self.alvos.get("vertices", ()), meios=self.alvos.get("meios", ()),
            segmentos=self.alvos.get("segmentos", ()), referencias=self.referencias,
            passo_grade=PASSO_GRADE_MM if self.grade else 0.0, usar_geometria=self.geometria,
            usar_alinhamento=self.alinhado, linhas=self.alvos.get("linhas"))
        self.dx, self.dy = preso["ponto"][0] - self.base[0], preso["ponto"][1] - self.base[1]
        self.tipo = preso["tipo"]
        if eixo:
            if abs(solto[0] - self.base[0]) >= abs(solto[1] - self.base[1]):
                self.dy = 0.0
            else:
                self.dx = 0.0

    def tecla(self, letra, shift=False):
        """R, S, L e G, como na inserção de símbolos; devolve o aviso, ou None se a tecla não é do arraste."""
        if letra == "R":
            self.graus = (self.graus + (45.0 if shift else 90.0)) % 360.0
            return f"Giro de {self.graus:g}°."
        if letra == "S":
            self.geometria = not self.geometria
            return "Snap geométrico " + ("ligado." if self.geometria else "desligado.")
        if letra == "L":
            self.alinhado = not self.alinhado
            return "Alinhamento automático " + ("ligado." if self.alinhado else "desligado.")
        if letra == "G":
            self.grade = not self.grade
            return f"Grade de {PASSO_GRADE_MM:g} mm " + ("ligada." if self.grade else "desligada.")
        return None


# --- O que é desenhado por cima da cena ---------------------------------------------------------------
def marcador(ponto, camera, mm_por_px, tipo=None):
    """O marcador do snap, do mesmo tamanho na tela em qualquer aproximação; sem ``tipo``, um quadrado com um xis."""
    direita, cima, _ = camera.eixos()
    lado, ponto = MARCADOR_PX * mm_por_px, np.asarray(ponto, float)
    saida = []
    for linha in _MARCADORES.get(NOMES_SNAP.get(tipo), [_QUADRADO, *_XIS]):
        pontos = [ponto + (direita * x + cima * y) * lado for x, y in linha]
        saida += list(zip(pontos, pontos[1:]))
    return saida


def lugar_do_nome(cursor, tamanho, tela):
    """Canto (x, y) [px] do nome do snap: abaixo e à direita do cursor ou, sem espaço, do outro lado."""
    lugar = []
    for posicao, medida, limite in zip(cursor, tamanho, tela):
        canto = posicao + AFASTAMENTO_NOME_PX
        lugar.append(canto if canto + medida <= limite else posicao - AFASTAMENTO_NOME_PX - medida)
    return tuple(lugar)


def arestas(peca, passo, graus=0.0, em_volta_de=(0.0, 0.0)):
    """Os segmentos de uma peça da cena girada e deslocada; o sólido sem arestas vira a caixa em volta dele."""
    pontos, pares = np.asarray(peca["pontos"], float), peca["segmentos"]
    if not len(pares):
        extremos = (pontos.min(axis=0), pontos.max(axis=0))
        pontos = np.array([[extremos[i][0], extremos[j][1], extremos[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
        pares = np.array([(a, a | bit) for a in range(8) for bit in (1, 2, 4) if not a & bit])
    if graus:
        angulo, centro = math.radians(graus), np.array([*em_volta_de[:2], 0.0])
        giro = np.array([[math.cos(angulo), math.sin(angulo), 0.0], [-math.sin(angulo), math.cos(angulo), 0.0],
                         [0.0, 0.0, 1.0]])
        pontos = (pontos - centro) @ giro + centro
    return [(a, b) for a, b in (pontos + np.asarray(passo, float))[pares]]


def bloco(desenhos, centro):
    """Vetor ``LINHA`` dos desenhos [{"linhas": [(p0, p1)], "cor", "largura"}] em posições globais."""
    partes = []
    for desenho in desenhos:
        if not len(desenho["linhas"]):
            continue
        pontos = np.array(desenho["linhas"], float).reshape(-1, 2, 3) - np.asarray(centro, float)
        parte = np.zeros(len(pontos), cena_gpu.LINHA)
        parte["p0"], parte["p1"] = pontos[:, 0], pontos[:, 1]
        parte["cor"] = [round(255 * c) for c in tuple(desenho["cor"])[:3]] + [255]
        parte["largura"] = desenho["largura"]
        partes.append(parte)
    return np.concatenate(partes) if partes else np.zeros(0, cena_gpu.LINHA)

"""Vista GPU: a face, a aresta ou o vértice sob o cursor, com os nomes do FreeCAD (Face1, Edge1, Vertex1).

A placa diz qual é o objeto; aqui, nas malhas e linhas dele, sai o elemento. O vértice ganha da aresta e a aresta
ganha da face, como na vista normal, e o que está atrás de uma face do próprio objeto não conta.
"""
import numpy as np

from freecad.Circuits.core import cena_gpu, manipulacao_gpu

ALCANCE_VERTICE_PX = 6.0
ALCANCE_ARESTA_PX = 5.0
ALCANCE_FORA_PX = 8.0  # sem face sob o cursor: a placa já disse que o objeto está ali
LADO_VERTICE_PX = 9.0
LARGURA_ARESTA_PX = 4.0
COR_SELECAO = (0.11, 0.68, 0.11)
COR_REALCE = (0.88, 0.7, 0.1)


def tem_elementos(peca):
    return peca.get("arestas") is not None and peca.get("vertices") is not None


def _face_na_frente(tela, fundura, triangulos):
    """(triângulo, profundidade) da face mais perto de quem olha no ponto (0, 0) da tela, ou (None, infinito)."""
    if not len(triangulos):
        return None, np.inf
    a, b, c = (tela[triangulos[:, k]] for k in range(3))

    def area(p, q):
        return p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]

    partes = np.stack([area(b, c), area(c, a), area(a, b)], axis=1)
    total = partes.sum(axis=1)
    dentro = (np.abs(total) > 1e-9) & ((partes >= 0).all(axis=1) | (partes <= 0).all(axis=1))
    if not dentro.any():
        return None, np.inf
    quais = np.nonzero(dentro)[0]
    w = (partes[quais] / total[quais, None] * fundura[triangulos[quais]]).sum(axis=1)
    k = int(np.argmin(w))
    return int(quais[k]), float(w[k])


def _mais_perto(distancia, fundura, alcance, limite, px):
    """Índice do mais perto do cursor e, no mesmo pixel, do mais perto de quem olha; None se nenhum serve."""
    serve = np.nonzero((distancia <= alcance) & (fundura <= limite))[0]
    if not len(serve):
        return None
    return int(serve[np.lexsort((fundura[serve], np.round(distancia[serve] / px)))[0]])


def elemento(peca, camera, centro, x, y, proporcao, mm_por_px):
    """(nome, ponto global) do elemento da peça sob o cursor (x, y de -1 a 1), ou None.

    Args:
        peca: de ``services.cena_gpu.peca``: ``arestas`` é a aresta de cada segmento e ``vertices``, o índice do
            primeiro dos pontos que são vértices.
        centro: o da cena, que a câmera já desconta.
    """
    if not tem_elementos(peca):
        return None
    pontos = np.asarray(peca["pontos"], float)
    direita, cima, frente = camera.eixos()
    origem = manipulacao_gpu.raio(camera, x, y, proporcao) + np.asarray(centro, float)
    locais = pontos - origem
    tela, fundura = np.stack([locais @ direita, locais @ cima], axis=1), locais @ frente
    triangulo, perto = _face_na_frente(tela, fundura, peca["triangulos"])
    limite = perto + 3.0 * ALCANCE_VERTICE_PX * mm_por_px  # a aresta ao lado do cursor pode estar um pouco mais atrás

    inicio = peca["vertices"]
    k = _mais_perto(np.linalg.norm(tela[inicio:], axis=1), fundura[inicio:], ALCANCE_VERTICE_PX * mm_por_px, limite,
                    mm_por_px)
    if k is not None:
        return f"Vertex{k + 1}", pontos[inicio + k]

    if len(peca["segmentos"]):
        a, b = peca["segmentos"][:, 0], peca["segmentos"][:, 1]
        lado = tela[b] - tela[a]
        t = np.clip(-(tela[a] * lado).sum(axis=1) / np.maximum((lado ** 2).sum(axis=1), 1e-12), 0.0, 1.0)
        w = fundura[a] + t * (fundura[b] - fundura[a])
        k = _mais_perto(np.linalg.norm(tela[a] + lado * t[:, None], axis=1), w,
                        (ALCANCE_FORA_PX if triangulo is None else ALCANCE_ARESTA_PX) * mm_por_px, limite, mm_por_px)
        if k is not None:
            return f"Edge{int(peca['arestas'][k]) + 1}", pontos[a[k]] + t[k] * (pontos[b[k]] - pontos[a[k]])

    if triangulo is None:
        return None
    face = int(np.searchsorted(np.cumsum(peca["partes"]), triangulo, side="right"))
    return f"Face{face + 1}", origem + frente * perto


def desenho(peca, nome):
    """O que pintar para destacar o elemento.

    Returns:
        ([(p0, p1)], vetor ``cena_gpu.VERTICE`` com três por triângulo), em posições globais e sem cor. O vértice é
        uma linha sem comprimento, que a placa mostra como um quadrado; vazios se o elemento não existe.
    """
    vazio = np.zeros(0, cena_gpu.VERTICE)
    tipo, numero = nome.rstrip("0123456789"), nome[len(nome.rstrip("0123456789")):]
    n = int(numero or 0) - 1
    if n < 0 or not tem_elementos(peca):
        return [], vazio
    pontos = peca["pontos"]
    if tipo == "Vertex" and peca["vertices"] + n < len(pontos):
        return [(pontos[peca["vertices"] + n],) * 2], vazio
    if tipo == "Edge":
        return [(pontos[a], pontos[b]) for a, b in peca["segmentos"][np.asarray(peca["arestas"]) == n]], vazio
    if tipo == "Face" and n < len(peca["partes"]):
        fim = int(np.sum(peca["partes"][:n + 1]))
        cantos = peca["triangulos"][fim - int(peca["partes"][n]):fim].ravel()
        faces = np.zeros(len(cantos), cena_gpu.VERTICE)
        faces["pos"], faces["normal"] = pontos[cantos], peca["normais"][cantos]
        return [], faces
    return [], vazio


def destaque(itens, cor, centro):
    """Os blocos (linhas, faces) para a placa.

    Args:
        itens: [(peça, nome do elemento)].
    """
    desenhos, faces = [], []
    for peca, nome in itens:
        linhas, da_face = desenho(peca, nome)
        if linhas:
            desenhos.append({"linhas": linhas, "cor": cor,
                             "largura": LADO_VERTICE_PX if nome.startswith("Vertex") else LARGURA_ARESTA_PX})
        if len(da_face):
            faces.append(da_face)
    todas = np.concatenate(faces) if faces else np.zeros(0, cena_gpu.VERTICE)
    todas["pos"] -= np.asarray(centro, "f4")
    todas["cor"] = [round(255 * c) for c in cor] + [255]
    return manipulacao_gpu.bloco(desenhos, centro), todas


def clique(selecao, nome, elemento_, somar):
    """O que fazer com a seleção: ("so" | "soma" | "tira", elemento; "" é o objeto inteiro).

    Clicar de novo no mesmo elemento passa para o objeto inteiro, como na vista normal.

    Args:
        selecao: {objeto: [elementos selecionados]}; a lista vazia é o objeto inteiro.
    """
    atual = selecao.get(nome)
    if not somar:
        return "so", "" if atual and elemento_ in atual else elemento_
    if atual is None:
        return "soma", elemento_
    if not atual or not elemento_:
        return "tira", ""
    return ("tira" if elemento_ in atual else "soma"), elemento_

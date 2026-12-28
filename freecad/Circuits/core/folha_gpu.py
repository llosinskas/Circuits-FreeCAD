"""Folha GPU (protótipo): as folhas do TechDraw em poucos blocos para a placa de vídeo.

O TechDraw desenha cada vista com itens do Qt, um por um, no processador. Aqui o SVG de cada vista
(desenho, tabela, carimbo) vira triângulos, linhas e textos em mm na folha, com Y para cima, e a folha
inteira vai em três blocos iguais aos da Vista GPU (``core.cena_gpu``). A ordem do desenho vira a altura
de cada parte: o que vem depois fica por cima.

Matrizes 2D são as do SVG: (a, b, c, d, e, f), x' = a·x + c·y + e, y' = b·x + d·y + f.
"""
import base64
import math
import re
import xml.etree.ElementTree as ET

import numpy as np

from freecad.Circuits.core import cena_gpu

IDENTIDADE = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
PASSO_Z = 0.001  # mm de uma parte do desenho para a seguinte
DESVIO_CURVA = 0.005  # mm na folha entre a curva e os segmentos dela
LARGURA_PADRAO = 0.2  # mm, da linha com espessura zero
COR_PAPEL = (1.0, 1.0, 1.0, 1.0)
COR_BORDA = (0.55, 0.58, 0.62, 1.0)
COR_MOLDURA = (0.1, 0.45, 0.9, 1.0)
LARGURA_MOLDURA = 0.4
MM = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72, "px": 25.4 / 96, "": 1.0}
NOMES_DE_CORES = {"black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000", "blue": "#0000ff",
                  "yellow": "#ffff00", "gray": "#808080", "grey": "#808080", "orange": "#ffa500",
                  "currentcolor": "#000000"}
_NUMERO = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_NUMEROS = re.compile(_NUMERO)
_CAMINHO = re.compile(r"[MmLlHhVvAaCcSsQqTtZz]|" + _NUMERO)
_TRANSFORMA = re.compile(r"(\w+)\s*\(([^)]*)\)")
_HERDADOS = ("fill", "stroke", "stroke-width", "stroke-dasharray", "stroke-linecap", "fill-rule", "fill-opacity",
             "stroke-opacity", "font-size", "font-family", "font-weight", "text-anchor")
_PADRAO = {"fill": "#000000", "stroke": "none", "stroke-width": "1", "font-size": "12"}
_FORMAS = ("path", "rect", "circle", "ellipse", "line", "polyline", "polygon")


# --- Matrizes ---------------------------------------------------------------------------------
def compor(m, n):
    """Primeiro ``n``, depois ``m``."""
    a, b, c, d, e, f = m
    g, h, i, j, k, l_ = n
    return (a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * k + c * l_ + e, b * k + d * l_ + f)


def aplicar(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def _escala(m):
    return math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))


def _transformacao(texto):
    m = IDENTIDADE
    for nome, valores in _TRANSFORMA.findall(texto or ""):
        v = [float(n) for n in _NUMEROS.findall(valores)]
        if nome == "translate":
            n = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0.0)
        elif nome == "scale":
            n = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif nome == "rotate":
            cos, sen = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            n = (cos, sen, -sen, cos, 0, 0)
            if len(v) >= 3:
                n = compor(compor((1, 0, 0, 1, v[1], v[2]), n), (1, 0, 0, 1, -v[1], -v[2]))
        elif nome == "matrix" and len(v) == 6:
            n = tuple(v)
        else:
            continue
        m = compor(m, n)
    return m


def matriz_da_vista(caixa, fator, x, y, giro=0.0):
    """Do SVG da vista para a folha: o TechDraw põe o centro do desenho no X, Y da vista.

    Args:
        caixa: (x, y, largura, altura) do desenho, nas unidades do SVG.
        fator: mm na folha por unidade do SVG.
        giro: rotação da vista [graus], no sentido anti-horário.
    """
    cos, sen = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    centro = (1, 0, 0, 1, -(caixa[0] + caixa[2] / 2.0), -(caixa[1] + caixa[3] / 2.0))
    return compor((cos, sen, -sen, cos, x, y), compor((fator, 0, 0, -fator, 0, 0), centro))


# --- SVG ----------------------------------------------------------------------------------------
def _raiz(svg):
    try:
        return ET.fromstring(svg.encode("utf-8"))
    except (ET.ParseError, AttributeError):
        return None


def _nome(chave):
    return chave.rsplit("}", 1)[-1]


def _numero(texto, padrao=0.0):
    achado = _NUMEROS.search(texto or "")
    return float(achado.group()) if achado else padrao


def pagina(svg):
    """(largura, altura) [mm] do modelo da folha e a matriz das unidades dele para mm, com Y para cima."""
    raiz = _raiz(svg)
    if raiz is None:
        return 0.0, 0.0, IDENTIDADE
    medidas = []
    for chave in ("width", "height"):
        texto = raiz.get(chave, "")
        unidade = re.sub(r"[^a-z]", "", _NUMEROS.sub("", texto, count=1))
        medidas.append(_numero(texto) * MM.get(unidade, 1.0))
    caixa = [float(n) for n in _NUMEROS.findall(raiz.get("viewBox", ""))]
    if len(caixa) != 4 or not caixa[2] or not caixa[3]:
        caixa = [0.0, 0.0, *medidas]
    largura, altura = medidas[0] or caixa[2], medidas[1] or caixa[3]
    if not largura or not altura:
        return 0.0, 0.0, IDENTIDADE
    sx, sy = largura / caixa[2], altura / caixa[3]
    return largura, altura, (sx, 0.0, 0.0, -sy, -caixa[0] * sx, altura + caixa[1] * sy)


def cor(texto, opacidade="1"):
    """RGBA de 0 a 1 de uma cor do SVG, ou None se não pinta."""
    texto = (texto or "").strip().lower()
    texto = NOMES_DE_CORES.get(texto, texto)
    if texto.startswith("#"):
        valor = texto[1:]
        if len(valor) == 3:
            valor = "".join(2 * c for c in valor)
        try:
            rgb = [int(valor[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        except ValueError:
            return None
    elif texto.startswith("rgb"):
        rgb = [float(n) / (100.0 if "%" in texto else 255.0) for n in _NUMEROS.findall(texto)[:3]]
    else:
        return None
    return (*rgb, min(max(_numero(opacidade, 1.0), 0.0), 1.0))


def _estilo(elemento, herdado):
    estilo = dict(herdado)
    for chave in _HERDADOS:
        valor = elemento.get(chave)
        if valor is not None:
            estilo[chave] = valor
    for parte in elemento.get("style", "").split(";"):
        chave, _, valor = parte.partition(":")
        if valor and chave.strip() in _HERDADOS:
            estilo[chave.strip()] = valor.strip()
    return estilo


def _passos(raio, angulo):
    """Segmentos para um arco de ``raio`` [mm na folha] não se afastar da curva mais que ``DESVIO_CURVA``."""
    passo = 2.0 * math.acos(max(1.0 - DESVIO_CURVA / max(raio, 2 * DESVIO_CURVA), 0.0))
    return min(max(int(math.ceil(abs(angulo) / passo)), 2), 256)


def _elipse(cx, cy, rx, ry, escala):
    n = max(_passos(max(rx, ry) * escala, 2 * math.pi), 12)
    pontos = [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]
    return pontos + pontos[:1]


def _arco(p0, rx, ry, giro, grande, sentido, p1, escala):
    """Pontos do arco do comando ``A``, sem o primeiro (conversão para o centro da norma do SVG)."""
    rx, ry = abs(rx), abs(ry)
    if not rx or not ry or p0 == p1:
        return [p1]
    cos, sen = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    dx, dy = (p0[0] - p1[0]) / 2.0, (p0[1] - p1[1]) / 2.0
    x, y = cos * dx + sen * dy, -sen * dx + cos * dy
    sobra = (x / rx) ** 2 + (y / ry) ** 2
    if sobra > 1.0:
        rx, ry = rx * math.sqrt(sobra), ry * math.sqrt(sobra)
    baixo = (rx * y) ** 2 + (ry * x) ** 2
    k = math.sqrt(max(((rx * ry) ** 2 - baixo) / baixo, 0.0)) * (-1.0 if bool(grande) == bool(sentido) else 1.0)
    cx, cy = k * rx * y / ry, -k * ry * x / rx
    inicio = math.atan2((y - cy) / ry, (x - cx) / rx)
    angulo = math.atan2((-y - cy) / ry, (-x - cx) / rx) - inicio
    if sentido and angulo < 0:
        angulo += 2 * math.pi
    elif not sentido and angulo > 0:
        angulo -= 2 * math.pi
    mx = cos * cx - sen * cy + (p0[0] + p1[0]) / 2.0
    my = sen * cx + cos * cy + (p0[1] + p1[1]) / 2.0
    n, pontos = _passos(max(rx, ry) * escala, angulo), []
    for i in range(1, n):
        a = inicio + angulo * i / n
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        pontos.append((mx + cos * ex - sen * ey, my + sen * ex + cos * ey))
    return pontos + [p1]


def _bezier(pontos, escala):
    """Pontos da curva de Bézier (três ou quatro pontos de controle), sem o primeiro."""
    comprimento = sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:]))
    n = min(max(int(math.sqrt(comprimento * escala / DESVIO_CURVA) / 2.0), 4), 128)
    saida = []
    for i in range(1, n + 1):
        t, nivel = i / n, pontos
        while len(nivel) > 1:
            nivel = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(nivel, nivel[1:])]
        saida.append(nivel[0])
    return saida


_QUANTOS = {"M": 2, "L": 2, "T": 2, "H": 1, "V": 1, "A": 7, "C": 6, "S": 4, "Q": 4}


def _contornos(d, escala):
    """[(pontos, fechado)] de um atributo ``d``; o contorno fechado repete o primeiro ponto no fim."""
    saida, atual, comando, controle = [], [], None, None
    x = y = 0.0
    inicio = (0.0, 0.0)
    tokens, i = _CAMINHO.findall(d), 0

    def guardar(fechado):
        if len(atual) > 1:
            saida.append((atual, fechado))

    while i < len(tokens):
        if tokens[i].isalpha():
            comando, i = tokens[i], i + 1
            if comando in "Zz":
                if atual:
                    if atual[-1] != atual[0]:
                        atual.append(atual[0])
                    guardar(True)
                x, y = inicio
                atual, comando, controle = [], None, None
            continue
        if comando is None:
            i += 1
            continue
        letra = comando.upper()
        v = [float(n) for n in tokens[i:i + _QUANTOS[letra]]]
        if len(v) < _QUANTOS[letra]:
            break
        i += len(v)
        dx, dy = (x, y) if comando.islower() else (0.0, 0.0)
        if letra == "M":
            guardar(False)
            x, y = v[0] + dx, v[1] + dy
            atual, inicio, controle = [(x, y)], (x, y), None
            comando = "l" if comando == "m" else "L"
            continue
        if not atual:
            atual = [(x, y)]
        antes = (x, y)
        if letra == "H":
            x = v[0] + dx
        elif letra == "V":
            y = v[0] + dy
        else:
            x, y = v[-2] + dx, v[-1] + dy
        if letra == "A":
            atual += _arco(antes, v[0], v[1], v[2], v[3], v[4], (x, y), escala)
        elif letra in "CSQT":
            pares = [(px + dx, py + dy) for px, py in zip(v[0::2], v[1::2])]
            if letra in "ST":  # o controle é o reflexo do anterior
                cx, cy = controle or antes
                pares.insert(0, (2 * antes[0] - cx, 2 * antes[1] - cy))
            controle = pares[-2]
            atual += _bezier([antes, *pares], escala)
            continue
        else:
            atual.append((x, y))
        controle = None
    guardar(False)
    return saida


def _contornos_da_forma(nome, elemento, escala):
    def n(chave):
        return _numero(elemento.get(chave))

    if nome == "path":
        return _contornos(elemento.get("d", ""), escala)
    if nome == "rect":
        x, y, w, h = n("x"), n("y"), n("width"), n("height")
        return [([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)], True)] if w and h else []
    if nome in ("circle", "ellipse"):
        rx, ry = (n("r"), n("r")) if nome == "circle" else (n("rx"), n("ry"))
        return [(_elipse(n("cx"), n("cy"), rx, ry, escala), True)] if rx and ry else []
    if nome == "line":
        return [([(n("x1"), n("y1")), (n("x2"), n("y2"))], False)]
    valores = [float(v) for v in _NUMEROS.findall(elemento.get("points", ""))]
    pontos = list(zip(valores[0::2], valores[1::2]))
    if len(pontos) < 2:
        return []
    return [(pontos + pontos[:1], True)] if nome == "polygon" else [(pontos, False)]


def _forma(nome, elemento, estilo, m, saida):
    escala = _escala(m)
    fundo = cor(estilo["fill"], estilo.get("fill-opacity", "1")) if nome != "line" else None
    traco = cor(estilo["stroke"], estilo.get("stroke-opacity", "1"))
    if fundo is None and traco is None:
        return
    a, b, c, d, e, f = m
    contornos = [([(a * x + c * y + e, b * x + d * y + f) for x, y in pontos], fechado)
                 for pontos, fechado in _contornos_da_forma(nome, elemento, escala)]
    if not contornos:
        return
    if fundo is not None and fundo[3] > 0:
        saida.append({"tipo": "area", "contornos": [pontos for pontos, _ in contornos], "cor": fundo,
                      "regra": estilo.get("fill-rule", "nonzero").strip()})
    if traco is not None and traco[3] > 0:
        tracejado = estilo.get("stroke-dasharray", "none")
        saida.append({"tipo": "linha", "linhas": contornos, "cor": traco,
                      "largura": _numero(estilo["stroke-width"], 1.0) * escala or LARGURA_PADRAO,
                      "traco": tuple(float(n) * escala for n in _NUMEROS.findall(tracejado)),
                      "ponta": estilo.get("stroke-linecap", "butt").strip()})


def _texto(elemento, estilo, m, valores, saida):
    tinta = cor(estilo["fill"], estilo.get("fill-opacity", "1"))
    editavel = next((v for chave, v in elemento.attrib.items() if _nome(chave) == "editable"), None)
    x, y = _numero(elemento.get("x")), _numero(elemento.get("y"))
    partes = [(elemento.text, estilo, x, y)]
    for filho in elemento:
        if _nome(filho.tag) == "tspan":
            x = _numero(filho.get("x"), x)
            y = _numero(filho.get("y"), y) + _numero(filho.get("dy"))
            partes.append(("".join(filho.itertext()), _estilo(filho, estilo), x, y))
        partes.append((filho.tail, estilo, x, y))
    if editavel is not None and editavel in valores:
        com_texto = next((p for p in partes[1:] if p[0]), partes[0])
        partes = [(valores[editavel], *com_texto[1:])]
    for texto, proprio, tx, ty in partes:
        texto = " ".join((texto or "").split())
        if texto and tinta is not None:
            saida.append({"tipo": "texto", "texto": texto, "matriz": compor(m, (1, 0, 0, 1, tx, ty)),
                          "altura": _numero(proprio["font-size"], 12.0),
                          "ancora": proprio.get("text-anchor", "start").strip(),
                          "fonte": fonte(proprio.get("font-family", ""), proprio.get("font-weight", "")),
                          "cor": cor(proprio["fill"], proprio.get("fill-opacity", "1")) or tinta})


def fonte(familia, peso=""):
    """Nome da fonte no atlas; a negrita leva ``|negrito`` no fim."""
    familia, peso = familia.strip().strip("'\""), str(peso).strip()
    return familia + ("|negrito" if peso in ("bold", "bolder") or (peso.isdigit() and int(peso) >= 600) else "")


def _imagem(elemento, m, saida):
    endereco = next((v for chave, v in elemento.attrib.items() if _nome(chave) == "href"), "")
    cabecalho, _, dados = endereco.partition(",")
    if not cabecalho.startswith("data:") or "base64" not in cabecalho:
        return
    try:
        conteudo = base64.b64decode(dados)
    except ValueError:
        return
    lugar = (_numero(elemento.get("width")), 0, 0, _numero(elemento.get("height")),
             _numero(elemento.get("x")), _numero(elemento.get("y")))
    saida.append({"tipo": "imagem", "dados": conteudo, "matriz": compor(m, lugar)})


def ler_svg(svg, matriz, valores=None):
    """Partes do desenho, na ordem em que são pintadas, já em mm na folha.

    Args:
        matriz: das unidades do SVG para a folha (``pagina`` ou ``matriz_da_vista``).
        valores: {nome do campo editável: texto} do carimbo.

    Returns:
        [{"tipo": "area", "contornos", "cor", "regra"} |
         {"tipo": "linha", "linhas": [(pontos, fechada)], "cor", "largura" [mm], "traco" [mm], "ponta"} |
         {"tipo": "texto", "texto", "matriz", "altura", "ancora", "fonte", "cor"} |
         {"tipo": "imagem", "dados", "matriz" (do quadrado de lado 1)}]
    """
    raiz, saida, valores = _raiz(svg), [], valores or {}
    if raiz is None:
        return saida

    def descer(elemento, estilo, m):
        for filho in elemento:
            nome = _nome(filho.tag) if isinstance(filho.tag, str) else ""
            if nome not in ("g", "svg", "a", "text", "image", *_FORMAS) or filho.get("display") == "none":
                continue
            proprio = _estilo(filho, estilo)
            transforma = filho.get("transform")
            local = compor(m, _transformacao(transforma)) if transforma else m
            if nome in ("g", "svg", "a"):
                descer(filho, proprio, local)
            elif nome == "text":
                _texto(filho, proprio, local, valores, saida)
            elif nome == "image":
                _imagem(filho, local, saida)
            else:
                _forma(nome, filho, proprio, local, saida)

    descer(raiz, _estilo(raiz, _PADRAO), matriz)
    return saida


# --- Geometria ------------------------------------------------------------------------------------
def limites(formas):
    """(xmin, ymin, xmax, ymax) das áreas e linhas, ou None."""
    pontos = [p for forma in formas for contorno in
              (forma.get("contornos") or [pontos for pontos, _ in forma.get("linhas", ())]) for p in contorno]
    if not pontos:
        return None
    xs, ys = zip(*pontos)
    return min(xs), min(ys), max(xs), max(ys)


def _limpar(contorno):
    pontos = [p for p, q in zip(contorno, contorno[1:] + contorno[:1]) if abs(p[0] - q[0]) + abs(p[1] - q[1]) > 1e-9]
    return pontos if len(pontos) > 2 else []


def _convexo(pontos):
    sinal, voltas = 0, 0.0
    n = len(pontos)
    for i in range(n):
        (x0, y0), (x1, y1), (x2, y2) = pontos[i - 2], pontos[i - 1], pontos[i]
        ux, uy, vx, vy = x1 - x0, y1 - y0, x2 - x1, y2 - y1
        produto = ux * vy - uy * vx
        voltas += math.atan2(produto, ux * vx + uy * vy)
        if abs(produto) > 1e-9:
            if sinal and (produto > 0) != (sinal > 0):
                return False
            sinal = 1 if produto > 0 else -1
    return abs(voltas) < 2 * math.pi + 0.1


def triangular(contornos, regra="nonzero"):
    """Triângulos [(p, q, r)] da área dos contornos, com os furos dados pela regra de preenchimento do SVG.

    O contorno convexo sozinho vira um leque; os outros são cortados em faixas horizontais nas alturas dos
    vértices, e cada faixa em trapézios.
    """
    limpos = [c for c in (_limpar(list(contorno)) for contorno in contornos) if c]
    if not limpos:
        return []
    if len(limpos) == 1 and _convexo(limpos[0]):
        p = limpos[0]
        area = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(p, p[1:] + p[:1]))
        return [(p[0], p[i], p[i + 1]) for i in range(1, len(p) - 1)] if abs(area) > 1e-9 else []
    lados = []
    for contorno in limpos:
        for (x0, y0), (x1, y1) in zip(contorno, contorno[1:] + contorno[:1]):
            y0, y1 = round(y0, 7), round(y1, 7)
            if y0 != y1:
                lados.append((x0, y0, x1, y1, 1) if y0 < y1 else (x1, y1, x0, y0, -1))
    if not lados:
        return []
    lados = np.array(lados, float)
    alturas, triangulos = np.unique(lados[:, [1, 3]]), []
    inclinacao = (lados[:, 2] - lados[:, 0]) / (lados[:, 3] - lados[:, 1])
    for baixo, cima in zip(alturas[:-1], alturas[1:]):
        dentro = np.nonzero((lados[:, 1] <= baixo) & (lados[:, 3] >= cima))[0]
        xb = lados[dentro, 0] + (baixo - lados[dentro, 1]) * inclinacao[dentro]
        xc = lados[dentro, 0] + (cima - lados[dentro, 1]) * inclinacao[dentro]
        voltas, aberto = 0, None
        for k in np.argsort(xb + xc, kind="stable"):
            antes = voltas % 2 if regra == "evenodd" else voltas
            voltas += int(lados[dentro[k], 4]) if regra != "evenodd" else 1
            depois = voltas % 2 if regra == "evenodd" else voltas
            if not antes and depois:
                aberto = k
            elif antes and not depois and aberto is not None:
                p, q = (float(xb[aberto]), float(baixo)), (float(xb[k]), float(baixo))
                r, s = (float(xc[k]), float(cima)), (float(xc[aberto]), float(cima))
                if q[0] - p[0] > 1e-9:
                    triangulos.append((p, q, r))
                if r[0] - s[0] > 1e-9:
                    triangulos.append((p, r, s))
                aberto = None
    return triangulos


def tracejar(pontos, traco):
    """Divide a linha em traços; ``traco`` são os comprimentos, traço e intervalo alternados."""
    if len(traco) % 2:
        traco = traco * 2
    if not traco or sum(traco) <= 1e-6:
        return [pontos]
    partes, k, resto, atual = [], 0, traco[0], [pontos[0]]
    for (x0, y0), (x1, y1) in zip(pontos, pontos[1:]):
        comprimento, andado = math.hypot(x1 - x0, y1 - y0), 0.0
        while comprimento - andado > resto + 1e-9:
            andado += resto
            p = (x0 + (x1 - x0) * andado / comprimento, y0 + (y1 - y0) * andado / comprimento)
            if k % 2 == 0:
                partes.append(atual + [p])
            k = (k + 1) % len(traco)
            atual, resto = [p], traco[k]
        resto -= comprimento - andado
        if k % 2 == 0 and comprimento > 0:
            atual.append((x1, y1))
        if resto <= 1e-9:  # o traço acaba no canto
            if k % 2 == 0:
                partes.append(atual)
            k = (k + 1) % len(traco)
            atual, resto = [(x1, y1)], traco[k]
    if k % 2 == 0 and len(atual) > 1:
        partes.append(atual)
    return partes


def _segmento_na_caixa(p, q, caixa):
    """Parte do segmento dentro da caixa (Liang-Barsky), ou None."""
    t0, t1 = 0.0, 1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    for d, falta in ((-dx, p[0] - caixa[0]), (dx, caixa[2] - p[0]), (-dy, p[1] - caixa[1]), (dy, caixa[3] - p[1])):
        if d == 0:
            if falta < 0:
                return None
        elif d < 0:
            t0 = max(t0, falta / d)
        else:
            t1 = min(t1, falta / d)
    if t0 >= t1:
        return None
    return ((p[0] + t0 * dx, p[1] + t0 * dy) if t0 > 0 else p, (p[0] + t1 * dx, p[1] + t1 * dy) if t1 < 1 else q)


def _linha_na_caixa(pontos, caixa):
    partes = []
    for p, q in zip(pontos, pontos[1:]):
        corte = _segmento_na_caixa(p, q, caixa)
        if corte is None:
            continue
        if partes and partes[-1][-1] == corte[0]:
            partes[-1].append(corte[1])
        else:
            partes.append(list(corte))
    return partes


def _contorno_na_caixa(pontos, caixa):
    """Sutherland-Hodgman."""
    for eixo, limite, sinal in ((0, caixa[0], 1), (0, caixa[2], -1), (1, caixa[1], 1), (1, caixa[3], -1)):
        saida = []
        for p, q in zip(pontos, pontos[1:] + pontos[:1]):
            dp, dq = sinal * (p[eixo] - limite), sinal * (q[eixo] - limite)
            if dp >= 0:
                saida.append(p)
            if (dp > 0 > dq) or (dp < 0 < dq):
                t = dp / (dp - dq)
                saida.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        pontos = saida
        if not pontos:
            break
    return pontos


def recortar(formas, caixa):
    """Só o que está dentro da caixa (o recorte do detalhe). Os textos e imagens são cortados em ``montar``."""
    saida = []
    for forma in formas:
        if forma["tipo"] == "area":
            contornos = [c for c in (_contorno_na_caixa(_limpar(list(c)), caixa) for c in forma["contornos"]) if len(c) > 2]
            if contornos:
                saida.append(dict(forma, contornos=contornos))
        elif forma["tipo"] == "linha":
            linhas = []
            for pontos, fechada in forma["linhas"]:
                if all(caixa[0] <= x <= caixa[2] and caixa[1] <= y <= caixa[3] for x, y in pontos):
                    linhas.append((pontos, fechada))
                else:
                    linhas += [(parte, False) for parte in _linha_na_caixa(pontos, caixa)]
            if linhas:
                saida.append(dict(forma, linhas=linhas))
        else:
            saida.append(dict(forma, recorte=caixa))
    return saida


def _dentro(contornos, x, y):
    """Regra par-ímpar: o furo é um contorno dentro do outro."""
    cruzamentos = 0
    for contorno in contornos:
        for (x0, y0), (x1, y1) in zip(contorno, contorno[1:] + contorno[:1]):
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                cruzamentos += 1
    return cruzamentos % 2 == 1


def recortar_na_face(formas, contornos):
    """Só o que está dentro da face da peça, com os furos dela: os ladrilhos da hachura do TechDraw passam da borda.

    As linhas são cortadas; a área e o texto ficam ou saem inteiros, pelo centro. A imagem fica como está.
    """
    contornos = [list(c) for c in contornos if len(c) > 2]
    lados = np.array([(*p, *q) for c in contornos for p, q in zip(c, c[1:] + c[:1])], float).reshape(-1, 4)
    base, vetor = lados[:, :2], lados[:, 2:] - lados[:, :2]
    saida = []
    for forma in formas:
        if forma["tipo"] == "area":
            xs, ys = zip(*(p for c in forma["contornos"] for p in c))
            if _dentro(contornos, (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0):
                saida.append(forma)
        elif forma["tipo"] == "texto":
            if _dentro(contornos, *forma["matriz"][4:6]):
                saida.append(forma)
        elif forma["tipo"] == "linha":
            linhas = [(parte, False) for pontos, _ in forma["linhas"]
                      for parte in _linha_na_face(pontos, contornos, base, vetor)]
            if linhas:
                saida.append(dict(forma, linhas=linhas))
        else:
            saida.append(forma)
    return saida


def _linha_na_face(pontos, contornos, base, vetor):
    partes = []
    for p, q in zip(pontos, pontos[1:]):
        dx, dy = q[0] - p[0], q[1] - p[1]
        det = dx * vetor[:, 1] - dy * vetor[:, 0]
        bx, by = base[:, 0] - p[0], base[:, 1] - p[1]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (bx * vetor[:, 1] - by * vetor[:, 0]) / det
            u = (bx * dy - by * dx) / det
        cortes = [0.0, *sorted(t[(t > 1e-9) & (t < 1 - 1e-9) & (u >= -1e-9) & (u <= 1 + 1e-9)].tolist()), 1.0]
        for a, b in zip(cortes, cortes[1:]):
            meio = (a + b) / 2.0
            if b - a < 1e-9 or not _dentro(contornos, p[0] + dx * meio, p[1] + dy * meio):
                continue
            de = p if a == 0.0 else (p[0] + dx * a, p[1] + dy * a)
            ate = q if b == 1.0 else (p[0] + dx * b, p[1] + dy * b)
            if partes and partes[-1][-1] == de:
                partes[-1].append(ate)
            else:
                partes.append([de, ate])
    return partes


def _recortar_textos(textos, caixa):
    """Corta os retângulos dos textos (e o pedaço do atlas) pela caixa; o inclinado sai inteiro ou não sai."""
    saida = []
    for t in textos:
        lado, alto, pos = t["lado"][:2].astype(float), t["alto"][:2].astype(float), t["pos"][:2].astype(float)
        faixas = []
        for vetor, outro in ((lado, alto), (alto, lado)):
            eixo = int(abs(vetor[1]) > abs(vetor[0]))
            if abs(vetor[1 - eixo]) > 1e-4 * abs(vetor[eixo]) or not vetor[eixo]:
                faixas = None
                break
            a, b = sorted(((caixa[eixo] - pos[eixo]) / vetor[eixo], (caixa[eixo + 2] - pos[eixo]) / vetor[eixo]))
            faixas.append((max(a, 0.0), min(b, 1.0)))
        if faixas is None:
            meio = pos + (lado + alto) / 2.0
            if caixa[0] <= meio[0] <= caixa[2] and caixa[1] <= meio[1] <= caixa[3]:
                saida.append(t.copy())
            continue
        (s0, s1), (t0, t1) = faixas
        if s0 >= s1 or t0 >= t1:
            continue
        novo = t.copy()
        u0, v0, u1, v1 = (float(v) for v in t["uv"])
        novo["pos"][:2] = pos + lado * s0 + alto * t0
        novo["lado"] = t["lado"] * (s1 - s0)
        novo["alto"] = t["alto"] * (t1 - t0)
        novo["uv"] = (u0 + (u1 - u0) * s0, v1 - (v1 - v0) * t1, u0 + (u1 - u0) * s1, v1 - (v1 - v0) * t0)
        saida.append(novo)
    return np.array(saida, cena_gpu.TEXTO) if saida else np.zeros(0, cena_gpu.TEXTO)


def _faixas_da_imagem(pixels):
    """Retângulos (coluna, coluna final, linha, cor) dos pixels vizinhos de mesma cor, linha por linha."""
    faixas = []
    for n, linha in enumerate(pixels):
        mudancas = np.nonzero((linha[1:] != linha[:-1]).any(axis=1))[0] + 1
        cortes = [0, *mudancas.tolist(), len(linha)]
        for a, b in zip(cortes, cortes[1:]):
            if linha[a][3]:
                faixas.append((a, b, n, linha[a]))
    return faixas


# --- Montagem ---------------------------------------------------------------------------------------
def montar(itens, tamanho, medidas, pixels, molduras=()):
    """Blocos da folha para ``services.render_gpu.Desenhista``.

    Args:
        itens: [(número da vista, formas)] na ordem de pintura; 0 é o que não se seleciona (carimbo).
        tamanho: (largura, altura) da folha [mm].
        medidas, pixels: do atlas dos textos (``cena_gpu.retangulos_dos_textos``).
        molduras: [(número, caixa)] o retângulo em volta de cada vista, para mostrar a selecionada.
    """
    largura, altura = tamanho
    pontos, cores, idents = [], [], []  # dos triângulos opacos
    vidro = ([], [], [])
    linhas, textos = [], []
    borda = [(0.0, 0.0), (largura, 0.0), (largura, altura), (0.0, altura), (0.0, 0.0)]
    folha = [{"tipo": "area", "contornos": [borda], "cor": COR_PAPEL, "regra": "nonzero"},
             {"tipo": "linha", "linhas": [(borda, True)], "cor": COR_BORDA, "largura": 0.1, "traco": (), "ponta": "square"}]
    ordem = 0

    def somar_area(triangulos, tinta, ident, z):
        destino = vidro if tinta[3] < 1.0 else (pontos, cores, idents)
        destino[0].extend((x, y, z) for triangulo in triangulos for x, y in triangulo)
        destino[1].extend([[round(v * 255) for v in tinta]] * (3 * len(triangulos)))
        destino[2].extend([ident] * (3 * len(triangulos)))

    for ident, formas in [(0, folha), *itens, *((n, [_moldura(caixa)]) for n, caixa in molduras)]:
        for forma in formas:
            ordem += 1
            z, tipo = ordem * PASSO_Z, forma["tipo"]
            if tipo == "area":
                somar_area(triangular(forma["contornos"], forma["regra"]), forma["cor"], ident, z)
            elif tipo == "linha":
                _somar_linhas(linhas, forma, ident, z)
            elif tipo == "texto":
                quadros = cena_gpu.retangulos_dos_textos([_texto_do_atlas(forma, ident, z)], medidas, pixels)
                textos.append(_recortar_textos(quadros, forma["recorte"]) if "recorte" in forma else quadros)
            elif forma.get("pixels") is not None:
                _somar_imagem(forma, pontos, cores, idents, ident, z)

    opacos = len(pontos)
    todos = [a + b for a, b in zip((pontos, cores, idents), vidro)]
    vertices = np.zeros(len(todos[0]), cena_gpu.VERTICE)
    vertices["pos"], vertices["cor"], vertices["ident"] = todos
    bloco = np.array(linhas, cena_gpu.LINHA) if linhas else np.zeros(0, cena_gpu.LINHA)
    textos = np.concatenate(textos) if textos else np.zeros(0, cena_gpu.TEXTO)
    fim = (ordem + 1) * PASSO_Z
    centro = (largura / 2.0, altura / 2.0, fim / 2.0)
    for vetor in (vertices["pos"], bloco["p0"], bloco["p1"], textos["pos"]):
        vetor -= np.array(centro, "f4")
    return {"vertices": vertices, "indices": np.arange(len(vertices), dtype="u4"), "opacos": opacos, "linhas": bloco,
            "textos": textos, "centro": centro, "limites": ((0.0, 0.0, 0.0), (largura, altura, fim))}


def _moldura(caixa):
    x0, y0, x1, y1 = caixa
    return {"tipo": "linha", "linhas": [([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], True)],
            "cor": COR_MOLDURA, "largura": LARGURA_MOLDURA, "traco": (), "ponta": "square"}


def _somar_linhas(linhas, forma, ident, z):
    """A placa estica cada segmento meia espessura para cada lado, o que fecha os cantos; a ponta reta
    (``butt``) começa meia espessura antes, para terminar no lugar certo."""
    tinta = tuple(round(v * 255) for v in forma["cor"])
    meia, reta = forma["largura"] / 2.0, forma["ponta"] == "butt"
    for pontos, fechada in forma["linhas"]:
        for parte in tracejar(pontos, forma["traco"]):
            solta = reta and not (fechada and parte is pontos)
            ultimo = len(parte) - 2
            for i, ((x0, y0), (x1, y1)) in enumerate(zip(parte, parte[1:])):
                if solta and i in (0, ultimo):
                    comprimento = math.hypot(x1 - x0, y1 - y0)
                    if comprimento > 2 * meia:
                        dx, dy = (x1 - x0) * meia / comprimento, (y1 - y0) * meia / comprimento
                        if i == 0:
                            x0, y0 = x0 + dx, y0 + dy
                        if i == ultimo:
                            x1, y1 = x1 - dx, y1 - dy
                linhas.append(((x0, y0, z), (x1, y1, z), tinta, ident, forma["largura"], 0))


def _texto_do_atlas(forma, ident, z):
    a, b, c, d, e, f = forma["matriz"]
    matriz = np.array([[a, -c, 0, e], [b, -d, 0, f], [0, 0, 1, z], [0, 0, 0, 1]], float)
    return {"ident": ident, "matriz": matriz, "altura": forma["altura"], "passo": 0.0, "linhas": [forma["texto"]],
            "fonte": forma["fonte"], "cor": forma["cor"],
            "alinhamento": {"middle": "Center", "end": "Right"}.get(forma["ancora"], "Left")}


def _somar_imagem(forma, pontos, cores, idents, ident, z):
    altura, largura = forma["pixels"].shape[:2]
    m, caixa = forma["matriz"], forma.get("recorte")
    for a, b, n, tinta in _faixas_da_imagem(forma["pixels"]):
        cantos = [aplicar(m, x / largura, y / altura) for x, y in ((a, n), (b, n), (b, n + 1), (a, n + 1))]
        if caixa:
            cantos = _contorno_na_caixa(cantos, caixa)
        for p, q in zip(cantos[1:], cantos[2:]):
            pontos.extend((x, y, z) for x, y in (cantos[0], p, q))
            cores.extend([(*tinta[:3], 255)] * 3)
            idents.extend([ident] * 3)


def vista_no_ponto(caixas, x, y):
    """Número da menor vista que contém o ponto da folha [mm], ou 0."""
    dentro = [((c[2] - c[0]) * (c[3] - c[1]), n) for n, c in caixas.items() if c[0] <= x <= c[2] and c[1] <= y <= c[3]]
    return min(dentro)[1] if dentro else 0

"""Simbologia da fiação nos eletrodutos (estilo NBR 5444), sem FreeCAD.

Em cada trecho de eletroduto, um grupo de marcas por circuito cruza a linha (fase, neutro, retorno
e terra, as mesmas marcas da fiação dos pontos, ``core.simbologia.fiacao``), com o número do circuito
(sem o quadro) e a seção dos cabos embaixo do grupo dele, e a letra do comando embaixo de cada retorno.
Onde os grupos não cabem na linha, eles vão para uma linha de chamada que sai do meio do trecho.
O lugar que o usuário escolheu (``ajustes``) vale mais que o automático.
"""
import math
import re

from freecad.Circuits.core.ocupacao import condutores_do_circuito, numero_do_circuito
from freecad.Circuits.core.simbologia import fiacao, lista_de_condutores
from freecad.Circuits.core.simbolos import texto_em_tracos

# Medidas em alturas de texto
ALTURA_TRACO = 1.2  # comprimento do traço de cada condutor
LARGURA_LETRA = 0.62  # largura média de uma letra
ALTURA_DO_TRACADO = 0.75  # das letras em traços: a das maiúsculas num texto desta altura
ENTRELINHA = 1.1  # de uma linha do texto à seguinte
AFASTAMENTO_TEXTO = 0.2  # do pé dos traços ao topo do texto
ESPACO_ENTRE_LETRAS = 0.3  # entre as letras de comando de dois retornos vizinhos
ESPACO_ENTRE_CIRCUITOS = 1.2
SOBRA_DA_CHAMADA = 0.6  # da linha de chamada antes do primeiro e depois do último grupo

MARGEM_DA_PONTA_MM = 200.0  # em cada ponta do trecho, livre para o símbolo da caixa
MARGEM_DA_CHAMADA_MM = 400.0  # a chamada até o lugar escolhido não encosta na luminária
POSICOES_NA_LINHA = (0.5, 0.35, 0.65, 0.2, 0.8, 0.0, 1.0)  # na parte livre do trecho, a partir do meio
ALCANCES_DA_CHAMADA = (4.0, 6.0, 9.0, 13.0)  # altura da chamada até o eletroduto, em alturas de texto
INCLINACAO_DA_CHAMADA = 0.6  # avanço / altura da linha inclinada
ENCOSTO = 1.0  # em alturas de texto: solta a esta distância do eletroduto, a fiação volta para cima dele
MESMO_LUGAR_MM = 100.0  # entre os meios de um trecho e do refeito no lugar dele, com outro nome
CUSTO_CRUZAMENTO, CUSTO_CHAMADA, CUSTO_LINHA_CRUZADA = 10.0, 3.0, 2.0


# --- geometria ------------------------------------------------------------------------------------

def retangulo(x0, y0, x1, y1):
    """Cantos do retângulo reto, para os obstáculos."""
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _limites(pontos):
    xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
    return min(xs), min(ys), max(xs), max(ys)


def cruzam(a, b):
    """Dois polígonos convexos (ou segmentos, com dois pontos) se tocam: eixos separadores."""
    ax0, ay0, ax1, ay1 = _limites(a)
    bx0, by0, bx1, by1 = _limites(b)
    if ax1 < bx0 or bx1 < ax0 or ay1 < by0 or by1 < ay0:
        return False
    for poligono in (a, b):
        for (x1, y1), (x2, y2) in zip(poligono, poligono[1:] + poligono[:1]):
            nx, ny = y1 - y2, x2 - x1
            pa, pb = [x * nx + y * ny for x, y in a], [x * nx + y * ny for x, y in b]
            if max(pa) < min(pb) or max(pb) < min(pa):
                return False
    return True


def _com_limites(poligonos):
    return [(_limites(p), p) for p in poligonos]


def _na_regiao(limites, com_limites):
    """Os polígonos que tocam o retângulo reto ``limites``. Os limites vêm prontos: num projeto grande são
    centenas de milhares de comparações."""
    x0, y0, x1, y1 = limites
    regiao = retangulo(x0, y0, x1, y1)
    return [p for (px0, py0, px1, py1), p in com_limites
            if px1 >= x0 and px0 <= x1 and py1 >= y0 and py0 <= y1 and cruzam(regiao, p)]


class _Eixo:
    """Sistema da linha onde as marcas são desenhadas: s ao longo dela, t para o lado esquerdo."""

    def __init__(self, x, y, ux, uy):
        self.x, self.y, self.ux, self.uy = x, y, ux, uy

    def ponto(self, s, t):
        return round(self.x + self.ux * s - self.uy * t, 6), round(self.y + self.uy * s + self.ux * t, 6)

    @property
    def angulo(self):
        return round(math.degrees(math.atan2(self.uy, self.ux)), 6)


def caixa_do_texto(x, y, angulo, linhas, altura, centrado=False):
    """Cantos aproximados de um texto do Draft: (x, y) na base da primeira linha, as outras embaixo."""
    largura = max((len(str(linha)) for linha in linhas), default=0) * LARGURA_LETRA * altura
    eixo = _Eixo(x, y, math.cos(math.radians(angulo)), math.sin(math.radians(angulo)))
    s0 = -largura / 2.0 if centrado else 0.0
    baixo = -(max(len(linhas), 1) - 1) * ENTRELINHA * altura
    return [eixo.ponto(s0, baixo), eixo.ponto(s0 + largura, baixo), eixo.ponto(s0 + largura, altura),
            eixo.ponto(s0, altura)]


# --- grupos ---------------------------------------------------------------------------------------

def _ordem_natural(texto):
    """'C2' antes de 'C10'."""
    return [(1, int(parte), "") if parte.isdigit() else (0, 0, parte) for parte in re.split(r"(\d+)", texto) if parte]


def grupos(condutores):
    """Um grupo por circuito (e por seção, se o circuito tiver cabos diferentes), em ordem de número.

    Args:
        condutores: [{'secao', 'funcao', 'circuito'}] de um trecho (``core.rede.analisar``); com mais de um
            quadro, 'numero' é o circuito sem o nome do quadro, o que se escreve na planta.
    Returns:
        [{'circuito', 'condutores': ['F', 'N', 'R'], 'comandos': ['', '', 'a'] (a letra de cada retorno),
          'linhas': ['C2', '#2,5']}].
    """
    por_circuito = {}
    for c in condutores:
        por_circuito.setdefault((str(c.get("circuito") or ""), float(c["secao"])), []).append(c)
    numeros = {chave: str(numero_do_circuito(do_grupo[0]) or "") for chave, do_grupo in por_circuito.items()}
    ordem = sorted(por_circuito, key=lambda chave: (_ordem_natural(numeros[chave]), chave))
    lista = []
    for circuito, secao in ordem:
        do_grupo = por_circuito[circuito, secao]
        letras = lista_de_condutores(condutores_do_circuito(do_grupo))
        retornos = iter(sorted((str(c.get("comando") or "") for c in do_grupo if c["funcao"] == "retorno"),
                               key=lambda letra: (len(letra), letra)))
        lista.append({"circuito": circuito, "condutores": letras,
                      "comandos": [next(retornos) if letra == "R" else "" for letra in letras],
                      "linhas": ([numeros[circuito, secao]] if circuito else []) + [f"#{secao:g}".replace(".", ",")]})
    return lista


def _posicoes(grupo, altura):
    """(posição de cada traço a partir do meio do primeiro, folga antes do primeiro e depois do último):
    os traços dos retornos se afastam para a letra de um não encostar na do outro."""
    passo = altura * ALTURA_TRACO / 2.0
    meias = [max(passo, (len(letra) * LARGURA_LETRA + ESPACO_ENTRE_LETRAS) * altura if letra else 0.0) / 2.0
             for letra in grupo["comandos"]]
    posicoes = [0.0]
    for antes, depois in zip(meias, meias[1:]):
        posicoes.append(posicoes[-1] + antes + depois)
    return posicoes, meias[0], meias[-1]


def _larguras(lista, altura):
    """Largura de cada grupo: a maior entre as marcas e o texto."""
    larguras = []
    for g in lista:
        posicoes, antes, depois = _posicoes(g, altura)
        larguras.append(max(antes + posicoes[-1] + depois,
                            max(len(linha) for linha in g["linhas"]) * LARGURA_LETRA * altura))
    return larguras


def _linhas_de_letras(lista):
    """1 se algum retorno do desenho tem letra (uma linha a mais entre os traços e os números), senão 0."""
    return int(any(any(g["comandos"]) for g in lista))


def _comprimento(lista, altura):
    return sum(_larguras(lista, altura)) + (len(lista) - 1) * ESPACO_ENTRE_CIRCUITOS * altura


def _marcas(lista, eixo, inicio, altura):
    """Os grupos sobre o eixo, a partir de ``inicio``: (segmentos, textos)."""
    h = altura * ALTURA_TRACO
    base_letra = -h / 2.0 - (AFASTAMENTO_TEXTO + 1.0) * altura
    base_numero = base_letra - _linhas_de_letras(lista) * ENTRELINHA * altura
    segmentos, letras, textos = [], [], []
    s = inicio
    for grupo, largura in zip(lista, _larguras(lista, altura)):
        meio = s + largura / 2.0
        posicoes, antes, depois = _posicoes(grupo, altura)
        primeiro = meio - (antes + posicoes[-1] + depois) / 2.0 + antes  # o conjunto no meio do grupo
        for condutor, comando, posicao in zip(grupo["condutores"], grupo["comandos"], posicoes):
            traco = primeiro + posicao
            for x1, y1, x2, y2 in fiacao([condutor], h)["linhas"][1:]:  # a primeira linha é o próprio eletroduto
                segmentos.append((*eixo.ponto(traco - h / 2.0 + x1, y1), *eixo.ponto(traco - h / 2.0 + x2, y2)))
            if comando:
                x, y = eixo.ponto(traco, base_letra)
                letras.append({"x": x, "y": y, "angulo": eixo.angulo, "linhas": [comando]})
        x, y = eixo.ponto(meio, base_numero)
        textos.append({"x": x, "y": y, "angulo": eixo.angulo, "linhas": grupo["linhas"]})
        s += largura + ESPACO_ENTRE_CIRCUITOS * altura
    return segmentos, textos + letras


def _area(lista, eixo, inicio, altura):
    """Cantos da faixa que os grupos ocupam, dos traços ao pé do texto."""
    linhas = max(len(g["linhas"]) for g in lista) + _linhas_de_letras(lista)
    alto = altura * ALTURA_TRACO / 2.0
    baixo = -alto - (AFASTAMENTO_TEXTO + 1.0 + (linhas - 1) * ENTRELINHA + 0.2) * altura
    fim = inicio + _comprimento(lista, altura)
    return [eixo.ponto(inicio, baixo), eixo.ponto(fim, baixo), eixo.ponto(fim, alto), eixo.ponto(inicio, alto)]


def area_em(lista, posicao, altura):
    """Cantos da faixa dos grupos com o meio das marcas em ``posicao`` (x, y, ângulo)."""
    x, y, angulo = posicao
    giro = math.radians(angulo)
    return _area(lista, _Eixo(x, y, math.cos(giro), math.sin(giro)), -_comprimento(lista, altura) / 2.0, altura)


def distancia_ate(poligono, ponto):
    """Distância do ponto ao polígono convexo; 0 dentro dele."""
    if cruzam(poligono, [ponto, ponto]):
        return 0.0
    distancias = []
    for (x1, y1), (x2, y2) in zip(poligono, poligono[1:] + poligono[:1]):
        dx, dy = x2 - x1, y2 - y1
        s = ((ponto[0] - x1) * dx + (ponto[1] - y1) * dy) / ((dx * dx + dy * dy) or 1.0)
        s = min(max(s, 0.0), 1.0)
        distancias.append(math.dist(ponto, (x1 + s * dx, y1 + s * dy)))
    return min(distancias)


# --- onde desenhar --------------------------------------------------------------------------------

def _eixo_do_trecho(trecho):
    """(eixo no sentido de leitura, comprimento): da esquerda para a direita ou de baixo para cima."""
    (ax, ay), (bx, by) = trecho["de"], trecho["ate"]
    comprimento = math.hypot(bx - ax, by - ay)
    if comprimento <= 0:
        return None, 0.0
    ux, uy = (bx - ax) / comprimento, (by - ay) / comprimento
    if ux < -1e-9 or (abs(ux) <= 1e-9 and uy < 0):
        ax, ay, ux, uy = bx, by, -ux, -uy
    return _Eixo(ax, ay, ux, uy), comprimento


def _na_linha(lista, eixo, comprimento, altura):
    """Candidatos sobre o próprio eletroduto: [(custo, área, segmentos da chamada, eixo, início)]."""
    livre = comprimento - 2 * MARGEM_DA_PONTA_MM - _comprimento(lista, altura)
    if livre < 0:
        return []
    return [(0.1 * i, _area(lista, eixo, MARGEM_DA_PONTA_MM + livre * posicao, altura), [], eixo,
             MARGEM_DA_PONTA_MM + livre * posicao) for i, posicao in enumerate(POSICOES_NA_LINHA)]


def _em_chamada(lista, eixo, comprimento, altura):
    """Candidatos numa linha horizontal fora do eletroduto, ligada ao meio dele por uma inclinada."""
    mx, my = eixo.ponto(comprimento / 2.0, 0.0)
    total, sobra = _comprimento(lista, altura), SOBRA_DA_CHAMADA * altura
    candidatos = []
    for i, alcance in enumerate(ALCANCES_DA_CHAMADA):
        for sy in (1, -1):
            for sx in (1, -1):
                dx, dy = sx * INCLINACAO_DA_CHAMADA * alcance * altura, sy * alcance * altura
                paralela = abs(dx * eixo.ux + dy * eixo.uy) / math.hypot(dx, dy)  # rente ao eletroduto confunde
                x, y = round(mx + dx, 6), round(my + dy, 6)
                fim = round(x + sx * (total + 2 * sobra), 6)
                prateleira = _Eixo(min(x, fim), y, 1.0, 0.0)
                candidatos.append((CUSTO_CHAMADA + i + 1.5 * paralela, _area(lista, prateleira, sobra, altura),
                                   [(mx, my, x, y), (x, y, fim, y)], prateleira, sobra))
    return candidatos


def angulo_legivel(graus):
    """O ângulo do texto que se lê da esquerda para a direita ou de baixo para cima: (-90, 90]."""
    graus = (float(graus) + 90.0) % 180.0 - 90.0
    return 90.0 if graus <= -90.0 + 1e-6 else graus + 0.0


def _no_lugar(lista, eixo, comprimento, altura, lugar):
    """O lugar escolhido pelo usuário, como um candidato: em cima do eletroduto, se ele a soltou ali, ou com
    a chamada mais curta até ele.

    Args:
        lugar: (dx, dy, ângulo) do meio das marcas a partir do meio do trecho.
    """
    mx, my = eixo.ponto(comprimento / 2.0, 0.0)
    x, y, total = mx + lugar[0], my + lugar[1], _comprimento(lista, altura)
    s, t = (x - eixo.x) * eixo.ux + (y - eixo.y) * eixo.uy, (y - eixo.y) * eixo.ux - (x - eixo.x) * eixo.uy
    if abs(t) <= ENCOSTO * altura and 0.0 <= s <= comprimento:
        inicio = s - total / 2.0
        return 0.0, _area(lista, eixo, inicio, altura), [], eixo, inicio
    angulo, meia = math.radians(angulo_legivel(lugar[2])), total / 2.0 + SOBRA_DA_CHAMADA * altura
    linha = _Eixo(x, y, math.cos(angulo), math.sin(angulo))
    margem = min(MARGEM_DA_CHAMADA_MM, comprimento / 3.0)

    def chamada(ponta):
        px, py = linha.ponto(ponta, 0.0)
        no_trecho = (px - eixo.x) * eixo.ux + (py - eixo.y) * eixo.uy
        return (*eixo.ponto(min(max(no_trecho, margem), comprimento - margem), 0.0), px, py)

    curta = min((chamada(-meia), chamada(meia)), key=lambda c: math.hypot(c[2] - c[0], c[3] - c[1]))
    return (0.0, _area(lista, linha, -total / 2.0, altura),
            [curta, (*linha.ponto(-meia, 0.0), *linha.ponto(meia, 0.0))], linha, -total / 2.0)


def montar(lista, de, ate, altura, lugar=None, candidato=None):
    """O desenho dos grupos ``lista`` no trecho, no ``lugar`` do usuário ou no ``candidato`` já escolhido.

    Returns:
        {'lista', 'de', 'ate', 'altura', 'lugar', 'chamada' (bool), 'linha_chamada', 'marcas',
         'segmentos' (a chamada e as marcas), 'textos', 'area', 'posicao': (x, y, ângulo) do meio das marcas}.
    """
    if candidato is None:
        candidato = _no_lugar(lista, *_eixo_do_trecho({"de": de, "ate": ate}), altura, lugar)
    _, area, chamada, base, inicio = candidato
    marcas, textos = _marcas(lista, base, inicio, altura)
    return {"lista": lista, "de": de, "ate": ate, "altura": altura, "lugar": lugar, "chamada": bool(chamada),
            "linha_chamada": chamada, "marcas": marcas, "segmentos": chamada + marcas, "textos": textos, "area": area,
            "posicao": (*base.ponto(inicio + _comprimento(lista, altura) / 2.0, 0.0), base.angulo)}


def _tracos_do_texto(bloco, altura):
    """Segmentos de um texto centrado, com as outras linhas embaixo da primeira."""
    angulo = math.radians(bloco["angulo"])
    eixo = _Eixo(bloco["x"], bloco["y"], math.cos(angulo), math.sin(angulo))
    segmentos = []
    for i, linha in enumerate(bloco["linhas"]):
        largura, tracos = texto_em_tracos(linha, ALTURA_DO_TRACADO * altura)
        baixo = i * ENTRELINHA * altura
        segmentos += [(*eixo.ponto(x1 - largura / 2.0, y1 - baixo), *eixo.ponto(x2 - largura / 2.0, y2 - baixo))
                      for _, x1, y1, x2, y2 in tracos]
    return segmentos


def primitivas(item, chamada=True):
    """O desenho inteiro em linhas (``core.simbolos``), com os textos em traços, no sistema do objeto: a origem
    no meio das marcas e o x ao longo delas. Sem ``chamada``, só as marcas e os textos."""
    x, y, angulo = item["posicao"]
    ux, uy = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))

    def local(px, py):
        return (px - x) * ux + (py - y) * uy, (py - y) * ux - (px - x) * uy

    segmentos = (item["linha_chamada"] if chamada else []) + item["marcas"]
    for bloco in item["textos"]:
        segmentos = segmentos + _tracos_do_texto(bloco, item["altura"])
    return [("linha", *local(x1, y1), *local(x2, y2)) for x1, y1, x2, y2 in segmentos]


def _meio(trecho):
    return (trecho["de"][0] + trecho["ate"][0]) / 2.0, (trecho["de"][1] + trecho["ate"][1]) / 2.0


def lugares(pedidos, ajustes):
    """O lugar escolhido de cada desenho, ou None: o do mesmo eletroduto (com os mesmos fios ou, senão, no
    trecho mais perto) ou o de um trecho refeito no mesmo lugar com outro nome. Cada ajuste vale uma vez.

    Args:
        pedidos, ajustes: [{'dono', 'pavimento', 'de', 'ate', 'lista'}]; os ajustes, com 'lugar'.
    """
    pares = []
    for i, pedido in enumerate(pedidos):
        for j, ajuste in enumerate(ajustes):
            if pedido["pavimento"] != ajuste["pavimento"]:
                continue
            distancia, mesmo = math.dist(_meio(pedido), _meio(ajuste)), pedido["dono"] == ajuste["dono"]
            if mesmo or distancia <= MESMO_LUGAR_MM:
                pares.append((not mesmo, pedido["lista"] != ajuste["lista"], distancia, i, j))
    achados, usados = [None] * len(pedidos), set()
    for *_, i, j in sorted(pares):
        if achados[i] is None and j not in usados:
            achados[i] = ajustes[j]["lugar"]
            usados.add(j)
    return achados


def _melhor(candidatos, obstaculos, linhas, propria):
    """O candidato de menor custo: cobre menos textos, símbolos e outros eletrodutos."""
    def custo(candidato):
        base, area, chamada, _, _ = candidato
        total = base + CUSTO_CRUZAMENTO * sum(cruzam(area, o) for o in obstaculos + linhas)
        for x1, y1, x2, y2 in chamada:
            total += CUSTO_LINHA_CRUZADA * sum(cruzam([(x1, y1), (x2, y2)], o) for o in obstaculos)
        if chamada and cruzam(area, propria):
            total += CUSTO_CRUZAMENTO
        return total
    return min(candidatos, key=custo)


def _escolhidos(trechos):
    """Num mesmo eletroduto, os trechos com os mesmos fios levam um desenho só, no mais longo."""
    escolhidos = {}
    for trecho in trechos:
        if trecho.get("tipo", "eletroduto") != "eletroduto" or not trecho["condutores"] or "de" not in trecho:
            continue
        lista = grupos(trecho["condutores"])
        chave = (trecho.get("pavimento", ""), trecho["dono"],
                 tuple((g["circuito"], *g["condutores"], *g["comandos"], *g["linhas"]) for g in lista))
        if chave not in escolhidos or trecho["comprimento"] > escolhidos[chave][0]["comprimento"]:
            escolhidos[chave] = (trecho, lista)
    return list(escolhidos.values())


def _pavimento(trecho):
    return trecho.get("pavimento", "")


def desenhar(trechos, altura=100.0, obstaculos=None, ajustes=()):
    """Fiação de cada eletroduto na planta.

    Args:
        trechos: os de ``core.rede.analisar`` (as eletrocalhas não recebem marcas, só são evitadas).
        altura: altura do texto [mm]; as outras medidas acompanham.
        obstaculos: {pavimento: [polígonos]} dos símbolos e textos a não cobrir.
        ajustes: os lugares escolhidos pelo usuário (veja ``lugares``); os outros desenhos desviam deles.
    Returns:
        [{'dono', 'pavimento', 'chamada' (bool), 'segmentos': [(x1, y1, x2, y2)], 'area' (cantos),
          'textos': [{'x', 'y' (meio da base da primeira linha), 'angulo', 'linhas'}] (o número e a seção
          de cada grupo e depois a letra de cada retorno),
          'condutores': 'F+N+T', 'circuitos': ['C1', 'C2'], e o resto de ``montar``}].
    """
    linhas, segmentos_de = {}, {}
    for trecho in trechos:
        if "de" in trecho:
            segmento = [trecho["de"], trecho["ate"]]
            linhas.setdefault(trecho.get("pavimento", ""), []).append((_limites(segmento), segmento))
            segmentos_de[id(trecho)] = segmento
    preparados = []
    for trecho, lista in _escolhidos(trechos):
        eixo, comprimento = _eixo_do_trecho(trecho)
        if eixo is not None:
            preparados.append((trecho, lista, eixo, comprimento, _na_linha(lista, eixo, comprimento, altura)))
    pavs = {trecho.get("pavimento", "") for trecho, *_ in preparados}
    ocupado = {pav: _com_limites((obstaculos or {}).get(pav, [])) for pav in pavs}
    pedidos = [{"dono": t["dono"], "pavimento": t.get("pavimento", ""), "de": t["de"], "ate": t["ate"], "lista": lista}
               for t, lista, *_ in preparados]
    escolhidos = lugares(pedidos, list(ajustes)) if ajustes else [None] * len(pedidos)
    resultado = {}

    def guardar(ordem, trecho, item):
        ocupado[_pavimento(trecho)].append((_limites(item["area"]), item["area"]))
        resultado[ordem] = {"dono": trecho["dono"], "pavimento": _pavimento(trecho), **item,
                            "condutores": condutores_do_circuito(trecho["condutores"]),
                            "circuitos": [g["circuito"] for g in item["lista"] if g["circuito"]]}

    for ordem, (trecho, lista, *_) in enumerate(preparados):
        if escolhidos[ordem] is not None:
            guardar(ordem, trecho, montar(lista, trecho["de"], trecho["ate"], altura, escolhidos[ordem]))
    # primeiro os que cabem na linha; as chamadas, que têm mais para onde ir, desviam deles
    for ordem, (trecho, lista, eixo, comprimento, na_linha) in sorted(enumerate(preparados), key=lambda p: not p[1][4]):
        if ordem in resultado:
            continue
        pav = _pavimento(trecho)
        candidatos = na_linha + _em_chamada(lista, eixo, comprimento, altura)
        regiao = _limites([p for c in candidatos for p in c[1]])
        perto = _na_regiao(regiao, ocupado[pav])
        outras = [s for s in _na_regiao(regiao, linhas.get(pav, [])) if s is not segmentos_de[id(trecho)]]
        melhor = _melhor(candidatos, perto, outras, [trecho["de"], trecho["ate"]])
        guardar(ordem, trecho, montar(lista, trecho["de"], trecho["ate"], altura, candidato=melhor))
    return [resultado[i] for i in sorted(resultado)]

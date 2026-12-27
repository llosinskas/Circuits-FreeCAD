"""Traçado 3D dos eletrodutos de caixa a caixa, sem FreeCAD.

Como na obra, a caixa é a passagem: o eletroduto termina na parede dela e outro sai
dali. Cada eletroduto é dividido nas caixas em que tem vértice (ou em que outro
eletroduto chega) e cada pedaço, um **tramo**, entra na caixa:

- pelo **topo**, se está mais alto que ela (o eletroduto do teto desce até a tomada);
- pela **base**, se está mais baixo (o do piso sobe);
- pela **lateral**, se está na altura dela (a luminária no teto).

Os que entram pelo mesmo lado ficam lado a lado na largura da caixa, na ordem da
direção de onde vêm, cada um com a própria vertical e curva. Caixas uma em cima da
outra na mesma posição em planta (a tomada embaixo do interruptor) são ligadas por
um tubo entre elas. A ponta fora de uma caixa fica como está, encurtada pela curva
da descida (``core.pecas_eletroduto``) se há uma ali.

Unidades: mm. As alturas dos eletrodutos e das caixas usam a mesma referência.
"""
import math

TOLERANCIA_MM = 50.0  # vértice do eletroduto a até isto do ponto da caixa está ligado a ela
TOLERANCIA_ALTURA_MM = 10.0
FOLGA_TUBOS_MM = 6.0  # entre eletrodutos vizinhos na mesma face da caixa
PENETRACAO_MM = 2.0  # a ponta entra na caixa, para não ficar fresta
CIMA, BAIXO, LADO = "cima", "baixo", "lado"


def _base_e_topo(caixa):
    z0, dz = caixa["local"][2], caixa["local"][5]
    return caixa["altura"] + z0, caixa["altura"] + z0 + dz


def _global(caixa, u, v):
    """Ponto (u, v) do sistema da caixa em planta."""
    a = math.radians(caixa["angulo"])
    return (caixa["x"] + u * math.cos(a) - v * math.sin(a), caixa["y"] + u * math.sin(a) + v * math.cos(a))


def _no_sistema(caixa, dx, dy):
    a = math.radians(caixa["angulo"])
    return dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)


def caixa_de_chegada(caixas, altura):
    """Das caixas na mesma posição em planta, a mais perto da altura do eletroduto."""
    def distancia(caixa):
        base, topo = _base_e_topo(caixa)
        return max(base - altura, altura - topo, 0.0)
    return min(caixas, key=distancia)


def _lado(caixa, altura):
    base, topo = _base_e_topo(caixa)
    if altura > topo + TOLERANCIA_ALTURA_MM:
        return CIMA
    return BAIXO if altura < base - TOLERANCIA_ALTURA_MM else LADO


def _espalhar(quantidade, passo, espaco):
    """Posições centradas em zero, a cada ``passo`` ou mais juntas, para caber em ``espaco``."""
    if quantidade < 2:
        return [0.0]
    passo = min(passo, espaco / (quantidade - 1))
    return [(i - (quantidade - 1) / 2.0) * passo for i in range(quantidade)]


def _posicoes_na_face(caixa, chegadas):
    """[(x, y)] de cada eletroduto na face de cima ou de baixo da caixa.

    ``chegadas``: [(direção (dx, dy) para onde o eletroduto vai, raio)]. Uma fileira ao longo do
    lado maior, na ordem da direção (para não se cruzarem); o que não couber, em mais fileiras.
    """
    x0, y0, _, dx, dy, _ = caixa["local"]
    cu, cv = x0 + dx / 2.0, y0 + dy / 2.0
    ao_longo_de_x = dx >= dy
    comprido, estreito = (dx, dy) if ao_longo_de_x else (dy, dx)
    raio = max(r for _, r in chegadas)
    passo = 2 * raio + FOLGA_TUBOS_MM
    util, fundo = max(comprido - 2 * raio, 1.0), max(estreito - 2 * raio, 1.0)
    por_fileira = min(len(chegadas), int(util / passo + 1e-9) + 1)
    if len(chegadas) > por_fileira and fundo < passo:  # não cabe outra fileira: aperta esta
        fileiras_possiveis = max(1, int(fundo / (2 * raio)) + 1)
        por_fileira = max(por_fileira, math.ceil(len(chegadas) / fileiras_possiveis))
    fileiras = math.ceil(len(chegadas) / por_fileira)

    def chave(indice):
        u, v = _no_sistema(caixa, *chegadas[indice][0])
        ao_longo, atraves = (u, v) if ao_longo_de_x else (v, u)
        return round(ao_longo, 6), round(atraves, 6)

    ordem = sorted(range(len(chegadas)), key=chave)
    colunas = math.ceil(len(ordem) / fileiras)
    posicoes = [None] * len(ordem)
    desvios = _espalhar(fileiras, passo, fundo)
    for coluna, s in enumerate(_espalhar(colunas, passo, util)):
        for desvio, indice in zip(desvios, ordem[coluna * fileiras:(coluna + 1) * fileiras]):
            u, v = (s, desvio) if ao_longo_de_x else (desvio, s)
            posicoes[indice] = _global(caixa, cu + u, cv + v)
    return posicoes


def _saida_lateral(caixa, para):
    """Ponto na parede da caixa, na direção do centro dela até ``para``; None se ``para`` está dentro dela."""
    x0, y0, _, dx, dy, _ = caixa["local"]
    cu, cv = x0 + dx / 2.0, y0 + dy / 2.0
    cx, cy = _global(caixa, cu, cv)
    u, v = _no_sistema(caixa, para[0] - cx, para[1] - cy)
    limites = [meia / abs(c) for c, meia in ((u, dx / 2.0), (v, dy / 2.0)) if abs(c) > 1e-9]
    fator = min(limites, default=1.0)
    if fator >= 1.0:
        return None
    fator = max(fator - PENETRACAO_MM / math.hypot(u, v), 0.0)
    return _global(caixa, cu + u * fator, cv + v * fator)


def _sem_repetidos(pontos):
    """Tira os pontos repetidos e os que estão no meio de uma reta."""
    limpos = []
    for p in pontos:
        if limpos and math.dist(limpos[-1], p) < 1e-6:
            continue
        limpos.append(tuple(float(c) for c in p))
    i = 1
    while i < len(limpos) - 1:
        if _desvio(limpos[i - 1], limpos[i], limpos[i + 1]) < 1e-3:
            del limpos[i]
        else:
            i += 1
    return limpos


def _unitario(a, b):
    d = math.dist(a, b)
    return tuple((q - p) / d for p, q in zip(a, b))


def _desvio(a, b, c):
    """Ângulo de mudança de direção em b [rad]."""
    u, v = _unitario(a, b), _unitario(b, c)
    return math.acos(max(-1.0, min(1.0, sum(p * q for p, q in zip(u, v)))))


def _andar(p, direcao, d):
    return tuple(a + b * d for a, b in zip(p, direcao))


def tramo(pontos, raio_curva, raio_tubo):
    """Eixo do tubo pelos pontos (x, y, z), com curvas nas quinas.

    O raio diminui para caber nos trechos vizinhos; onde nem o menor raio possível (o do
    próprio tubo) cabe, a quina fica viva.

    Returns:
        {'elementos': [('linha', a, b) ou ('arco', a, meio, b)], 'viva': há quina viva}.
    """
    pontos = _sem_repetidos(pontos)
    if len(pontos) < 2:
        return {"elementos": [], "viva": False}
    elementos, viva, atual, ultimo = [], False, pontos[0], len(pontos) - 1
    for i in range(1, ultimo):
        a, b, c = pontos[i - 1:i + 2]
        desvio = _desvio(a, b, c)
        antes = math.dist(a, b) * (0.5 if i > 1 else 0.98)
        depois = math.dist(b, c) * (0.5 if i + 1 < ultimo else 0.98)
        meia = math.tan(desvio / 2.0) if desvio < math.pi - 1e-6 else math.inf
        raio = min(raio_curva, min(antes, depois) / meia)
        if raio < 1.05 * raio_tubo:
            viva = True
            elementos.append(("linha", atual, b))
            atual = b
            continue
        u, v = _unitario(a, b), _unitario(b, c)
        inicio, fim = _andar(b, u, -raio * meia), _andar(b, v, raio * meia)
        corda = tuple((p + q) / 2.0 for p, q in zip(inicio, fim))
        ao_centro = _unitario(b, corda)
        centro = _andar(b, ao_centro, raio / math.cos(desvio / 2.0))
        meio = _andar(centro, ao_centro, -raio)
        if math.dist(atual, inicio) > 1e-6:
            elementos.append(("linha", atual, inicio))
        elementos.append(("arco", inicio, meio, fim))
        atual = fim
    if math.dist(atual, pontos[-1]) > 1e-6:
        elementos.append(("linha", atual, pontos[-1]))
    return {"elementos": elementos, "viva": viva}


def _agrupar_caixas(caixas, vertices):
    """Grupos de caixas na mesma posição em planta que têm um vértice de eletroduto ali."""
    grupos = []
    for caixa in caixas:
        if not any(math.dist(v, (caixa["x"], caixa["y"])) <= TOLERANCIA_MM for v in vertices):
            continue
        grupo = next((g for g in grupos if math.dist((g[0]["x"], g[0]["y"]), (caixa["x"], caixa["y"])) <= TOLERANCIA_MM),
                     None)
        grupo.append(caixa) if grupo else grupos.append([caixa])
    return grupos


def _com_caixas(pontos, grupos):
    """[(ponto, grupo de caixas ou None)] do eletroduto, com as caixas ligadas no meio de um trecho."""
    def grupo_em(p):
        return next((g for g in grupos if any(math.dist(p, (c["x"], c["y"])) <= TOLERANCIA_MM for c in g)), None)

    marcados = [(tuple(p), grupo_em(p)) for p in pontos]
    resultado = marcados[:1]
    for (a, ga), (b, gb) in zip(marcados, marcados[1:]):
        comprimento = math.dist(a, b)
        meio = []
        for g in grupos if comprimento > 0 else ():
            if g is ga or g is gb:
                continue
            p = (g[0]["x"], g[0]["y"])
            s = sum((q - o) * (f - o) for q, o, f in zip(p, a, b)) / comprimento
            pe = tuple(o + (f - o) * s / comprimento for o, f in zip(a, b))
            if 0 < s < comprimento and math.dist(p, pe) <= TOLERANCIA_MM:
                meio.append((s, pe, g))
        resultado += [(pe, g) for _, pe, g in sorted(meio, key=lambda m: m[0])] + [(b, gb)]
    return resultado


def _encurtar(pontos, cortes):
    """Encurta as pontas que estão sobre uma descida, pelo raio da curva dela."""
    pontos = list(pontos)
    for x, y, corte in cortes:
        for ponta, vizinho in ((0, 1), (-1, -2)):
            if math.dist(pontos[ponta], (x, y)) <= TOLERANCIA_MM:
                if math.dist(pontos[ponta], pontos[vizinho]) > corte + 1.0:
                    pontos[ponta] = _andar(pontos[ponta], _unitario(pontos[ponta], pontos[vizinho]), corte)
                break
    return pontos


def _ligacoes_entre(grupos, chegadas_por_grupo):
    """Tubos retos entre as caixas empilhadas de cada grupo, no diâmetro do maior eletroduto que chega."""
    ligacoes = []
    for indice, grupo in enumerate(grupos):
        raio, nome = max(chegadas_por_grupo.get(indice, [(0.0, "")]))
        if raio <= 0:
            continue
        empilhadas = sorted(grupo, key=lambda c: -c["altura"])
        for cima, baixo in zip(empilhadas, empilhadas[1:]):
            z1, z2 = _base_e_topo(cima)[0], _base_e_topo(baixo)[1]
            if z1 - z2 < 1.0:
                continue
            x0, y0, _, dx, dy, _ = baixo["local"]
            x, y = _global(baixo, x0 + dx / 2.0, y0 + dy / 2.0)
            ligacoes.append(dict(tramo([(x, y, z1 + PENETRACAO_MM), (x, y, z2 - PENETRACAO_MM)], 0.0, raio),
                                 caixas=(cima["id"], baixo["id"]), raio=raio, nome=nome))
    return ligacoes


def tracar(caminhos, caixas, cortes=None):
    """Tramos 3D dos eletrodutos de um pavimento.

    Args:
        caminhos: um por lance de mesma altura: ``nome``, ``pontos`` [(x, y)], ``altura``,
            ``raio`` (externo do tubo) e ``raio_curva``.
        caixas: ``id``, ``x``, ``y``, ``angulo`` [graus], ``altura`` e ``local``, o volume no
            sistema dela (``core.simbolos.caixa_local``).
        cortes: {nome: [(x, y, comprimento)]} das pontas livres sobre uma descida.
    Returns:
        (tramos, ligações): cada tramo como em ``tramo``, com ``nome`` e ``raio``; as ligações
        entre caixas empilhadas, com ``caixas`` (id de cima, id de baixo), ``raio`` e o ``nome`` do eletroduto que chega.
    """
    cortes = cortes or {}
    caminhos = [c for c in caminhos if len(c["pontos"]) > 1]
    grupos = _agrupar_caixas(caixas, [tuple(p) for c in caminhos for p in c["pontos"]])
    indice_do_grupo = {id(g): i for i, g in enumerate(grupos)}
    pedacos, faces, chegadas = [], {}, {}
    for caminho in caminhos:
        marcados = _com_caixas(caminho["pontos"], grupos)
        inicio = 0
        for i in range(1, len(marcados)):
            if marcados[i][1] is None and i < len(marcados) - 1:
                continue
            trecho = marcados[inicio:i + 1]
            inicio = i
            pontos = [p for p, _ in trecho]
            if sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:])) < 1.0:
                continue
            pedaco = {"caminho": caminho, "pontos": pontos, "pontas": [None, None]}
            for lado, (grupo, vizinho) in enumerate(((trecho[0][1], pontos[1]), (trecho[-1][1], pontos[-2]))):
                if grupo is None:
                    continue
                caixa = caixa_de_chegada(grupo, caminho["altura"])
                face = _lado(caixa, caminho["altura"])
                pedaco["pontas"][lado] = (caixa, face)
                chegadas.setdefault(indice_do_grupo[id(grupo)], []).append((caminho["raio"], caminho["nome"]))
                if face != LADO:
                    no = pontos[0] if lado == 0 else pontos[-1]
                    direcao = _unitario(no, vizinho) if math.dist(no, vizinho) > 0 else (0.0, 0.0)
                    faces.setdefault((caixa["id"], face), (caixa, []))[1].append((pedaco, lado, direcao))
            pedacos.append(pedaco)

    entradas = {}
    for caixa, lista in faces.values():
        posicoes = _posicoes_na_face(caixa, [(direcao, p["caminho"]["raio"]) for p, _, direcao in lista])
        for (pedaco, lado, _), posicao in zip(lista, posicoes):
            entradas[(id(pedaco), lado)] = posicao

    tramos = []
    for pedaco in pedacos:
        caminho, z = pedaco["caminho"], float(pedaco["caminho"]["altura"])
        livres = [ponta is None for ponta in pedaco["pontas"]]
        planta = list(pedaco["pontos"])
        if any(livres):
            aparados = _encurtar(planta, cortes.get(caminho["nome"], ()))
            planta = [aparados[0] if livres[0] else planta[0]] + planta[1:-1] + [aparados[-1] if livres[1] else planta[-1]]
        verticais, dentro = [None, None], False
        for lado, ponta in enumerate(pedaco["pontas"]):
            if ponta is None:
                continue
            caixa, face = ponta
            i, vizinho = (0, 1) if lado == 0 else (-1, -2)
            if face == LADO:
                parede = _saida_lateral(caixa, planta[vizinho])
                dentro = dentro or parede is None
                planta[i] = parede or planta[i]
                continue
            planta[i] = entradas[(id(pedaco), lado)]
            base, topo = _base_e_topo(caixa)
            verticais[lado] = (*planta[i], topo - PENETRACAO_MM if face == CIMA else base + PENETRACAO_MM)
        if dentro and len(planta) == 2:
            continue  # as duas pontas na mesma caixa, ou em caixas encostadas
        pontos = [(x, y, z) for x, y in planta]
        pontos = [verticais[0]] * bool(verticais[0]) + pontos + [verticais[1]] * bool(verticais[1])
        novo = tramo(pontos, caminho["raio_curva"], caminho["raio"])
        if novo["elementos"]:
            tramos.append(dict(novo, nome=caminho["nome"], raio=caminho["raio"]))
    return tramos, _ligacoes_entre(grupos, chegadas)

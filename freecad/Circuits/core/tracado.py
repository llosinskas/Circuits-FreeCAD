"""Traçado automático dos eletrodutos: do quadro a todos os pontos da planta, sem FreeCAD.

Cada pavimento vira uma árvore (algoritmo de Prim, a menor soma de comprimentos)
que parte do quadro de distribuição e chega a todas as caixas, com regras de quem
pode alimentar quem, como se faz numa instalação residencial embutida:

- o quadro, os pontos de luz (e os de teto em geral) e as caixas de passagem
  distribuem: deles saem eletrodutos para qualquer caixa, pelo teto ou laje
  (``TETO``);
- as tomadas baixas (até ``ALTURA_BAIXA_MM`` do piso) também se ligam entre si,
  pelo piso (``PISO``): o primeiro eletroduto desce do teto e os outros correm
  pelo piso de uma tomada à outra;
- interruptores e as outras tomadas (média, alta, chuveiro, ar-condicionado) são
  pontas: recebem um eletroduto e não alimentam ninguém. O interruptor recebe o
  eletroduto de uma luz que ele comanda (mesma letra em ``comando``), se houver
  alguma; sem luz do comando dele, do que estiver mais perto.

Os eletrodutos que o usuário já desenhou contam: os vértices da rede que chega ao
quadro entram na árvore desde o começo (pode-se derivar deles) e as caixas que já
estão nessa rede ficam como estão.

Cada caixa vai para o quadro dela (``quadro`` igual a uma das ``refs`` do
quadro) ou, sem quadro informado, para o mais perto.

Comprimentos em mm; os eletrodutos são retos, de caixa a caixa.
"""
import math

from freecad.Circuits.core.identificacao import letras_do_comando, luz_do_interruptor

TETO = "teto"
PISO = "piso"
ALTURA_BAIXA_MM = 600.0  # tomada baixa (300 mm) e de piso: ligam-se entre si pelo piso
ALTURA_TETO_MM = 1800.0  # ponto acima disto é de teto (ou arandela): distribui pelo teto
TOLERANCIA_MM = 50.0  # caixa ou vértice a até isto é o mesmo ponto (como em core.rede)

# Papéis na árvore.
QUADRO = "quadro"
LUZ = "luz"
PASSAGEM = "passagem"
TOMADA_BAIXA = "tomada_baixa"
PONTA = "ponta"
INTERRUPTOR = "interruptor"
REDE = "rede"  # vértice de um eletroduto já desenhado

DISTRIBUEM = (QUADRO, LUZ, PASSAGEM, REDE)


def papel(caixa):
    """Papel da caixa (dicionário de ``services.rede.listar_caixas``) na árvore."""
    tipo = caixa.get("tipo")
    if tipo in (QUADRO, PASSAGEM, INTERRUPTOR):
        return tipo
    altura = float(caixa.get("altura") or 0.0)
    if caixa.get("tipo_circuito") == "ILUM" or altura >= ALTURA_TETO_MM:
        return LUZ
    if altura <= ALTURA_BAIXA_MM:
        return TOMADA_BAIXA
    return PONTA


def pode_alimentar(de, para):
    """O nó de papel ``de`` (já na árvore) pode levar um eletroduto ao de papel ``para``?"""
    if de in DISTRIBUEM:
        return True
    return de == TOMADA_BAIXA and para == TOMADA_BAIXA


def instalacao(de, para):
    """Por onde passa o eletroduto: entre duas tomadas baixas, pelo piso; o resto, pelo teto."""
    return PISO if de == TOMADA_BAIXA and para == TOMADA_BAIXA else TETO


def quadro_da_caixa(caixa, quadros):
    """Índice do quadro que atende a caixa: o informado nela, senão o mais perto."""
    referencia = str(caixa.get("quadro") or "").strip()
    if referencia:
        for i, q in enumerate(quadros):
            if referencia in q.get("refs", ()) or referencia == q.get("id"):
                return i
    xy = (caixa["x"], caixa["y"])
    return min(range(len(quadros)), key=lambda i: math.dist(xy, (quadros[i]["x"], quadros[i]["y"])))


# --- rede já desenhada ----------------------------------------------------------------

def _componentes(linhas, tolerancia):
    """Vértices das linhas [(x, y)] e o componente (inteiro) de cada um: vértices a até ``tolerancia``
    são o mesmo nó, e vértices seguidos de uma linha estão ligados."""
    vertices = [p for linha in linhas for p in linha]
    pai = list(range(len(vertices)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    def unir(a, b):
        ra, rb = raiz(a), raiz(b)
        if ra != rb:
            pai[ra] = rb

    inicio = 0
    for linha in linhas:
        for k in range(1, len(linha)):
            unir(inicio + k - 1, inicio + k)
        inicio += len(linha)
    for i in range(len(vertices)):
        for j in range(i + 1, len(vertices)):
            if math.dist(vertices[i], vertices[j]) <= tolerancia:
                unir(i, j)
    return vertices, [raiz(i) for i in range(len(vertices))]


def rede_do_quadro(quadro, linhas, tolerancia=TOLERANCIA_MM):
    """Vértices dos eletrodutos desenhados que chegam ao quadro (o componente que passa por ele)."""
    vertices, componente = _componentes([list(map(tuple, l)) for l in linhas if len(l) >= 2], tolerancia)
    xy = (quadro["x"], quadro["y"])
    do_quadro = {componente[i] for i, v in enumerate(vertices) if math.dist(v, xy) <= tolerancia}
    unicos = []
    for i, v in enumerate(vertices):
        if componente[i] in do_quadro and all(math.dist(v, u) > tolerancia for u in unicos):
            unicos.append(v)
    return unicos


# --- árvore -----------------------------------------------------------------------------

def arvore(quadro, caixas, rede=(), tolerancia=TOLERANCIA_MM):
    """Árvore de eletrodutos de um quadro (Prim com as regras de ``pode_alimentar``).

    Args:
        quadro: {'id', 'x', 'y'}.
        caixas: caixas desse quadro ({'id', 'x', 'y', 'tipo', 'altura', 'comando', ...}).
        rede: vértices [(x, y)] da rede já desenhada que chega ao quadro.
    Returns:
        (trechos, já ligadas): trechos [{'de', 'ate', 'pontos': [(x, y), (x, y)], 'instalacao',
        'comprimento'}] (``de`` é o id da caixa ou ``None`` num vértice da rede) e os ids das
        caixas que já estavam na rede.
    """
    nos = [{"id": quadro["id"], "xy": (quadro["x"], quadro["y"]), "papel": QUADRO}]
    nos += [{"id": None, "xy": tuple(v), "papel": REDE} for v in rede
            if math.dist(v, nos[0]["xy"]) > tolerancia]
    na_arvore = [True] * len(nos)
    iniciais = nos[1:]  # só os vértices da rede: a caixa em cima do quadro não conta como ligada
    ja_ligadas = []
    for caixa in caixas:
        xy = (caixa["x"], caixa["y"])
        if any(math.dist(xy, n["xy"]) <= tolerancia for n in iniciais):
            ja_ligadas.append(caixa["id"])  # já está na rede desenhada: só passa a distribuir
            nos.append({"id": caixa["id"], "xy": xy, "papel": papel(caixa), "comando": caixa.get("comando", "")})
            na_arvore.append(True)
            continue
        nos.append({"id": caixa["id"], "xy": xy, "papel": papel(caixa), "comando": caixa.get("comando", "")})
        na_arvore.append(False)

    melhor = [(math.inf, None)] * len(nos)  # (peso, de) de cada nó fora da árvore
    # comando com luz neste quadro: o interruptor dele só recebe eletroduto de uma dessas luzes
    letras = [set(letras_do_comando(n.get("comando"))) for n in nos]  # várias no interruptor de mais de uma seção
    for no, do_no in zip(nos, letras):
        no["letras"] = do_no
    comandos_com_luz = set().union(*(n["letras"] for n in nos if n["papel"] == LUZ))

    def permitido(de, para):
        if not pode_alimentar(de["papel"], para["papel"]):
            return False
        if para["papel"] == INTERRUPTOR and para["letras"] & comandos_com_luz:
            return de["papel"] == LUZ and bool(de["letras"] & para["letras"])
        return True

    def relaxar(i):
        for j, no in enumerate(nos):
            if na_arvore[j] or not permitido(nos[i], no):
                continue
            p = math.dist(nos[i]["xy"], no["xy"])
            if p < melhor[j][0] - 1e-9:
                melhor[j] = (p, i)

    for i, dentro_ in enumerate(na_arvore):
        if dentro_:
            relaxar(i)
    trechos = []
    while True:
        fora = [j for j in range(len(nos)) if not na_arvore[j] and melhor[j][1] is not None]
        if not fora:
            break
        j = min(fora, key=lambda k: (melhor[k][0], k))
        i = melhor[j][1]
        na_arvore[j] = True
        a, b = nos[i], nos[j]
        if math.dist(a["xy"], b["xy"]) > 1e-6:
            trechos.append({"de": a["id"], "ate": b["id"], "pontos": [a["xy"], b["xy"]],
                            "instalacao": instalacao(a["papel"], b["papel"]),
                            "comprimento": math.dist(a["xy"], b["xy"])})
        relaxar(j)
    return trechos, ja_ligadas


def tracar(caixas, linhas=(), tolerancia=TOLERANCIA_MM):
    """Eletrodutos de um pavimento, de cada quadro às caixas dele.

    Args:
        caixas: caixas do pavimento (``services.rede.listar_caixas``), com os quadros (``tipo`` 'quadro').
        linhas: eletrodutos já desenhados [[(x, y), ...]].
    Returns:
        {'trechos': [... com 'quadro' = id do quadro], 'ja_ligadas': [ids], 'avisos': [textos]}.
    """
    quadros = [c for c in caixas if c.get("tipo") == QUADRO]
    # a tomada na caixa do interruptor não ganha eletroduto próprio: o dele leva os dois circuitos
    pontos = [c for c in caixas if c.get("tipo") != QUADRO and not c.get("na_caixa")]
    if not quadros:
        return {"trechos": [], "ja_ligadas": [],
                "avisos": ["sem quadro de distribuição na planta: insira o símbolo do quadro e trace de novo"]
                if pontos else []}
    por_quadro = [[] for _ in quadros]
    for caixa in pontos:
        luz = None  # o interruptor não informa o quadro: é o da luz que ele comanda
        if caixa.get("tipo") == INTERRUPTOR and not caixa.get("quadro"):
            luz = luz_do_interruptor(caixa, pontos)
        por_quadro[quadro_da_caixa(luz or caixa, quadros)].append(caixa)
    trechos, ja_ligadas = [], []
    for quadro, minhas in zip(quadros, por_quadro):
        if not minhas:
            continue
        novos, ligadas = arvore(quadro, minhas, rede_do_quadro(quadro, linhas, tolerancia), tolerancia)
        trechos += [dict(t, quadro=quadro["id"]) for t in novos]
        ja_ligadas += ligadas
    return {"trechos": trechos, "ja_ligadas": ja_ligadas, "avisos": []}


def resumo(trechos):
    """{'teto': (quantidade, metros), 'piso': (quantidade, metros)}."""
    saida = {}
    for t in trechos:
        n, m = saida.get(t["instalacao"], (0, 0.0))
        saida[t["instalacao"]] = (n + 1, m + t["comprimento"] / 1000.0)
    return saida

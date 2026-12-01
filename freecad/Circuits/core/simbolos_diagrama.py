"""Símbolos gráficos dos diagramas (unifilar, multifilar, transferência) e marcas dos condutores, sem FreeCAD.

Seguem a série ABNT de símbolos gráficos para diagramas (NBR 12519, elementos e
qualificativos; NBR 12520, condutores; NBR 12523, equipamentos de manobra e
dispositivos de proteção), que é a adoção da IEC 617, hoje IEC 60617; as marcas
dos condutores são as mesmas da planta (NBR 5444):

- **contato** (``contato``): o contato móvel é um traço inclinado que sai do terminal
  de entrada em direção ao contato fixo; o qualificativo no contato fixo diz a função:
  ``×`` disjuntor, ``o`` interruptor (interruptor-seccionador), ``|`` seccionador e
  meia-lua contator;
- **dispositivo DR** (``interruptor_dr``): contato de interruptor com o sensor de
  corrente diferencial residual (o toroide, um círculo que a linha atravessa) ligado ao
  contato por uma ligação mecânica tracejada;
- **DPS** (``dps``): retângulo com a seta para baixo, entre a linha e a terra;
- **terra** (``terra``): três traços horizontais decrescentes;
- **medidor de energia** (``medidor``): retângulo com ``kWh`` (instrumento integrador);
- **condutores** (``marcas_condutores``): um traço oblíquo por condutor cruzando a linha;
  fase, traço simples; neutro, traço com bolinha na ponta; retorno, traço com
  bandeirinha; terra de proteção (PE), traço com uma barra perpendicular na ponta.

Toda forma é um dicionário com ``linhas`` [(x1, y1, x2, y2)], ``arcos`` [(cx, cy, raio,
ângulo inicial, ângulo final), graus, anti-horário], ``circulos`` [(cx, cy, raio)] e
``textos`` {nome: (x, y)}; as medidas são múltiplos de ``h`` (a altura do texto).
"""
import math

INCLINACAO_CONTATO = 30.0  # graus entre o contato aberto e a linha
QUALIFICATIVO = 0.15  # meio tamanho do ×, raio do o, em comprimentos do contato
DISJUNTOR, INTERRUPTOR, SECCIONADOR, CONTATOR = "disjuntor", "interruptor", "seccionador", "contator"
FUNCOES = (DISJUNTOR, INTERRUPTOR, SECCIONADOR, CONTATOR)

RAIO_TOROIDE = 0.28  # sensor do DR, em h
AFASTAMENTO_TOROIDE = 0.55  # do contato fixo ao centro do toroide, em h
ALTURA_LIGACAO = 0.75  # ligação mecânica do DR, acima da linha, em h

INCLINACAO_MARCA = 60.0  # graus do traço do condutor com a linha
ORDEM_CONDUTORES = ("F", "N", "R", "T")
NOMES = {"F": "fase", "N": "neutro", "R": "retorno", "T": "terra de proteção (PE)"}


def forma():
    return {"linhas": [], "arcos": [], "circulos": [], "textos": {}}


def juntar(*formas):
    """Uma forma com as primitivas de todas (os textos de nomes iguais: vale o último)."""
    saida = forma()
    for f in formas:
        for chave in ("linhas", "arcos", "circulos"):
            saida[chave] += list(f.get(chave, ()))
        saida["textos"].update(f.get("textos", {}))
    return saida


def tracejado(x1, y1, x2, y2, h, traco=0.15, vazio=0.1):
    """Linha tracejada (ligação mecânica)."""
    linhas = []
    comprimento = math.hypot(x2 - x1, y2 - y1)
    if comprimento <= 0:
        return linhas
    ux, uy = (x2 - x1) / comprimento, (y2 - y1) / comprimento
    d = 0.0
    minimo = 1e-3 * h  # o FreeCAD recusa segmento de comprimento quase zero
    while d < comprimento - minimo:
        fim = min(d + traco * h, comprimento)
        if fim - d >= minimo:
            linhas.append((x1 + ux * d, y1 + uy * d, x1 + ux * fim, y1 + uy * fim))
        d = fim + vazio * h
    return linhas


def sem_degenerados(linhas, minimo=1e-6):
    """As linhas com comprimento maior que ``minimo`` (o FreeCAD recusa as de pontos iguais)."""
    return [l for l in linhas if math.hypot(l[2] - l[0], l[3] - l[1]) > minimo]


def retangulo(x1, y1, x2, y2):
    return [(x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)]


# --- contatos ---------------------------------------------------------------------------

def contato(x, y, comprimento, funcao=DISJUNTOR, vertical=False):
    """Contato aberto do terminal (x, y) ao contato fixo, na direção da linha.

    Args:
        comprimento: do terminal de entrada ao contato fixo [mm].
        funcao: ``DISJUNTOR`` (×), ``INTERRUPTOR`` (o), ``SECCIONADOR`` (|) ou ``CONTATOR`` (meia-lua).
        vertical: linha de cima para baixo (o contato fixo fica embaixo); senão, da esquerda para a direita.
    Returns:
        A forma, com ``inicio`` (o terminal) e ``fim`` (onde a linha continua, depois do qualificativo).
    """
    if funcao not in FUNCOES:
        raise ValueError(f"função de contato desconhecida: {funcao}")
    L = float(comprimento)
    q = QUALIFICATIVO * L
    abre = math.tan(math.radians(INCLINACAO_CONTATO)) * L
    f = forma()

    def ponto(ao_longo, ao_lado):  # coordenadas ao longo da linha e para o lado do contato aberto
        return (x + ao_lado, y - ao_longo) if vertical else (x + ao_longo, y + ao_lado)

    (ax, ay), (bx, by) = ponto(0.0, 0.0), ponto(L, abre)
    f["linhas"].append((ax, ay, bx, by))  # contato móvel, aberto
    fx, fy = ponto(L, 0.0)
    continua = L
    if funcao == DISJUNTOR:
        (p1, p2), (p3, p4) = ponto(L - q, -q), ponto(L + q, q)
        (p5, p6), (p7, p8) = ponto(L - q, q), ponto(L + q, -q)
        f["linhas"] += [(p1, p2, p3, p4), (p5, p6, p7, p8)]
    elif funcao == INTERRUPTOR:
        cx, cy = ponto(L + q, 0.0)
        f["circulos"].append((cx, cy, q))
        continua = L + 2 * q
    elif funcao == SECCIONADOR:
        (p1, p2), (p3, p4) = ponto(L, -q), ponto(L, q)
        f["linhas"].append((p1, p2, p3, p4))
    else:  # contator: meia-lua no contato fixo, aberta para o contato móvel
        cx, cy = ponto(L + q, 0.0)
        inicio = 90.0 if not vertical else 0.0
        f["arcos"].append((cx, cy, q, inicio, inicio + 180.0))
        continua = L + q
    f["inicio"] = (ax, ay)
    f["fim"] = ponto(continua, 0.0)
    f["meio"] = ponto(L / 2.0, abre / 2.0)  # meio do contato móvel: onde chega a ligação mecânica
    return f


def disjuntor(x, y, comprimento, vertical=False):
    return contato(x, y, comprimento, DISJUNTOR, vertical)


def interruptor_dr(x, y, h, comprimento=None, vertical=False):
    """Dispositivo DR (interruptor diferencial): contato de interruptor, o toroide que a linha atravessa
    e a ligação mecânica tracejada do toroide ao contato.

    Returns:
        A forma, com ``fim`` depois do toroide e os textos ``dr`` (embaixo do toroide) e
        ``sensibilidade`` (em cima da ligação).
    """
    L = float(comprimento if comprimento is not None else h)
    c = contato(x, y, L, INTERRUPTOR, vertical)
    r = RAIO_TOROIDE * h
    afasta = AFASTAMENTO_TOROIDE * h
    if vertical:
        tx, ty = x, c["fim"][1] - afasta
        lado = ALTURA_LIGACAO * h
        ligacao = tracejado(tx + r, ty, x + lado, ty, h) + tracejado(x + lado, ty, x + lado, c["meio"][1], h) \
            + tracejado(x + lado, c["meio"][1], c["meio"][0], c["meio"][1], h)
        fim = (x, ty - r)
        textos = {"dr": (tx + r + 0.15 * h, ty - 0.15 * h), "sensibilidade": (x + lado + 0.15 * h, ty + 0.2 * h)}
    else:
        tx, ty = c["fim"][0] + afasta, y
        topo = y + ALTURA_LIGACAO * h
        ligacao = tracejado(tx, ty + r, tx, topo, h) + tracejado(tx, topo, c["meio"][0], topo, h) \
            + tracejado(c["meio"][0], topo, c["meio"][0], c["meio"][1], h)
        fim = (tx + r, y)
        textos = {"dr": (tx - 0.3 * h, ty - r - 0.45 * h), "sensibilidade": (c["meio"][0] - 0.2 * h, topo + 0.2 * h)}
    f = juntar(c, {"linhas": ligacao, "circulos": [(tx, ty, r)], "textos": textos})
    # a linha atravessa o toroide
    f["linhas"].append((c["fim"][0], c["fim"][1], fim[0], fim[1]) if not vertical
                       else (c["fim"][0], c["fim"][1], fim[0], fim[1]))
    f["inicio"], f["fim"], f["toroide"] = c["inicio"], fim, (tx, ty, r)
    return f


# --- outros símbolos ---------------------------------------------------------------------

def terra(x, y, h):
    """Símbolo de terra com o topo em (x, y): três traços decrescentes."""
    larguras = (0.8, 0.5, 0.2)
    return {"linhas": [(x - l * h / 2, y - i * 0.15 * h, x + l * h / 2, y - i * 0.15 * h)
                       for i, l in enumerate(larguras)], "arcos": [], "circulos": [], "textos": {}}


def dps(x, y, h):
    """DPS ligado da linha (x, y) para baixo até a terra: retângulo com a seta para baixo."""
    topo, base = y - 0.4 * h, y - 1.6 * h
    meia = 0.3 * h
    seta = 0.18 * h
    linhas = [(x, y, x, topo)] + retangulo(x - meia, topo, x + meia, base)
    linhas += [(x, topo - 0.15 * h, x, base + 0.15 * h),
               (x, base + 0.15 * h, x - seta, base + 0.15 * h + seta * 1.4),
               (x, base + 0.15 * h, x + seta, base + 0.15 * h + seta * 1.4),
               (x, base, x, base - 0.4 * h)]
    f = juntar({"linhas": linhas}, terra(x, base - 0.4 * h, h))
    f["textos"] = {"dados": (x + meia + 0.3 * h, (topo + base) / 2.0)}
    return f


def medidor(x, y, h, largura=1.6):
    """Medidor de energia em série na linha, de x a x + largura·h: retângulo com 'kWh'."""
    meia = 0.5 * h
    fim = x + largura * h
    f = {"linhas": retangulo(x, y - meia, fim, y + meia), "arcos": [], "circulos": [],
         "textos": {"kwh": (x + 0.3 * h, y - 0.17 * h), "titulo": (x - 0.1 * h, y + meia + 0.3 * h)}}
    f["inicio"], f["fim"] = (x, y), (fim, y)
    return f


def gerador(cx, cy, raio):
    """Gerador: círculo com a senoide."""
    meio = raio / 3
    return {"linhas": [], "circulos": [(cx, cy, raio)], "textos": {},
            "arcos": [(cx - meio, cy, meio, 0.0, 180.0), (cx + meio, cy, meio, 180.0, 360.0)]}


# --- condutores (NBR 5444 na planta, os mesmos traços nos diagramas) ------------------------

def ordenar(condutores):
    """Condutores na ordem do desenho: fases, neutro, retornos e terra."""
    return sorted((c for c in condutores if c in ORDEM_CONDUTORES), key=ORDEM_CONDUTORES.index)


def marca_condutor(xc, y, tipo, comprimento, marca=None):
    """Traço oblíquo de um condutor cruzando a linha horizontal em (xc, y), com a marca na ponta de cima.

    Args:
        tipo: 'F' fase, 'N' neutro (bolinha), 'R' retorno (bandeirinha), 'T' terra de proteção (barra).
        comprimento: do traço. marca: tamanho da bolinha, da bandeirinha e da barra (padrão: 1/5 do traço).
    """
    t = float(comprimento)
    m = float(marca if marca is not None else t / 5.0)
    a = math.radians(INCLINACAO_MARCA)
    ux, uy = math.cos(a), math.sin(a)
    x1, y1 = xc - ux * t / 2.0, y - uy * t / 2.0
    x2, y2 = xc + ux * t / 2.0, y + uy * t / 2.0
    f = {"linhas": [(x1, y1, x2, y2)], "arcos": [], "circulos": [], "textos": {}}
    if tipo == "N":
        f["circulos"].append((x2 + ux * m / 2.0, y2 + uy * m / 2.0, m / 2.0))
    elif tipo == "T":
        px, py = -uy, ux
        f["linhas"].append((x2 - px * m, y2 - py * m, x2 + px * m, y2 + py * m))
    elif tipo == "R":
        f["linhas"].append((x2, y2, x2 + m, y2 - m * 0.6))
    return f


def marcas_condutores(x, y, condutores, comprimento, passo=None, marca=None):
    """Um traço por condutor, a partir de x, a cada ``passo`` (padrão: metade do traço), na ordem
    fase, neutro, retorno, terra. Devolve a forma, com ``fim`` (x depois do último traço)."""
    passo = float(passo if passo is not None else comprimento / 2.0)
    f = forma()
    lista = ordenar(condutores)
    for i, tipo in enumerate(lista):
        f = juntar(f, marca_condutor(x + i * passo, y, tipo, comprimento, marca))
    f["fim"] = x + max(0, len(lista) - 1) * passo
    return f


def lista_do_circuito(fases, neutro, terra):
    """['F', 'F', 'N', 'T'] de um circuito com 2 fases, neutro e terra."""
    return ["F"] * max(1, min(3, int(fases))) + (["N"] if neutro else []) + (["T"] if terra else [])


# --- legenda ------------------------------------------------------------------------------

def primitivas(f):
    """A forma nas primitivas da legenda (``core.simbolos``): ('linha', x1, y1, x2, y2), ('circulo', cx, cy, r)
    e ('arco', cx, cy, r, ângulo inicial, ângulo final)."""
    return ([("linha", *l) for l in f.get("linhas", ())] + [("circulo", *c) for c in f.get("circulos", ())]
            + [("arco", *a) for a in f.get("arcos", ())])


def itens_de_legenda(h):
    """Símbolos dos diagramas para a legenda: [(chave, primitivas, descrição)], com o desenho na origem."""
    return [(chave, primitivas(f), descricao) for chave, f, descricao in _simbolos_da_legenda(h)]


def _simbolos_da_legenda(h):
    L = h
    return [
        ("diagrama_disjuntor", disjuntor(0.0, 0.0, L), "Disjuntor (NBR 12523)"),
        ("diagrama_dr", interruptor_dr(0.0, 0.0, h, L), "Dispositivo DR (interruptor diferencial residual)"),
        ("diagrama_contator", contato(0.0, 0.0, L, CONTATOR), "Contator (contato principal)"),
        ("diagrama_dps", dps(0.0, 0.0, h), "Dispositivo de proteção contra surtos (DPS)"),
        ("diagrama_medidor", medidor(0.0, 0.0, h), "Medidor de energia (kWh)"),
        ("diagrama_terra", terra(0.0, 0.0, h), "Terra"),
    ]

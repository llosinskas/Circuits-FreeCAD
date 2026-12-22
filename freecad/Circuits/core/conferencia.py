"""Conferência dos circuitos: quem é de qual circuito e as linhas que ligam os elementos dele, sem FreeCAD.

Cada circuito vira uma árvore (algoritmo de Prim, a menor soma de comprimentos) que parte do quadro e passa
por todos os elementos dele, em arcos (para duas linhas pelo mesmo caminho não se cobrirem), com uma cor por
circuito e um anel em volta de cada elemento. Os elementos sem circuito ganham só o anel vermelho. As linhas
são só para conferir a planta: não são eletroduto nem fiação.

Um elemento é um dicionário com ``id``, ``nome``, ``x``, ``y``, ``raio`` (do anel), ``pavimento``, ``tipo``
('ponto', 'interruptor' ou 'quadro', o quadro alimentado por um circuito), ``circuito``, ``quadro``,
``comando`` e ``potencia`` (VA ou None). Um quadro tem ``id``, ``nome``, ``x``, ``y``, ``raio``, ``pavimento``
e ``refs`` (os nomes pelos quais os pontos o citam). Medidas em mm.
"""
import math

from freecad.Circuits.core.identificacao import letras_do_comando, ordenar_circuitos

# Cores bem diferentes entre si; o vermelho fica só para os elementos sem circuito.
CORES = (
    (0.10, 0.35, 0.85),  # azul
    (0.93, 0.45, 0.00),  # laranja
    (0.00, 0.55, 0.25),  # verde
    (0.55, 0.15, 0.75),  # roxo
    (0.00, 0.62, 0.72),  # ciano
    (0.85, 0.10, 0.60),  # magenta
    (0.48, 0.30, 0.12),  # marrom
    (0.45, 0.60, 0.00),  # verde-oliva
    (0.05, 0.10, 0.45),  # azul-marinho
    (0.78, 0.60, 0.00),  # ocre
    (0.35, 0.35, 0.38),  # cinza
    (0.35, 0.75, 0.45),  # verde-claro
)
TRACOS = ("Solid", "Dashed", "Dotted")  # depois de usar todas as cores, elas voltam com outro traço
COR_SEM_CIRCUITO = (0.90, 0.00, 0.00)
SEM_CIRCUITO = "sem circuito"

FLECHAS = (0.08, -0.08, 0.12, -0.12, 0.16, -0.16)  # flecha do arco / comprimento, por circuito
LARGURA_LETRA = 0.6  # largura média de uma letra / altura do texto
MAXIMO_DE_NOMES = 8  # nomes listados numa pendência


# --- quem é de qual circuito ----------------------------------------------------------------

def _mais_perto(elemento, candidatos):
    """O candidato mais perto do elemento, primeiro entre os do mesmo pavimento; None sem candidatos."""
    return min(candidatos, default=None, key=lambda c: (
        c["pavimento"] != elemento["pavimento"], math.dist((c["x"], c["y"]), (elemento["x"], elemento["y"]))))


def _circuito_do_interruptor(elemento, circuitos):
    """Circuito do interruptor, que não informa o quadro: o da luz que ele comanda, senão o de mesmo número
    com o elemento mais perto; None se nenhum circuito tem esse número."""
    do_numero = [(m, chave) for chave, membros in circuitos.items() if chave[1] == elemento["circuito"].strip()
                 for m in membros]
    letras = set(letras_do_comando(elemento["comando"]))
    comandados = [(m, chave) for m, chave in do_numero if letras.intersection(letras_do_comando(m["comando"]))]
    escolhido = _mais_perto(elemento, [dict(m, chave=chave) for m, chave in comandados or do_numero])
    return escolhido["chave"] if escolhido else None


def agrupar(elementos, quadros):
    """Junta os elementos por quadro e circuito.

    O quadro de um ponto é o informado nele (por uma das ``refs``); sem quadro informado, o mais perto, como
    na rede de eletrodutos. O interruptor acompanha a luz que ele comanda.

    Returns:
        (circuitos, sem circuito, sem quadro): circuitos [{'chave': (quadro, número), 'quadro', 'numero',
        'origem' (o quadro na planta, ou None), 'membros'}] em ordem; os elementos sem circuito; e os pontos
        sem quadro informado num projeto com mais de um quadro.
    """
    circuitos, sem_circuito, sem_quadro, interruptores = {}, [], [], []

    def guardar(elemento, nome_quadro):
        circuitos.setdefault((nome_quadro, elemento["circuito"].strip()), []).append(elemento)

    def pelo_mais_perto(elemento):
        candidatos = [q for q in quadros if q["id"] != elemento["id"]]  # um quadro não alimenta a si mesmo
        quadro = _mais_perto(elemento, candidatos)
        guardar(elemento, quadro["nome"] if quadro else "")
        return len(candidatos) > 1

    for elemento in elementos:
        referencia = elemento["quadro"].strip()
        if not elemento["circuito"].strip():
            sem_circuito.append(elemento)
        elif referencia:
            guardar(elemento, next((q["nome"] for q in quadros if referencia in q["refs"]), referencia))
        elif elemento["tipo"] == "interruptor":
            interruptores.append(elemento)
        elif pelo_mais_perto(elemento):
            sem_quadro.append(elemento)
    for elemento in interruptores:  # depois das luzes, que dizem de que quadro é o circuito
        chave = _circuito_do_interruptor(elemento, circuitos)
        if chave is not None:
            circuitos[chave].append(elemento)
        else:
            pelo_mais_perto(elemento)

    ordem_quadros = [q["nome"] for q in quadros] + sorted({q for q, _ in circuitos})
    ordem_numeros = ordenar_circuitos(numero for _, numero in circuitos)
    chaves = sorted(circuitos, key=lambda c: (ordem_quadros.index(c[0]), ordem_numeros.index(c[1])))
    return [{"chave": c, "quadro": c[0], "numero": c[1], "membros": circuitos[c],
             "origem": next((q for q in quadros if q["nome"] == c[0]), None)} for c in chaves], sem_circuito, sem_quadro


# --- linhas -----------------------------------------------------------------------------------

def arvore(pontos):
    """Menor árvore que liga os pontos [(x, y)] a partir do primeiro: [(de, para)] pelos índices."""
    ligados, faltam, trechos = [0], list(range(1, len(pontos))), []
    while faltam:
        de, para = min(((i, j) for i in ligados for j in faltam), key=lambda t: math.dist(pontos[t[0]], pontos[t[1]]))
        trechos.append((de, para))
        ligados.append(para)
        faltam.remove(para)
    return trechos


def arco(p, raio_p, q, raio_q, flecha):
    """Arco de ``p`` a ``q`` cortado na borda dos anéis: (início, meio, fim), ou None se os anéis se tocam.

    Args:
        flecha: altura do arco dividida pela distância; positiva, à esquerda de quem vai de ``p`` a ``q``.
    """
    distancia = math.dist(p, q)
    if distancia <= raio_p + raio_q:
        return None
    altura = abs(flecha) * distancia
    raio = (distancia ** 2 / 4 + altura ** 2) / (2 * altura)
    metade = math.asin(min(1.0, distancia / (2 * raio)))
    inicio = -metade + 2 * math.asin(raio_p / (2 * raio))
    fim = metade - 2 * math.asin(raio_q / (2 * raio))
    ux, uy = (q[0] - p[0]) / distancia, (q[1] - p[1]) / distancia
    lado = 1 if flecha > 0 else -1

    def ponto(angulo):  # ângulo a partir do topo do arco
        ao_longo = distancia / 2 + raio * math.sin(angulo)
        fora = lado * (altura - raio * (1 - math.cos(angulo)))
        return (p[0] + ux * ao_longo - uy * fora, p[1] + uy * ao_longo + ux * fora)

    return ponto(inicio), ponto((inicio + fim) / 2), ponto(fim)


def amostras(arco, quantidade):
    """Pontos ao longo do arco (início, meio, fim), pela parábola que passa pelos três."""
    a, m, b = arco
    pontos = []
    for i in range(quantidade):
        t = i / (quantidade - 1)
        pesos = ((1 - t) * (1 - 2 * t), 4 * t * (1 - t), t * (2 * t - 1))
        pontos.append(tuple(sum(p * v[k] for p, v in zip(pesos, (a, m, b))) for k in (0, 1)))
    return pontos


# --- textos -------------------------------------------------------------------------------------

def caixa_do_texto(x, y, texto, altura):
    """(x1, y1, x2, y2) do texto centrado em (x, y)."""
    largura = len(texto) * altura * LARGURA_LETRA
    return (x - largura / 2, y - altura / 2, x + largura / 2, y + altura / 2)


def sobrepoem(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _posicao_do_texto(texto, altura, arcos, membros, ocupadas, linhas):
    """Centro do texto: ao lado do meio de uma das linhas (a mais comprida livre) ou junto de um dos elementos.

    Args:
        ocupadas: caixas dos símbolos e dos textos já postos.
        linhas: pontos das linhas de todos os circuitos do pavimento.
    """
    metade = len(texto) * altura * LARGURA_LETRA / 2
    candidatos = []
    for _, (x, y), _ in sorted(arcos, key=lambda a: -math.dist(a[0], a[2])):
        candidatos += [(x, y + altura), (x, y - altura), (x + metade + altura, y), (x - metade - altura, y)]
    for m in membros:
        folga = m["raio"] + altura
        candidatos += [(m["x"], m["y"] - folga), (m["x"], m["y"] + folga),
                       (m["x"] + folga + metade, m["y"]), (m["x"] - folga - metade, m["y"])]

    def custo(centro):  # em cima de um símbolo ou de outro texto é pior que em cima de uma linha
        x1, y1, x2, y2 = caixa = caixa_do_texto(*centro, texto, altura)
        return (sum(sobrepoem(caixa, ocupada) for ocupada in ocupadas),
                sum(x1 < x < x2 and y1 < y < y2 for x, y in linhas))

    return min(candidatos, key=custo)


def _texto_do_circuito(circuito, membros, pavimento, com_quadro):
    pontos = [m for m in membros if m["tipo"] == "ponto"]
    partes = [circuito["quadro"]] if com_quadro and circuito["quadro"] else []
    partes.append(f"C{circuito['numero']}")
    partes.append(_contagem(len(pontos), "ponto") if pontos else _contagem(len(membros), "elemento"))
    potencia = sum(m["potencia"] or 0.0 for m in membros)
    if potencia:
        partes.append(f"{potencia:.0f} VA")
    origem = circuito["origem"]
    if origem and origem["pavimento"] and origem["pavimento"] != pavimento:
        partes.append(f"quadro no pavimento {origem['pavimento']}")
    return " · ".join(partes)


# --- desenho --------------------------------------------------------------------------------------

def tracar(circuitos, sem_circuito, chaves=None, pavimentos=None, altura_texto=140.0):
    """Linhas, anéis e textos de cada circuito em cada pavimento.

    Args:
        circuitos, sem_circuito: de ``agrupar``. A cor vem da posição do circuito na lista inteira, para não
            mudar quando só alguns são mostrados.
        chaves: mostrar só estes circuitos (aí os elementos sem circuito não saem); None, todos.
        pavimentos: mostrar só estes pavimentos (nomes); None, todos.
    Returns:
        [{'chave' ((quadro, número), ou None nos sem circuito), 'pavimento', 'cor', 'traco', 'arcos':
        [(início, meio, fim)], 'aneis': [(x, y, raio)], 'textos': [(x, y, texto)] centrados, 'membros'}].
    """
    com_quadro = len({c["quadro"] for c in circuitos}) > 1
    itens, ocupadas, linhas = [], {}, {}
    todos = [m for c in circuitos for m in c["membros"]] + list(sem_circuito) + \
        [c["origem"] for c in circuitos if c["origem"]]
    for m in todos:  # os textos não caem em cima dos símbolos
        lado = m["raio"] * 0.7
        ocupadas.setdefault(m["pavimento"], []).append((m["x"] - lado, m["y"] - lado, m["x"] + lado, m["y"] + lado))

    def escrever(texto, arcos, membros, pavimento):
        x, y = _posicao_do_texto(texto, altura_texto, arcos, membros, ocupadas[pavimento], linhas.get(pavimento, ()))
        ocupadas[pavimento].append(caixa_do_texto(x, y, texto, altura_texto))
        return (x, y, texto)

    def por_pavimento(membros):
        grupos = {}
        for m in membros:
            if pavimentos is None or m["pavimento"] in pavimentos:
                grupos.setdefault(m["pavimento"], []).append(m)
        return grupos.items()

    for i, circuito in enumerate(circuitos):
        if chaves is not None and circuito["chave"] not in chaves:
            continue
        origem = circuito["origem"]
        for pavimento, membros in por_pavimento(circuito["membros"]):
            nos = ([origem] if origem and origem["pavimento"] in (pavimento, "") else []) + membros
            arcos = [arco((a["x"], a["y"]), a["raio"], (b["x"], b["y"]), b["raio"], FLECHAS[i % len(FLECHAS)])
                     for a, b in ((nos[de], nos[para]) for de, para in arvore([(n["x"], n["y"]) for n in nos]))]
            arcos = [a for a in arcos if a is not None]
            for a in arcos:
                passos = max(2, min(200, int(2 * math.dist(a[0], a[2]) / altura_texto) + 1))
                linhas.setdefault(pavimento, []).extend(amostras(a, passos))
            itens.append({
                "chave": circuito["chave"], "pavimento": pavimento, "cor": CORES[i % len(CORES)],
                "traco": TRACOS[(i // len(CORES)) % len(TRACOS)], "arcos": arcos,
                "aneis": [(m["x"], m["y"], m["raio"]) for m in membros], "membros": membros,
                "textos": [_texto_do_circuito(circuito, membros, pavimento, com_quadro)],
            })
    for item in itens:  # com todas as linhas traçadas, cada texto acha um lugar livre
        item["textos"] = [escrever(texto, item["arcos"], item["membros"], item["pavimento"]) for texto in item["textos"]]
    if chaves is None:
        for pavimento, membros in por_pavimento(sem_circuito):
            itens.append({
                "chave": None, "pavimento": pavimento, "cor": COR_SEM_CIRCUITO, "traco": TRACOS[0], "arcos": [],
                "aneis": [(m["x"], m["y"], m["raio"]) for m in membros], "membros": membros,
                "textos": [escrever(SEM_CIRCUITO, [], [m], pavimento) for m in membros],
            })
    return itens


# --- pendências -----------------------------------------------------------------------------------

def _contagem(quantidade, nome):
    return f"{quantidade} {nome}{'' if quantidade == 1 else 's'}"


def _lista(nomes):
    nomes = list(nomes)
    texto = ", ".join(nomes[:MAXIMO_DE_NOMES])
    sobra = len(nomes) - MAXIMO_DE_NOMES
    return f"{texto} e mais {sobra}" if sobra > 0 else texto


def _circuitos_em_texto(numeros, singular, plural):
    numeros = ordenar_circuitos(numeros)
    return f"{_lista(f'C{n}' for n in numeros)} {singular if len(numeros) == 1 else plural}"


def pendencias(circuitos, sem_circuito, sem_quadro, quantidade_quadros, da_planilha):
    """O que não fecha na planta, em frases para o usuário.

    Args:
        circuitos, sem_circuito, sem_quadro: de ``agrupar``.
        quantidade_quadros: quadros de distribuição na planta.
        da_planilha: {quadro: números dos circuitos da planilha dele, sem as reservas}. Uma planilha ainda
            vazia não é comparada.
    """
    textos = []
    if sem_circuito:
        textos.append(f"{_contagem(len(sem_circuito), 'elemento')} sem circuito (círculo vermelho): "
                      f"{_lista(e['nome'] for e in sem_circuito)}.")
    if circuitos and not quantidade_quadros:
        textos.append("Nenhum quadro de distribuição na planta: as linhas ligam só os elementos.")
    elif quantidade_quadros:
        for quadro in dict.fromkeys(c["quadro"] for c in circuitos if c["origem"] is None and c["quadro"]):
            textos.append(f"O quadro {quadro}, informado nos elementos, não está na planta.")
    if sem_quadro:
        ligado = "ligado" if len(sem_quadro) == 1 else "ligados"
        textos.append(f"{_contagem(len(sem_quadro), 'elemento')} sem quadro definido, {ligado} ao quadro mais perto: "
                      f"{_lista(e['nome'] for e in sem_quadro)}.")
    for quadro in dict.fromkeys([c["quadro"] for c in circuitos] + list(da_planilha)):
        inicio = f"{quadro}: " if quadro else ""
        do_quadro = [c for c in circuitos if c["quadro"] == quadro]
        so_comando = [c["numero"] for c in do_quadro if all(m["tipo"] == "interruptor" for m in c["membros"])]
        if so_comando:
            textos.append(inicio + _circuitos_em_texto(
                so_comando, "só tem interruptor, sem nenhum ponto de carga.",
                "só têm interruptor, sem nenhum ponto de carga."))
        planilha = {str(n).strip() for n in da_planilha.get(quadro, ())} - {""}
        if not planilha:
            continue
        planta = {c["numero"] for c in do_quadro}
        if planta - planilha - set(so_comando):
            textos.append(inicio + _circuitos_em_texto(
                planta - planilha - set(so_comando),
                "está na planta e não está na planilha de circuitos (clique em Montar circuitos).",
                "estão na planta e não estão na planilha de circuitos (clique em Montar circuitos)."))
        if planilha - planta:
            textos.append(inicio + _circuitos_em_texto(
                planilha - planta, "está na planilha de circuitos e não tem elemento na planta.",
                "estão na planilha de circuitos e não têm elemento na planta."))
    return textos

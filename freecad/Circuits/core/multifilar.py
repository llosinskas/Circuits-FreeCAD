"""Geometria do diagrama multifilar de um quadro, sem FreeCAD.

No multifilar cada condutor é desenhado separado. Os barramentos ficam na
vertical, um ao lado do outro (fases do quadro, neutro e terra), e cada
circuito sai deles para a direita, um embaixo do outro:

    R S T N PE
    │ │ │ │ │
    ●─┼─┼─┼─┼──────/×──────/o─(─)───┌──────────────┐
    │ │ │ ●─┼─────────────/o─(─)───│ C1           │   um polo do disjuntor por
    │ │ │ │ ●───────────────────────│ Iluminação   │   fase (contato com ×, tracejado
    │ │ │ │ │                       └──────────────┘   entre os polos), o DR com um
                                                        contato por fase e no neutro e
                                                        o toroide envolvendo todos, o
                                                        terra direto até a carga

Os símbolos são os da série ABNT (NBR 12523; ``core.simbolos_diagrama``).

A entrada vem de cima, pelo disjuntor geral, com um polo por fase. Cada
circuito termina num retângulo com o número e a descrição; em cima dos
condutores ficam a proteção, o DR, a seção e a potência.

Usa as mesmas regras de leitura do unifilar (``core.unifilar``): fases pelas
colunas ``Fase_R``, ``Fase_S``, ``Fase_T``; neutro e terra pelas colunas ``Neutro``
e ``Terra``. Todas as medidas são múltiplos de ``h`` (a altura do texto).
"""
from freecad.Circuits.core import quadro as regras_quadro
from freecad.Circuits.core import simbolos_diagrama as sd
from freecad.Circuits.core import unifilar

FASES = "RST"
PASSO_BARRA = 0.6  # distância entre barramentos
PASSO_CONDUTOR = 0.8  # distância entre os condutores de um circuito
FOLGA_CIRCUITOS = 2.4  # espaço entre dois circuitos (inclui os textos de cima)
X_PRIMEIRO = 1.5  # primeiro circuito, abaixo do começo dos barramentos
RAIO_POLO = 0.3  # metade do comprimento do contato de cada polo do disjuntor
CONTATO_DR = 0.5  # comprimento do contato do DR em cada condutor
RAIO_TOROIDE = 0.2  # meia largura do toroide do DR, que envolve os condutores
X_DISJUNTOR = 2.5  # à direita do último barramento, até o primeiro terminal do polo
X_DR = 5.2
LARGURA_DR = 0.9
X_FIM = 11.0  # os condutores chegam ao retângulo do circuito
LARGURA_CARGA = 5.0  # largura mínima do retângulo do circuito
MARGEM_CARGA = 0.45  # o retângulo passa os condutores disto em cima e embaixo
ALTURA_MINIMA_CARGA = 1.5  # cabe o número e a descrição
RAIO_LIGACAO = 0.07  # ponto de ligação no barramento
ALTURA_TEXTO = 0.4
LARGURA_LETRA = 0.6  # largura de uma letra, em alturas do texto (para o retângulo caber a descrição)
Y_ENTRADA = 4.2  # a entrada começa acima dos barramentos
Y_GERAL = 2.6  # primeiro terminal dos polos do disjuntor geral
Y_IDR_TOPO = 1.5  # DR geral (IDR) entre o disjuntor geral e os barramentos
Y_IDR_BASE = 0.7


def barramentos(dados):
    """Nomes dos barramentos do quadro, da esquerda para a direita: fases, N e PE."""
    n = int(float(str(dados.get("numero_fases") or 3).replace(",", ".") or 3))
    nomes = list(FASES[:max(1, min(3, n))])
    if unifilar._sim(dados.get("neutro", ""), padrao=True):
        nomes.append("N")
    if unifilar._sim(dados.get("terra", ""), padrao=True):
        nomes.append("PE")
    return nomes


def condutores(circuito, barras):
    """Condutores do circuito, na ordem do desenho: fases, N e PE (só os que existem no quadro)."""
    fases = unifilar.fases_do_circuito(circuito) or "R"
    _, neutro, terra = unifilar.condutores_do_circuito(circuito)
    lista = [f for f in fases if f in barras]
    if neutro and "N" in barras:
        lista.append("N")
    if terra and "PE" in barras:
        lista.append("PE")
    return lista or [barras[0]]


def altura_do_circuito(n_condutores, h):
    """Espaço vertical de um circuito com ``n_condutores``: até a base do retângulo (que tem pelo menos
    ``ALTURA_MINIMA_CARGA``) e a folga até o próximo."""
    ate_a_base = max((n_condutores - 1) * PASSO_CONDUTOR + MARGEM_CARGA, ALTURA_MINIMA_CARGA - MARGEM_CARGA)
    return (ate_a_base + FOLGA_CIRCUITOS - 2 * MARGEM_CARGA) * h


def _polo_horizontal(x, y, h):
    """Polo de disjuntor num condutor horizontal: contato aberto com o × (``core.simbolos_diagrama``)."""
    return sd.disjuntor(x, y, 2 * RAIO_POLO * h)


def _polo_vertical(x, y_topo, h):
    """Polo de disjuntor num condutor vertical (de cima para baixo)."""
    return sd.disjuntor(x, y_topo, 2 * RAIO_POLO * h, vertical=True)


def _toroide_vertical(x, y_cima, y_baixo, raio):
    """Toroide do DR envolvendo condutores horizontais, de y_cima a y_baixo: dois lados e as pontas em arco."""
    return {"linhas": [(x - raio, y_cima, x - raio, y_baixo), (x + raio, y_cima, x + raio, y_baixo)],
            "arcos": [(x, y_cima, raio, 0.0, 180.0), (x, y_baixo, raio, 180.0, 360.0)], "circulos": []}


def _toroide_horizontal(x_esquerda, x_direita, y, raio):
    """Toroide do DR envolvendo condutores verticais, de x_esquerda a x_direita."""
    return {"linhas": [(x_esquerda, y + raio, x_direita, y + raio), (x_esquerda, y - raio, x_direita, y - raio)],
            "arcos": [(x_esquerda, y, raio, 90.0, 270.0), (x_direita, y, raio, -90.0, 90.0)], "circulos": []}


def _tracejado(x1, y1, x2, y2, h, traco=0.15, vazio=0.1):
    """Linha tracejada (ligação mecânica dos polos)."""
    return sd.tracejado(x1, y1, x2, y2, h, traco, vazio)


def _retangulo(x1, y1, x2, y2):
    return [(x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)]


def geometria(dados, circuitos, h):
    """Primitivas do multifilar de um quadro, na vertical.

    Args:
        dados: dados do quadro (``core.planilha.CABECALHO_QUADRO``: ``numero_fases``,
            ``neutro``, ``terra``, ``indentificacao_painel``, ``origem``, ``tensao``,
            ``curva_disjuntor``, ``corrente_nominal_disjuntor``).
        circuitos: dicionários de ``planilhas.ler_circuitos_completos``.
        h: altura do texto [mm].
    Returns:
        ``linhas``, ``arcos``, ``circulos`` (como ``core.unifilar.geometria``),
        ``textos`` [(x, y, texto, altura, ângulo em graus)], ``cargas`` [(x1, y1, x2, y2)]
        (o retângulo de cada circuito), ``largura`` e ``altura``.
    """
    barras = barramentos(dados)
    x_barra = {nome: i * PASSO_BARRA * h for i, nome in enumerate(barras)}
    x_ultima = x_barra[barras[-1]]
    linhas, arcos, circulos, textos, cargas = [], [], [], [], []
    texto = ALTURA_TEXTO * h
    r = RAIO_POLO * h
    x_polo = x_ultima + X_DISJUNTOR * h
    x_dr = x_ultima + X_DR * h
    x_fim = x_ultima + X_FIM * h
    largura_maxima = x_fim + LARGURA_CARGA * h

    # Circuitos, de cima para baixo
    y = -X_PRIMEIRO * h
    for circuito in circuitos:
        lista = condutores(circuito, barras)
        posicoes = {nome: y - i * PASSO_CONDUTOR * h for i, nome in enumerate(lista)}
        fases = [c for c in lista if c in FASES]
        rotulos = unifilar.textos(circuito)
        grupo_dr = regras_quadro.grupo_dr(circuito)
        if grupo_dr:  # o DR do grupo passa por todos os circuitos dele: aparece em cada um, com o nome do grupo
            rotulos.update(dr=grupo_dr, sensibilidade=regras_quadro.sensibilidade_texto(circuito.get("Corrente_DR")))
        tem_dr = bool(rotulos.get("dr"))
        com_dr = fases + (["N"] if "N" in lista else [])
        x_contato_dr = x_dr - LARGURA_DR * h / 2
        meios_polos, meios_dr, fim_dr = [], [], x_contato_dr
        for nome, yc in posicoes.items():
            circulos.append((x_barra[nome], yc, RAIO_LIGACAO * h))
            trechos = [x_barra[nome]]
            if nome in fases:  # polo do disjuntor: contato com ×
                polo = _polo_horizontal(x_polo, yc, h)
                linhas += polo["linhas"]
                meios_polos.append(polo["meio"])
                trechos += [x_polo, polo["fim"][0]]
            if tem_dr and nome in com_dr:  # contato do DR (o); a linha segue pelo toroide
                contato_dr = sd.contato(x_contato_dr, yc, CONTATO_DR * h, sd.INTERRUPTOR)
                linhas += contato_dr["linhas"]
                circulos += contato_dr["circulos"]
                meios_dr.append(contato_dr["meio"])
                fim_dr = contato_dr["fim"][0]
                trechos += [x_contato_dr, fim_dr]
            trechos.append(x_fim)
            for inicio, fim in zip(trechos[::2], trechos[1::2]):
                linhas.append((inicio, yc, fim, yc))
        if len(meios_polos) > 1:  # polos ligados mecanicamente
            linhas += _tracejado(meios_polos[0][0], meios_polos[0][1], meios_polos[-1][0], meios_polos[-1][1], h)
        if tem_dr:
            ys = [posicoes[c] for c in com_dr]
            raio = RAIO_TOROIDE * h
            x_toroide = fim_dr + 0.45 * h
            toroide = _toroide_vertical(x_toroide, max(ys), min(ys), raio)
            linhas += toroide["linhas"]
            arcos += toroide["arcos"]
            topo = max(ys) + raio + 0.3 * h  # ligação mecânica do toroide aos contatos
            linhas += _tracejado(x_toroide, max(ys) + raio, x_toroide, topo, h)
            linhas += _tracejado(x_toroide, topo, meios_dr[0][0], topo, h)
            linhas += _tracejado(meios_dr[0][0], topo, meios_dr[0][0], meios_dr[0][1], h)
            if len(meios_dr) > 1:
                linhas += _tracejado(meios_dr[0][0], meios_dr[0][1], meios_dr[-1][0], meios_dr[-1][1], h)
            textos.append((x_toroide - 0.3 * h, min(ys) - raio - 0.45 * h, rotulos["dr"], texto * 0.7, 0.0))  # embaixo

        # Textos em cima dos condutores
        y_texto = y + 0.55 * h
        if rotulos.get("protecao"):
            textos.append((x_polo - 0.2 * h, y_texto + 0.15 * h, rotulos["protecao"], texto, 0.0))
        if rotulos.get("sensibilidade"):
            textos.append((x_dr - 0.8 * h, y_texto + 0.15 * h, rotulos["sensibilidade"], texto * 0.9, 0.0))
        dados_cabo = " · ".join(rotulos[c] for c in ("secao", "potencia") if rotulos.get(c))
        if dados_cabo:
            textos.append((x_dr + LARGURA_DR * h, y_texto + 0.15 * h, dados_cabo, texto * 0.9, 0.0))

        # Retângulo do circuito, com o número e a descrição
        descricao = rotulos.get("descricao", "")
        largura = max(LARGURA_CARGA * h, (len(descricao) * LARGURA_LETRA + 1.0) * texto)
        topo, base = y + MARGEM_CARGA * h, posicoes[lista[-1]] - MARGEM_CARGA * h
        base = min(base, topo - ALTURA_MINIMA_CARGA * h)  # cabe o número e a descrição
        cargas.append((x_fim, topo, x_fim + largura, base))
        linhas += _retangulo(x_fim, topo, x_fim + largura, base)
        textos.append((x_fim + 0.3 * h, topo - 0.65 * h, rotulos.get("numero", ""), texto * 1.25, 0.0))
        if descricao:
            textos.append((x_fim + 0.3 * h, topo - 1.25 * h, descricao, texto, 0.0))
        largura_maxima = max(largura_maxima, x_fim + largura)
        y = min(base, posicoes[lista[-1]]) - (FOLGA_CIRCUITOS - 2 * MARGEM_CARGA) * h

    # Barramentos e nomes
    y_fim = min(y, -(X_PRIMEIRO + 2.0) * h)
    for nome, x in x_barra.items():
        linhas.append((x, 0.0, x, y_fim))

    # Entrada por cima, com o disjuntor geral nas fases
    fases_quadro = [b for b in barras if b in FASES]
    y0, yg = Y_ENTRADA * h, Y_GERAL * h
    idr = regras_quadro.idr_geral(dados)
    no_idr = [b for b in barras if b != "PE"] if idr else []  # o IDR abraça as fases e o neutro
    topo_idr, base_idr = Y_IDR_TOPO * h, Y_IDR_BASE * h
    meios_gerais, meios_idr = [], []
    contato_idr = (topo_idr - base_idr) * 0.55
    for nome, x in x_barra.items():
        inicio = y0
        if nome in fases_quadro:  # polo do disjuntor geral: contato com ×, de cima para baixo
            polo = _polo_vertical(x, yg, h)
            linhas += polo["linhas"]
            meios_gerais.append(polo["meio"])
            linhas.append((x, y0, x, yg))
            inicio = polo["fim"][1]
        if nome in no_idr:  # contato do IDR (o) em cada fase e no neutro; o PE passa ao lado
            contato = sd.contato(x, topo_idr, contato_idr, sd.INTERRUPTOR, vertical=True)
            linhas += contato["linhas"] + [(x, inicio, x, topo_idr), (x, contato["fim"][1], x, 0.0)]
            circulos += contato["circulos"]
            meios_idr.append(contato["meio"])
        else:
            linhas.append((x, inicio, x, 0.0))
        textos.append((x - 0.12 * h, y0 + 0.25 * h, nome, texto * 0.8, 0.0))
    if idr:
        xs = [x_barra[b] for b in no_idr]
        raio = RAIO_TOROIDE * h * 0.6
        y_toroide = base_idr - 0.05 * h
        toroide = _toroide_horizontal(min(xs), max(xs), y_toroide, raio)
        linhas += toroide["linhas"]
        arcos += toroide["arcos"]
        lado = max(xs) + raio + 0.25 * h  # ligação mecânica do toroide aos contatos, pelo lado
        linhas += _tracejado(max(xs) + raio, y_toroide, lado, y_toroide, h)
        linhas += _tracejado(lado, y_toroide, lado, meios_idr[-1][1], h)
        linhas += _tracejado(lado, meios_idr[-1][1], meios_idr[0][0], meios_idr[0][1], h)
        textos.append((x_ultima + 0.8 * h, (topo_idr + base_idr) / 2 - 0.15 * h,
                       f"IDR {idr['especificacao']}", texto * 0.9, 0.0))
    if len(meios_gerais) > 1:
        linhas += _tracejado(meios_gerais[0][0], meios_gerais[0][1], meios_gerais[-1][0], meios_gerais[-1][1], h)
    curva = str(dados.get("curva_disjuntor", "")).strip()
    corrente = str(dados.get("corrente_nominal_disjuntor", "")).strip()
    if corrente:
        textos.append((x_ultima + 0.8 * h, yg - r - 0.15 * h, f"{curva}{corrente}A", texto, 0.0))
    identificacao = str(dados.get("indentificacao_painel", "")).strip()
    origem = str(dados.get("origem", "")).strip()
    tensao = str(dados.get("tensao", "")).strip()
    titulo = " · ".join(t for t in (f"Multifilar {identificacao}".strip(), f"{tensao} V" if tensao else "") if t)
    textos.append((0.0, y0 + 2.2 * h, titulo, texto * 1.5, 0.0))
    if origem:
        textos.append((0.0, y0 + 1.2 * h, f"de {origem}", texto, 0.0))
    return {"linhas": linhas, "arcos": arcos, "circulos": circulos, "textos": textos, "cargas": cargas,
            "largura": largura_maxima, "altura": y0 + 3.0 * h - y_fim}

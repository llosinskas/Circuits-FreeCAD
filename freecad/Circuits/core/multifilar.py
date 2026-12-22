"""Geometria do diagrama multifilar de um quadro, sem FreeCAD.

No multifilar cada condutor é desenhado separado. Os barramentos ficam na
vertical, um ao lado do outro (fases do quadro, neutro e terra), e os
circuitos saem deles para os dois lados, alternados: o 1º, o 3º, o 5º... para
a esquerda e o 2º, o 4º... para a direita (``lado_do_circuito``), cada lado com
os seus um embaixo do outro. O lado esquerdo é o espelho do direito:

    R S T N PE
    │ │ │ │ │
    ●─┼─┼─┼─┼──────●⌒●────[DR]────┌──────────────┐
    │ │ │ ●─┼──────────────[  ]────│ C1           │   um polo do disjuntor por
    │ │ │ │ ●──────────────────────│ Iluminação   │   fase (tracejado entre os
    │ │ │ │ │                      └──────────────┘   polos), o DR abraçando
                                                       fases e neutro, o terra
                                                       direto até a carga

Os condutores da direita ficam meio passo abaixo dos da esquerda, em linhas só
deles: na mesma altura, o N de um lado e uma fase do outro se sobreporiam entre
os barramentos e pareceriam ligados.

A entrada vem de cima, pelo disjuntor geral, com um polo por fase. Cada
circuito termina num retângulo com o número e a descrição; em cima dos
condutores ficam a proteção, o DR, a seção e a potência.

Usa as mesmas regras de leitura do unifilar (``core.unifilar``): fases pelas
colunas ``Fase_R``, ``Fase_S``, ``Fase_T``; neutro e terra pelas colunas ``Neutro``
e ``Terra``. Todas as medidas são múltiplos de ``h`` (a altura do texto).
"""
import math

from freecad.Circuits.core import quadro as regras_quadro
from freecad.Circuits.core import unifilar

FASES = "RST"
PASSO_BARRA = 0.6  # distância entre barramentos
PASSO_CONDUTOR = 0.8  # distância entre os condutores de um circuito
FOLGA_CIRCUITOS = 2.4  # espaço entre dois circuitos (inclui os textos de cima)
X_PRIMEIRO = 1.5  # primeiro circuito, abaixo do começo dos barramentos
RAIO_POLO = 0.3  # arco de cada polo do disjuntor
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
ESQUERDA, DIREITA = "esquerda", "direita"


def lado_do_circuito(indice):
    """Lado dos barramentos em que sai o circuito de posição ``indice`` (0, 1, 2...): o 1º, o 3º... à
    esquerda e o 2º, o 4º... à direita, como os circuitos ímpares e pares no quadro."""
    return ESQUERDA if indice % 2 == 0 else DIREITA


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
    ``ALTURA_MINIMA_CARGA``) e a folga até o próximo, em passos inteiros de ``PASSO_CONDUTOR``, para os
    condutores de cada lado continuarem nas linhas dele."""
    ate_a_base = max((n_condutores - 1) * PASSO_CONDUTOR + MARGEM_CARGA, ALTURA_MINIMA_CARGA - MARGEM_CARGA)
    passos = math.ceil((ate_a_base + FOLGA_CIRCUITOS - 2 * MARGEM_CARGA) / PASSO_CONDUTOR - 1e-9)
    return passos * PASSO_CONDUTOR * h


def _polo_horizontal(x, y, h):
    """Polo de disjuntor num condutor horizontal: dois terminais e o arco em cima."""
    r = RAIO_POLO * h
    terminal = unifilar.RAIO_TERMINAL * h
    return [(x, y, terminal), (x + 2 * r, y, terminal)], [(x + r, y, r, 0.0, 180.0)]


def _polo_vertical(x, y_topo, h):
    """Polo de disjuntor num condutor vertical: dois terminais e o arco à direita."""
    r = RAIO_POLO * h
    terminal = unifilar.RAIO_TERMINAL * h
    return [(x, y_topo, terminal), (x, y_topo - 2 * r, terminal)], [(x, y_topo - r, r, -90.0, 90.0)]


def _tracejado(x1, y1, x2, y2, h, traco=0.15, vazio=0.1):
    """Linha tracejada (ligação mecânica dos polos)."""
    linhas = []
    comprimento = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    if comprimento <= 0:
        return linhas
    ux, uy = (x2 - x1) / comprimento, (y2 - y1) / comprimento
    d = 0.0
    while d < comprimento:
        fim = min(d + traco * h, comprimento)
        linhas.append((x1 + ux * d, y1 + uy * d, x1 + ux * fim, y1 + uy * fim))
        d = fim + vazio * h
    return linhas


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
        (o retângulo de cada circuito), ``largura`` (x da direita), ``esquerda`` (x da esquerda,
        negativo: os circuitos da esquerda) e ``altura``.
    """
    barras = barramentos(dados)
    x_barra = {nome: i * PASSO_BARRA * h for i, nome in enumerate(barras)}
    x_ultima = x_barra[barras[-1]]
    linhas, arcos, circulos, textos, cargas = [], [], [], [], []
    texto = ALTURA_TEXTO * h
    r = RAIO_POLO * h
    terminal = unifilar.RAIO_TERMINAL * h
    largura_maxima = x_ultima + (X_FIM + LARGURA_CARGA) * h
    esquerda_minima = -(X_FIM + LARGURA_CARGA) * h

    # Circuitos, de cima para baixo, alternados: ímpares (1º, 3º...) à esquerda, pares à direita
    # (os da direita meio passo abaixo, para nenhum condutor ficar na linha de um do outro lado)
    y_lado = {ESQUERDA: -X_PRIMEIRO * h, DIREITA: -(X_PRIMEIRO + PASSO_CONDUTOR / 2) * h}
    for indice, circuito in enumerate(circuitos):
        lado = lado_do_circuito(indice)
        sinal = -1.0 if lado == ESQUERDA else 1.0
        borda = 0.0 if lado == ESQUERDA else x_ultima  # o lado de fora dos barramentos

        def em_x(d):
            """Distância ``d`` para fora dos barramentos -> x do desenho."""
            return borda + sinal * d

        def faixa(d1, d2):
            """Trecho de ``d1`` a ``d2`` para fora -> (x da esquerda, x da direita)."""
            return tuple(sorted((em_x(d1), em_x(d2))))

        y = y_lado[lado]
        if regras_quadro.eh_reserva(circuito) and not unifilar.fases_do_circuito(circuito):
            # reserva sem fase definida: só o espaço, sem condutores nem disjuntor
            topo, base = y + MARGEM_CARGA * h, y + (MARGEM_CARGA - ALTURA_MINIMA_CARGA) * h
            x1, x2 = faixa(X_FIM * h, (X_FIM + LARGURA_CARGA) * h)
            cargas.append((x1, topo, x2, base))
            linhas += _retangulo(x1, topo, x2, base)
            rotulos = unifilar.textos(circuito)
            textos.append((x1 + 0.3 * h, topo - 0.65 * h, rotulos.get("numero", ""), texto * 1.25, 0.0))
            textos.append((x1 + 0.3 * h, topo - 1.25 * h, rotulos.get("descricao", ""), texto, 0.0))
            y_lado[lado] = y - altura_do_circuito(1, h)
            continue
        polo = faixa(X_DISJUNTOR * h, X_DISJUNTOR * h + 2 * r)  # terminais do polo (o da esquerda é a base)
        x_polo = polo[0]
        x_dr = em_x(X_DR * h)
        x_fim = em_x(X_FIM * h)
        lista = condutores(circuito, barras)
        posicoes = {nome: y - i * PASSO_CONDUTOR * h for i, nome in enumerate(lista)}
        fases = [c for c in lista if c in FASES]
        rotulos = unifilar.textos(circuito)
        grupo_dr = regras_quadro.grupo_dr(circuito)
        if grupo_dr:  # o DR do grupo passa por todos os circuitos dele: aparece em cada um, com o nome do grupo
            rotulos.update(dr=grupo_dr, sensibilidade=regras_quadro.sensibilidade_texto(circuito.get("Corrente_DR")))
        tem_dr = bool(rotulos.get("dr"))
        com_dr = fases + (["N"] if "N" in lista else [])
        for nome, yc in posicoes.items():
            circulos.append((x_barra[nome], yc, RAIO_LIGACAO * h))
            cortes = []  # (início, fim) dos trechos interrompidos, em x
            if nome in fases:  # polo do disjuntor
                c, a = _polo_horizontal(x_polo, yc, h)
                circulos += c
                arcos += a
                cortes.append((x_polo - terminal, x_polo + 2 * r + terminal))
            if tem_dr and nome in com_dr:  # o DR interrompe a linha
                cortes.append((x_dr - LARGURA_DR * h / 2, x_dr + LARGURA_DR * h / 2))
            pontos = sorted([x_barra[nome], x_fim] + [x for corte in cortes for x in corte])
            for inicio, fim in zip(pontos[::2], pontos[1::2]):
                linhas.append((inicio, yc, fim, yc))
        if len(fases) > 1:  # polos ligados mecanicamente
            ys = [posicoes[f] for f in fases]
            linhas += _tracejado(x_polo + r, ys[0] + r, x_polo + r, ys[-1] + r, h)
        if tem_dr:
            ys = [posicoes[c] for c in com_dr]
            linhas += _retangulo(x_dr - LARGURA_DR * h / 2, max(ys) + 0.3 * h, x_dr + LARGURA_DR * h / 2,
                                 min(ys) - 0.3 * h)
            textos.append((x_dr - 0.3 * h, (max(ys) + min(ys)) / 2 - 0.15 * h, rotulos["dr"], texto * 0.7, 0.0))

        # Textos em cima dos condutores (escritos da esquerda para a direita nos dois lados)
        y_texto = y + 0.55 * h
        if rotulos.get("protecao"):
            textos.append((x_polo - 0.2 * h, y_texto + 0.15 * h, rotulos["protecao"], texto, 0.0))
        if rotulos.get("sensibilidade"):
            textos.append((x_dr - 0.8 * h, y_texto + 0.15 * h, rotulos["sensibilidade"], texto * 0.9, 0.0))
        dados_cabo = " · ".join(rotulos[c] for c in ("secao", "potencia") if rotulos.get(c))
        if dados_cabo:  # entre o DR e o retângulo
            x_cabo = x_dr + LARGURA_DR * h if lado == DIREITA else x_fim + 0.3 * h
            textos.append((x_cabo, y_texto + 0.15 * h, dados_cabo, texto * 0.9, 0.0))

        # Retângulo do circuito, com o número e a descrição
        descricao = rotulos.get("descricao", "")
        largura = max(LARGURA_CARGA * h, (len(descricao) * LARGURA_LETRA + 1.0) * texto)
        topo, base = y + MARGEM_CARGA * h, posicoes[lista[-1]] - MARGEM_CARGA * h
        base = min(base, topo - ALTURA_MINIMA_CARGA * h)  # cabe o número e a descrição
        x1, x2 = faixa(X_FIM * h, X_FIM * h + largura)
        cargas.append((x1, topo, x2, base))
        linhas += _retangulo(x1, topo, x2, base)
        textos.append((x1 + 0.3 * h, topo - 0.65 * h, rotulos.get("numero", ""), texto * 1.25, 0.0))
        if descricao:
            textos.append((x1 + 0.3 * h, topo - 1.25 * h, descricao, texto, 0.0))
        largura_maxima = max(largura_maxima, x2)
        esquerda_minima = min(esquerda_minima, x1)
        y_lado[lado] = y - altura_do_circuito(len(lista), h)
    y = min(y_lado.values())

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
    for nome, x in x_barra.items():
        inicio = y0
        if nome in fases_quadro:
            c, a = _polo_vertical(x, yg, h)
            circulos += c
            arcos += a
            linhas.append((x, y0, x, yg + terminal))
            inicio = yg - 2 * r - terminal
        if nome in no_idr:
            linhas += [(x, inicio, x, topo_idr), (x, base_idr, x, 0.0)]
        else:
            linhas.append((x, inicio, x, 0.0))
        textos.append((x - 0.12 * h, y0 + 0.25 * h, nome, texto * 0.8, 0.0))
    if idr:
        xs = [x_barra[b] for b in no_idr]
        linhas += _retangulo(min(xs) - 0.3 * h, topo_idr, max(xs) + 0.2 * h, base_idr)  # o PE passa ao lado
        textos.append((x_ultima + 0.8 * h, (topo_idr + base_idr) / 2 - 0.15 * h,
                       f"IDR {idr['especificacao']}", texto * 0.9, 0.0))
    if len(fases_quadro) > 1:
        xs = [x_barra[f] for f in fases_quadro]
        linhas += _tracejado(xs[0] + r, yg - r, xs[-1] + r, yg - r, h)
    protecao = unifilar.texto_disjuntor_geral(dados)
    if protecao:
        textos.append((x_ultima + 0.8 * h, yg - r - 0.15 * h, protecao, texto, 0.0))
    identificacao = str(dados.get("indentificacao_painel", "")).strip()
    origem = str(dados.get("origem", "")).strip()
    tensao = str(dados.get("tensao", "")).strip()
    titulo = " · ".join(t for t in (f"Multifilar {identificacao}".strip(), f"{tensao} V" if tensao else "") if t)
    textos.append((esquerda_minima, y0 + 2.2 * h, titulo, texto * 1.5, 0.0))
    if origem:
        textos.append((esquerda_minima, y0 + 1.2 * h, f"de {origem}", texto, 0.0))
    return {"linhas": linhas, "arcos": arcos, "circulos": circulos, "textos": textos, "cargas": cargas,
            "largura": largura_maxima, "esquerda": esquerda_minima, "altura": y0 + 3.0 * h - y_fim}

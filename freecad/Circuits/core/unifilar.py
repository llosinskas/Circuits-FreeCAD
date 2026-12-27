"""Geometria de um circuito do diagrama unifilar, sem FreeCAD.

Cada circuito sai do barramento (x = 0) para a direita, numa linha horizontal:

    ──●⌒●──[DR]──┼┤││──────►  C1  Tomadas sala
      disjuntor   condutores

- **Disjuntor:** dois terminais (círculos) e o arco por cima, como o geral do
  quadro, com um traço por polo cruzando o arco (um no monopolar, dois no
  bipolar, três no tripolar). Em cima, a proteção (``C16A``); embaixo, as fases (``R``).
- **DR:** retângulo interrompendo a linha, com ``DR`` dentro e a
  sensibilidade em cima (``30mA``).
- **Condutores:** traços sobre a linha na convenção da planta: um traço reto
  por fase, neutro em L invertido (barra para a esquerda no topo) e terra (PE) em T. Em cima, a seção
  (``#2,5``); embaixo, a potência.
- **Seta** na ponta e, depois dela, o número e a descrição do circuito.

**DR por grupo** (coluna ``Grupo_DR``): os circuitos do grupo são desenhados juntos,
na posição do primeiro deles; um ramo sai do barramento, passa pelo DR do grupo e
chega a um sub-barramento vertical, de onde sai cada circuito, sem DR próprio:

    ──[DR]──┬──●⌒●──┼┤││──►  C1
     DR1    └──●⌒●──┼┤││──►  C2

Todas as medidas são múltiplos de ``h`` (a altura do texto do diagrama).
"""
from freecad.Circuits.core import quadro as regras_quadro

# Posições ao longo da linha, em alturas de texto.
X_DISJUNTOR = 1.0  # primeiro terminal
LARGURA_DISJUNTOR = 1.0
RAIO_TERMINAL = 0.08
ALTURA_POLO = 0.36  # traços dos polos sobre o arco do disjuntor (monopolar, bipolar, tripolar)
PASSO_POLO = 0.18
X_DR = 2.8
LARGURA_DR = 1.3
ALTURA_DR = 0.9
X_CONDUTORES = 5.0
ALTURA_TRACO = 0.6  # altura dos traços dos condutores
PASSO_TRACO = 0.5  # distância entre os traços dos condutores
X_FIM_RESERVA = 3.0  # ponta da saída livre do circuito de reserva
COMPRIMENTO = 8.5  # até a ponta da seta
TAMANHO_SETA = 0.35
ALTURA_TEXTO = 0.4  # textos do circuito, em alturas de texto do diagrama


def fases_do_circuito(circuito):
    """Fases ligadas ('R', 'RS', 'RST') pelas colunas Fase_R, Fase_S e Fase_T."""
    return "".join(f for f in "RST" if str(circuito.get(f"Fase_{f}", "")).strip().lower() in ("true", "s", "sim", "1"))


def _sim(valor, padrao=False):
    texto = str(valor).strip().lower()
    if not texto:
        return padrao
    return texto in ("true", "s", "sim", "1", "x")


def secao_texto(cabo):
    """'2.5' -> '#2,5 mm²'; vazio -> ''."""
    texto = str(cabo).strip().replace(".", ",")
    return f"#{texto} mm²" if texto else ""


def potencia_texto(potencia):
    """Potência com unidade: '1200' -> '1200 W'; vazio ou zero -> ''."""
    texto = str(potencia).strip()
    try:
        valor = float(texto.replace(",", "."))
    except ValueError:
        return texto
    return f"{valor:g} W" if valor > 0 else ""


def polos_do_disjuntor(centro, raio, fases, h):
    """Indicação dos polos sobre o arco do disjuntor: um traço por fase, cruzando o topo do arco
    (1 monopolar, 2 bipolar, 3 tripolar), como no disjuntor geral do quadro."""
    n = max(1, min(3, int(fases)))
    passo, meia = PASSO_POLO * h, ALTURA_POLO * h / 2
    return [(centro + (i - (n - 1) / 2) * passo, raio - meia, centro + (i - (n - 1) / 2) * passo, raio + meia)
            for i in range(n)]


def marca_do_condutor(x, t, condutor):
    """Traço de um condutor cruzando a linha em ``x`` (altura ``t``): fase 'F' reto, neutro 'N' em L
    invertido (barra para a esquerda no topo) e terra 'T' em T, como na planta."""
    linhas = [(x, -t / 2, x, t / 2)]
    if condutor == "N":
        linhas.append((x - t / 3, t / 2, x, t / 2))
    elif condutor == "T":
        linhas.append((x - t / 3, t / 2, x + t / 3, t / 2))
    return linhas


def geometria(h, dr=False, fases=1, neutro=True, terra=True):
    """Primitivas do circuito, na origem do barramento.

    Args:
        h: altura do texto do diagrama [mm].
        dr: o circuito tem DR.
        fases: número de fases (1 a 3).
        neutro, terra: o circuito leva esses condutores.
    Returns:
        Dicionário com ``linhas`` [(x1, y1, x2, y2)], ``arcos`` [(cx, cy, raio,
        ângulo inicial, ângulo final) em graus], ``circulos`` [(cx, cy, raio)] e
        ``textos`` {nome: (x, y)}, os pontos de inserção dos textos.
    """
    linhas, arcos, circulos = [], [], []
    a = X_DISJUNTOR * h
    b = (X_DISJUNTOR + LARGURA_DISJUNTOR) * h
    r = RAIO_TERMINAL * h

    # Disjuntor: terminais e arco
    linhas.append((0.0, 0.0, a - r, 0.0))
    circulos += [(a, 0.0, r), (b, 0.0, r)]
    arcos.append(((a + b) / 2, 0.0, (b - a) / 2, 0.0, 180.0))
    linhas += polos_do_disjuntor((a + b) / 2, (b - a) / 2, fases, h)
    x = b + r

    # DR: a linha é interrompida pelo retângulo
    if dr:
        e, d = X_DR * h, (X_DR + LARGURA_DR) * h
        meia = ALTURA_DR * h / 2
        linhas.append((x, 0.0, e, 0.0))
        linhas += [(e, -meia, d, -meia), (e, meia, d, meia), (e, -meia, e, meia), (d, -meia, d, meia)]
        x = d

    fim = COMPRIMENTO * h
    linhas.append((x, 0.0, fim, 0.0))

    # Condutores, um traço a cada PASSO_TRACO, na ordem e com as marcas da planta (core.simbologia.fiacao):
    # fases (traço simples), neutro (L invertido: barra para a esquerda no topo) e terra (T)
    base = X_CONDUTORES * h
    t, passo = ALTURA_TRACO * h, PASSO_TRACO * h
    xc = base
    for marca in ["F"] * max(1, min(3, int(fases))) + (["N"] if neutro else []) + (["T"] if terra else []):
        linhas += marca_do_condutor(xc, t, marca)
        xc += passo

    # Seta
    s = TAMANHO_SETA * h
    linhas += [(fim, 0.0, fim - s, s * 0.6), (fim, 0.0, fim - s, -s * 0.6)]

    meio_disjuntor = (a + b) / 2
    textos = {
        "protecao": (a - 0.2 * h, 0.95 * h),  # acima dos traços dos polos
        "fases": (meio_disjuntor - 0.2 * h, -0.8 * h),
        "dr": ((X_DR + 0.3) * h, -0.2 * h),
        "sensibilidade": (X_DR * h, ALTURA_DR * h / 2 + 0.25 * h),
        "secao": (base - 0.2 * h, 0.75 * h),
        "potencia": (base - 0.2 * h, -0.85 * h),
        "numero": (fim + 0.4 * h, 0.15 * h),
        "descricao": (fim + 0.4 * h, -0.6 * h),
    }
    return {"linhas": linhas, "arcos": arcos, "circulos": circulos, "textos": textos}


def geometria_reserva(h, fases=1):
    """Circuito de reserva, na origem do barramento: só o disjuntor e a saída livre, sem condutores nem
    seta. Mesmo formato de ``geometria``."""
    a, b, r = X_DISJUNTOR * h, (X_DISJUNTOR + LARGURA_DISJUNTOR) * h, RAIO_TERMINAL * h
    meio, fim = (a + b) / 2, X_FIM_RESERVA * h
    return {
        "linhas": [(0.0, 0.0, a - r, 0.0), (b + r, 0.0, fim, 0.0)] + polos_do_disjuntor(meio, (b - a) / 2, fases, h),
        "arcos": [(meio, 0.0, (b - a) / 2, 0.0, 180.0)],
        "circulos": [(a, 0.0, r), (b, 0.0, r)],
        "textos": {"protecao": (a - 0.2 * h, 0.95 * h), "fases": (meio - 0.2 * h, -0.8 * h),
                   "numero": (fim + 0.4 * h, 0.15 * h), "descricao": (fim + 0.4 * h, -0.6 * h)},
    }


def ordem_do_desenho(circuitos):
    """Os circuitos na ordem da planilha, com as reservas no fim."""
    return sorted(circuitos, key=regras_quadro.eh_reserva)


def disjuntor_geral(h, fases):
    """Disjuntor geral, em coordenadas do diagrama do quadro: terminais, arco e um traço por polo
    cruzando o topo do arco, como nos circuitos. Mesmo formato de ``geometria``."""
    y, a, b = Y_ENTRADA_QUADRO * h, X_ENTRADA_GERAL * h, X_SAIDA_GERAL * h
    raio, meio = (b - a) / 2, (a + b) / 2
    n = max(1, min(3, int(fases)))
    polos = [meio + (i - (n - 1) / 2) * PASSO_POLO_GERAL * h for i in range(n)]
    meia = ALTURA_POLO_GERAL * h / 2
    return {"linhas": [(x, y + raio - meia, x, y + raio + meia) for x in polos],
            "arcos": [(meio, y, raio, 0.0, 180.0)], "circulos": [(a, y, h / 10), (b, y, h / 10)], "textos": {}}


def texto_disjuntor_geral(dados):
    """'C63A 6kA'; sem a corrente (nada para calcular), ''."""
    corrente = str(dados.get("corrente_nominal_disjuntor", "")).strip().replace(".", ",")
    if not corrente:
        return ""
    interrupcao = str(dados.get("corrente_curto_circuito", "")).strip().replace(".", ",")
    return f"{str(dados.get('curva_disjuntor', '')).strip()}{corrente}A" + (f" {interrupcao}kA" if interrupcao else "")


def linhas_do_quadro(dados):
    """Textos embaixo da entrada do quadro, só os preenchidos, e os do alimentador
    (``linhas_alimentador``, de ``core.distribuicao.linhas_do_unifilar``)."""
    def valor(chave):
        return str(dados.get(chave, "")).strip()

    linhas = [(f"Material: {valor('material_quadro')}", "material_quadro"),
              (f"Potência instalada: {valor('potencia_instalada').replace('.', ',')} kW", "potencia_instalada"),
              (f"Demanda: {valor('potencia_demanda').replace('.', ',')} kW", "potencia_demanda"),
              (f"Curto-circuito no ponto: {valor('curto_circuito').replace('.', ',')} kA", "curto_circuito"),
              (valor("descricao"), "descricao")]
    return [texto for texto, chave in linhas if valor(chave)] + list(dados.get("linhas_alimentador", ()))


def textos(circuito):
    """Textos de um circuito lido de ``planilhas.ler_circuitos_completos``.

    Returns:
        {nome do ponto de inserção: texto}, só os não vazios.
    """
    disjuntor = str(circuito.get("Disjuntor", "")).strip()
    curva = str(circuito.get("Curva", "")).strip()
    corrente = str(circuito.get("Corrente", "")).strip()
    protecao = f"{curva}{disjuntor}A" if disjuntor else (f"{corrente}A" if corrente else "")
    dr = _sim(circuito.get("DR", "")) and not regras_quadro.grupo_dr(circuito)
    sensibilidade = regras_quadro.sensibilidade_texto(circuito.get("Corrente_DR", ""))
    resultado = {
        "protecao": protecao,
        "fases": fases_do_circuito(circuito),
        "dr": "DR" if dr else "",
        "sensibilidade": sensibilidade if dr else "",
        "secao": secao_texto(circuito.get("Cabo", "")),
        "potencia": potencia_texto(circuito.get("Potencia", "")),
        "numero": f"C{str(circuito.get('N_circuito', '')).strip()}",
        "descricao": str(circuito.get("Destino", "")).strip(),
    }
    return {chave: texto for chave, texto in resultado.items() if texto and texto != "C"}


X_DR_GRUPO = 1.0  # início do DR do grupo
X_SUB_BARRAMENTO = 3.8  # sub-barramento do grupo, de onde saem os circuitos


def blocos(circuitos):
    """Ordem do desenho: circuitos soltos e grupos de DR.

    O grupo fica na posição do primeiro circuito dele, com todos os circuitos do
    grupo em seguida, na ordem da planilha.

    Returns:
        [('circuito', circuito) ou ('grupo', nome, [circuitos])].
    """
    grupos, resultado = {}, []
    for c in circuitos:
        nome = regras_quadro.grupo_dr(c)
        if not nome:
            resultado.append(("circuito", c))
        elif nome in grupos:
            grupos[nome].append(c)
        else:
            grupos[nome] = [c]
            resultado.append(("grupo", nome, grupos[nome]))
    return resultado


def geometria_grupo_dr(h, passo, quantidade):
    """Ramo do DR do grupo, na origem do barramento (y = 0 é o primeiro circuito).

    Args:
        h: altura do texto [mm].
        passo: distância vertical entre os circuitos [mm].
        quantidade: circuitos do grupo.
    Returns:
        Como ``geometria``, mais ``inicio_circuitos``: x [mm] onde começam os
        circuitos do grupo (no sub-barramento), cada um em y = −i·passo.
    """
    e, d = X_DR_GRUPO * h, (X_DR_GRUPO + LARGURA_DR) * h
    meia = ALTURA_DR * h / 2
    sub = X_SUB_BARRAMENTO * h
    linhas = [(0.0, 0.0, e, 0.0),
              (e, -meia, d, -meia), (e, meia, d, meia), (e, -meia, e, meia), (d, -meia, d, meia),
              (d, 0.0, sub, 0.0)]
    if quantidade > 1:
        linhas.append((sub, 0.0, sub, -(quantidade - 1) * passo))
    textos = {
        "dr": ((X_DR_GRUPO + 0.3) * h, -0.2 * h),
        "nome": (e, -meia - 0.75 * h),
        "especificacao": (e - 0.7 * h, -meia - 1.4 * h),  # embaixo do nome: em cima fica o texto do DPS
    }
    circulos = [(sub, -i * passo, RAIO_TERMINAL * h) for i in range(quantidade)] if quantidade > 1 else []
    return {"linhas": linhas, "arcos": [], "circulos": circulos, "textos": textos, "inicio_circuitos": sub}


def textos_grupo_dr(nome, membros):
    """Textos do DR do grupo: 'DR', a especificação ('2P 40 A, 30mA') e o nome do grupo."""
    dr = regras_quadro.dr_do_grupo(membros)
    return {"dr": "DR", "especificacao": dr["especificacao"], "nome": nome}


X_IDR = 15.9  # DR geral (IDR) na entrada: depois do DPS (15) e antes do barramento (18)
LARGURA_IDR = 1.4
ALTURA_IDR = 1.0
X_ENTRADA_GERAL = 10.0  # primeiro terminal do disjuntor geral
X_SAIDA_GERAL = 13.0  # segundo terminal
ALTURA_POLO_GERAL = 0.8  # traços dos polos do disjuntor geral
PASSO_POLO_GERAL = 0.45
X_BARRAMENTO = 18.0


def entrada_com_idr(h, idr):
    """Linha do disjuntor geral ao barramento e, com IDR, o retângulo dele interrompendo a linha.

    Coordenadas do diagrama do quadro (a entrada está em y = ``Y_ENTRADA_QUADRO``·h).

    Args:
        idr: de ``core.quadro.idr_geral`` (ou None, sem IDR).
    Returns:
        {'linhas': [(x1, y1, x2, y2)], 'textos': [(x, y, texto, altura)]}.
    """
    y = Y_ENTRADA_QUADRO * h
    inicio, fim = X_SAIDA_GERAL * h, X_BARRAMENTO * h
    if not idr:
        return {"linhas": [(inicio, y, fim, y)], "textos": []}
    e, d = X_IDR * h, (X_IDR + LARGURA_IDR) * h
    meia = ALTURA_IDR * h / 2
    linhas = [(inicio, y, e, y), (d, y, fim, y),
              (e, y - meia, d, y - meia), (e, y + meia, d, y + meia), (e, y - meia, e, y + meia),
              (d, y - meia, d, y + meia)]
    altura = ALTURA_TEXTO * h
    textos = [(e + 0.25 * h, y - 0.2 * h, "IDR", altura),
              (e - 0.6 * h, y + meia + 0.25 * h, idr["especificacao"], altura)]  # em cima: embaixo fica o DPS
    return {"linhas": linhas, "textos": textos}


def condutores_do_circuito(circuito):
    """(número de fases, neutro, terra) do circuito; sem fase marcada vale 1, e o terra vai sempre."""
    fases = len(fases_do_circuito(circuito)) or 1
    neutro = _sim(circuito.get("Neutro", ""), padrao=fases == 1)
    terra = _sim(circuito.get("Terra", ""), padrao=True)
    return fases, neutro, terra


# --- Gerador e transferência (QTA) -------------------------------------------

MAXIMO_CARGAS_LISTADAS = 8
Y_SAIDA_TRANSFERENCIA = -2.0  # altura da saída do QTA, em alturas de texto
ALTURA_DADOS_QUADRO = 0.7  # textos embaixo da entrada: não chegam ao barramento
Y_ENTRADA_QUADRO = 2.5  # entrada do diagrama do quadro (linha do disjuntor geral), em alturas de texto


def _senoide(cx, cy, raio):
    meio = raio / 3
    return [(cx - meio, cy, meio, 0.0, 180.0), (cx + meio, cy, meio, 180.0, 360.0)]


def _disjuntor(x, y, h):
    """Terminais e arco de um disjuntor de ``x`` a ``x + h``, como o geral do quadro."""
    r = RAIO_TERMINAL * h
    return ([(x, y, r), (x + h, y, r)], [(x + h / 2, y, h / 2, 0.0, 180.0)])


def transferencia(dados, cargas, h, destino=None, saida_ate=None):
    """Diagrama da entrada com gerador: rede e gerador, cada um com disjuntor, chegando
    ao quadro de transferência (QTA) por contatores intertravados (K1 e K2), e a
    saída para as cargas do gerador.

    Args:
        dados: {rótulo: valor} de ``core.functions.Predial.gerador.resumo``.
        cargas: descrições das cargas ligadas ao gerador.
        h: altura do texto do diagrama [mm].
        destino: quadro geral alimentado pelo QTA; com ele, a saída leva o nome do
            quadro em vez da lista de cargas.
        saida_ate: X [mm, neste sistema] onde a saída termina, na entrada do
            diagrama do quadro geral; a linha vai até lá, sem seta.
    Returns:
        Dicionário com ``linhas``, ``arcos`` e ``circulos`` (como ``geometria``),
        ``textos`` [(x, y, texto, altura)] e ``saida`` (x, y) do fim da saída. A
        entrada da rede fica na origem.
    """
    linhas, arcos, circulos, textos = [], [], [], []
    r = RAIO_TERMINAL * h
    texto = ALTURA_TEXTO * h
    y_rede, y_gerador, x_barra = 0.0, -4 * h, 9 * h
    for y in (y_rede, y_gerador):
        linhas.append((0.0, y, 2 * h - r, y))
        terminais, arco = _disjuntor(2 * h, y, h)
        circulos += terminais
        arcos += arco
        linhas += [(x1, y + y1, x2, y + y2) for x1, y1, x2, y2 in polos_do_disjuntor(2.5 * h, h / 2, 3, h)]  # tripolar
        linhas.append((3 * h + r, y, 6 * h, y))
        linhas.append((6 * h, y, 7.1 * h, y + 0.5 * h))  # contato aberto do contator
        linhas.append((7.2 * h, y, x_barra, y))
    # Gerador: círculo com a senoide, ligado à linha do gerador
    raio = 0.9 * h
    circulos.append((-raio, y_gerador, raio))
    arcos += _senoide(-raio, y_gerador, raio)
    # Barra de saída do QTA e intertravamento mecânico (tracejado entre os contatos)
    linhas.append((x_barra, y_rede, x_barra, y_gerador))
    y = y_rede - 0.6 * h
    while y > y_gerador + 0.8 * h:
        linhas.append((6.6 * h, y, 6.6 * h, y - 0.25 * h))
        y -= 0.5 * h
    # Caixa do QTA
    x1, x2, y1, y2 = 5.4 * h, 9.8 * h, 1.3 * h, y_gerador - 0.8 * h
    linhas += [(x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)]
    # Saída: até a entrada do quadro geral, ou para as cargas, com seta
    y_saida = Y_SAIDA_TRANSFERENCIA * h
    ligada = saida_ate is not None and saida_ate > x_barra + 2 * h
    fim = saida_ate if ligada else 15 * h
    linhas.append((x_barra, y_saida, fim, y_saida))
    if not ligada:
        s = TAMANHO_SETA * h
        linhas += [(fim, y_saida, fim - s, y_saida + 0.6 * s), (fim, y_saida, fim - s, y_saida - 0.6 * s)]

    disjuntor = str(dados.get("Disjuntor [A]", "")).strip()
    tensao = str(dados.get("Tensão [V]", "")).strip()
    kva = str(dados.get("Gerador [kVA]", "")).strip()
    kw = str(dados.get("Gerador [kW]", "")).strip()
    textos.append((-4.2 * h, -0.15 * h, f"Rede{f' {tensao} V' if tensao else ''}", texto))
    if disjuntor:
        textos += [(1.8 * h, y_rede + 0.75 * h, f"{disjuntor}A", texto),
                   (1.8 * h, y_gerador + 0.75 * h, f"{disjuntor}A", texto),
                   (5.5 * h, y1 + 0.3 * h, f"QTA {disjuntor} A", texto * 1.25)]
    else:
        textos.append((5.5 * h, y1 + 0.3 * h, "QTA", texto * 1.25))
    textos += [(7.3 * h, y_rede + 0.35 * h, "K1", texto), (7.3 * h, y_gerador + 0.35 * h, "K2", texto),
               (5.6 * h, y2 + 0.3 * h, "K1 e K2 intertravados", texto * 0.8)]
    if kva:
        textos.append((-2 * raio, y_gerador - raio - 0.7 * h, f"GMG {kva} kVA", texto * 1.25))
    if kw or tensao:
        detalhe = " · ".join(t for t in (f"{kw} kW" if kw else "", f"{tensao} V" if tensao else "") if t)
        textos.append((-2 * raio, y_gerador - raio - 1.4 * h, detalhe, texto))
    cabos = [(f"Fases: {dados['Cabos por fase']}" if dados.get("Cabos por fase") else ""),
             " · ".join(f"{nome}: {dados[chave]}" for nome, chave in (("N", "Neutro"), ("PE", "Proteção (PE)"))
                        if dados.get(chave)),
             str(dados.get("Cabo", "")).strip()]
    for indice, linha in enumerate(t for t in cabos if t):
        textos.append((2 * h, y2 - (0.8 + 0.6 * indice) * h, linha, texto))
    if destino:
        textos.append((x_barra + 0.8 * h, y_saida + 0.3 * h, f"Alimenta {destino}", texto * 1.25))
        return {"linhas": linhas, "arcos": arcos, "circulos": circulos, "textos": textos, "saida": (fim, y_saida)}
    textos.append((fim + 0.4 * h, y_saida + 0.15 * h, "Cargas do gerador", texto * 1.25))
    cargas = [str(c) for c in cargas if str(c).strip()]
    listadas = cargas[:MAXIMO_CARGAS_LISTADAS]
    if len(cargas) > len(listadas):
        listadas.append(f"e mais {len(cargas) - len(listadas)}")
    for indice, descricao in enumerate(listadas):
        textos.append((fim + 0.4 * h, y_saida - (0.6 + 0.55 * indice) * h, descricao, texto))
    return {"linhas": linhas, "arcos": arcos, "circulos": circulos, "textos": textos, "saida": (fim, y_saida)}


# --- Legenda do diagrama -------------------------------------------------------

# (chave, descrição), na ordem da legenda: proteção, quadro, condutores, circuito e transferência.
LEGENDA = (
    ("disjuntor_1", "Disjuntor termomagnético monopolar"),
    ("disjuntor_2", "Disjuntor termomagnético bipolar"),
    ("disjuntor_3", "Disjuntor termomagnético tripolar"),
    ("dr", "Interruptor diferencial residual (DR) do circuito"),
    ("dr_grupo", "DR de um grupo de circuitos, com o sub-barramento"),
    ("idr", "Interruptor DR geral do quadro (IDR)"),
    ("dps", "Dispositivo de proteção contra surtos (DPS), ligado à terra"),
    ("barramento", "Barramento de fases do quadro, de onde saem os circuitos"),
    ("barras", "Barras de neutro (N) e de terra (PE) do quadro"),
    ("fase", "Condutor fase: traço simples"),
    ("neutro", "Condutor neutro: traço em L invertido"),
    ("terra", "Condutor de proteção (PE): traço em T"),
    ("circuito", "Circuito terminal: a seta vai para a carga"),
    ("reserva", "Circuito de reserva: espaço no quadro, sem carga"),
    ("gerador", "Grupo motor-gerador (GMG)"),
    ("contator", "Contato do contator (K1 rede, K2 gerador)"),
    ("intertravamento", "Intertravamento entre K1 e K2 (tracejado)"),
    ("qta", "Quadro de transferência automática (QTA)"),
)
CHAVES_LEGENDA = tuple(chave for chave, _ in LEGENDA)
TITULO_LEGENDA = "LEGENDA DO DIAGRAMA UNIFILAR"
# Circuito de exemplo da "leitura de um circuito", com o significado de cada texto.
EXEMPLO_LEGENDA = {"protecao": "C16A", "fases": "R", "dr": "DR", "sensibilidade": "30mA", "secao": "#2,5 mm²",
                   "potencia": "1200 W", "numero": "C1", "descricao": "Tomadas sala"}
LEITURA_DO_EXEMPLO = (
    "C16A: curva (B, C ou D) e corrente nominal do disjuntor",
    "R: fase(s) ligada(s) (R, S, T)",
    "30mA: sensibilidade do DR",
    "#2,5 mm²: seção dos condutores",
    "1200 W: potência do circuito",
    "C1 Tomadas sala: número e destino do circuito",
)
X_DESCRICAO_LEGENDA = 4.0  # início das descrições, em alturas de texto
ALTURA_TEXTO_LEGENDA = 0.5
ALTURA_TITULO_LEGENDA = 0.8
FOLGA_LEGENDA = 0.6  # entre as linhas da legenda, em alturas de texto
MARGEM_LEGENDA = 0.8  # do quadro em volta ao conteúdo


def itens_usados(quadros, gerador=False):
    """Chaves de ``LEGENDA`` usadas nos diagramas, na ordem da legenda.

    Args:
        quadros: [(dados do quadro, circuitos completos)] de cada diagrama desenhado.
        gerador: há o diagrama da transferência rede/gerador.
    """
    usados = set()
    for dados, circuitos in quadros:
        usados.update(("barramento", "fase"))
        try:
            fases_geral = int(float(str(dados.get("numero_fases", "") or 3).replace(",", ".")))
        except ValueError:
            fases_geral = 3
        usados.add(f"disjuntor_{max(1, min(3, fases_geral))}")
        if regras_quadro.verdadeiro(dados.get("neutro", "")):
            usados.update(("neutro", "barras"))
        if regras_quadro.verdadeiro(dados.get("terra", "")):
            usados.update(("terra", "barras"))
        if regras_quadro.idr_geral(dados):
            usados.add("idr")
        if regras_quadro.verdadeiro(dados.get("DPS", "")):
            usados.add("dps")
        for circuito in circuitos:
            if regras_quadro.eh_reserva(circuito):
                usados.update((f"disjuntor_{condutores_do_circuito(circuito)[0]}", "reserva"))
                continue
            fases, neutro, terra = condutores_do_circuito(circuito)
            usados.update((f"disjuntor_{fases}", "circuito"))
            usados.update(chave for chave, sim in (("neutro", neutro), ("terra", terra)) if sim)
            if regras_quadro.grupo_dr(circuito):
                usados.add("dr_grupo")
            elif textos(circuito).get("dr"):
                usados.add("dr")
    if gerador:
        usados.update(("disjuntor_3", "gerador", "contator", "intertravamento", "qta"))
    return [chave for chave in CHAVES_LEGENDA if chave in usados]


def _retangulo(x1, y1, x2, y2):
    return [(x1, y1, x2, y1), (x2, y1, x2, y2), (x2, y2, x1, y2), (x1, y2, x1, y1)]


def simbolo_da_legenda(chave, h):
    """Desenho de um item da legenda, com a ponta esquerda em x = 0 e a linha do diagrama em y = 0.

    Returns:
        {'linhas', 'arcos', 'circulos', 'textos': [(x, y, texto, altura)]}, como ``transferencia``.
    """
    linhas, arcos, circulos, rotulos = [], [], [], []
    r = RAIO_TERMINAL * h
    pequeno = ALTURA_TEXTO * h * 0.8
    if chave.startswith("disjuntor_"):
        terminais, arco = _disjuntor(0.6 * h, 0.0, h)
        circulos += terminais
        arcos += arco
        linhas += [(0.0, 0.0, 0.6 * h - r, 0.0), (1.6 * h + r, 0.0, 2.2 * h, 0.0)]
        linhas += polos_do_disjuntor(1.1 * h, h / 2, int(chave[-1]), h)
    elif chave in ("dr", "idr", "dr_grupo"):
        largura, altura = (LARGURA_IDR, ALTURA_IDR) if chave == "idr" else (LARGURA_DR, ALTURA_DR)
        e, d, meia = 0.4 * h, (0.4 + largura) * h, altura * h / 2
        linhas += [(0.0, 0.0, e, 0.0)] + _retangulo(e, -meia, d, meia)
        rotulos.append((e + 0.25 * h, -0.2 * h, "IDR" if chave == "idr" else "DR", ALTURA_TEXTO * h))
        if chave == "dr_grupo":  # sub-barramento com dois circuitos saindo dele
            sub = d + 0.6 * h
            linhas += [(d, 0.0, sub, 0.0), (sub, 0.0, sub, -h)]
            for y in (0.0, -h):
                circulos.append((sub, y, r))
                linhas.append((sub, y, sub + 0.8 * h, y))
        else:
            linhas.append((d, 0.0, d + 0.5 * h, 0.0))
    elif chave == "dps":  # o do quadro (``services.unifilar.desenhar_dps``) reduzido, pendurado na linha
        s, cx = 0.35, 1.1 * h
        linhas.append((0.0, 0.0, 2.2 * h, 0.0))
        for x1, y1, x2, y2 in ((0, 0, 0, -0.5), (-1, -0.5, 1, -0.5), (-1, -0.5, -1, -4), (1, -0.5, 1, -4),
                               (-1, -4, 1, -4), (-0.5, -1, 0.5, -1), (-0.5, -1, 0, -2), (0.5, -1, 0, -2),
                               (0, -4, 0, -4.5), (-0.5, -4.5, 0.5, -4.5), (-0.25, -4.75, 0.25, -4.75),
                               (-0.125, -5, 0.125, -5)):
            linhas.append((cx + x1 * s * h, y1 * s * h, cx + x2 * s * h, y2 * s * h))
    elif chave == "barramento":
        linhas += [(0.4 * h, 0.6 * h, 0.4 * h, -0.6 * h), (0.4 * h, 0.4 * h, 2.2 * h, 0.4 * h),
                   (0.4 * h, -0.4 * h, 2.2 * h, -0.4 * h)]
    elif chave == "barras":
        for y, nome in ((0.3 * h, "N"), (-0.3 * h, "PE")):
            linhas.append((0.0, y, 1.6 * h, y))
            rotulos.append((1.8 * h, y - 0.15 * h, nome, pequeno))
    elif chave in ("fase", "neutro", "terra"):
        linhas.append((0.0, 0.0, 2.2 * h, 0.0))
        linhas += marca_do_condutor(1.1 * h, ALTURA_TRACO * h, {"fase": "F", "neutro": "N", "terra": "T"}[chave])
    elif chave == "circuito":
        s = TAMANHO_SETA * h
        linhas += [(0.0, 0.0, 2.2 * h, 0.0), (2.2 * h, 0.0, 2.2 * h - s, 0.6 * s), (2.2 * h, 0.0, 2.2 * h - s, -0.6 * s)]
    elif chave == "reserva":  # saída livre: sem condutores nem seta
        linhas.append((0.0, 0.0, 1.0 * h, 0.0))
        rotulos.append((1.2 * h, -0.15 * h, "Reserva", pequeno))
    elif chave == "gerador":
        raio = 0.5 * h
        circulos.append((raio, 0.0, raio))
        arcos += _senoide(raio, 0.0, raio)
        linhas.append((2 * raio, 0.0, 2.2 * h, 0.0))
    elif chave == "contator":
        linhas += [(0.0, 0.0, 0.6 * h, 0.0), (0.6 * h, 0.0, 1.7 * h, 0.5 * h), (1.8 * h, 0.0, 2.2 * h, 0.0)]
    elif chave == "intertravamento":
        y = 0.5 * h
        while y > -0.5 * h:
            linhas.append((1.1 * h, y, 1.1 * h, y - 0.25 * h))
            y -= 0.5 * h
    elif chave == "qta":
        linhas += _retangulo(0.0, -0.5 * h, 2.2 * h, 0.5 * h)
        rotulos.append((0.45 * h, -0.2 * h, "QTA", ALTURA_TEXTO * h))
    else:
        raise KeyError(f"Item da legenda desconhecido: {chave}")
    return {"linhas": linhas, "arcos": arcos, "circulos": circulos, "textos": rotulos}


def _faixa_vertical(forma):
    """(y mínimo, y máximo) das linhas, arcos (com o raio inteiro) e círculos."""
    ys = [y for x1, y1, x2, y2 in forma["linhas"] for y in (y1, y2)]
    ys += [y for cx, cy, raio, *_ in forma["arcos"] + forma["circulos"] for y in (cy - raio, cy + raio)]
    return (min(ys), max(ys)) if ys else (0.0, 0.0)


def legenda(chaves, h, exemplo=True):
    """Desenho da legenda do unifilar: título, um símbolo e uma descrição por item e, com ``exemplo``
    e algum circuito, a leitura de um circuito (o desenho com os textos e o significado de cada um),
    dentro de um retângulo.

    Coordenadas com o canto de cima à esquerda do retângulo na origem (y para baixo é negativo).

    Args:
        chaves: itens de ``LEGENDA`` (``itens_usados``).
        h: altura do texto do diagrama [mm].
    Returns:
        {'linhas', 'arcos', 'circulos', 'textos': [(x, y, texto, altura)], 'largura', 'altura'}.
    """
    linhas, arcos, circulos, rotulos = [], [], [], []
    texto = ALTURA_TEXTO_LEGENDA * h
    margem = MARGEM_LEGENDA * h
    descricoes = dict(LEGENDA)
    y = -margem - ALTURA_TITULO_LEGENDA * h
    rotulos.append((margem, y, TITULO_LEGENDA, ALTURA_TITULO_LEGENDA * h))
    largura = margem + len(TITULO_LEGENDA) * 0.6 * ALTURA_TITULO_LEGENDA * h
    y -= FOLGA_LEGENDA * h
    for chave in chaves:
        forma = simbolo_da_legenda(chave, h)
        baixo, cima = _faixa_vertical(forma)
        cima, baixo = max(cima, texto / 2), min(baixo, -texto / 2)
        linha = y - cima  # a linha do diagrama do item
        linhas += [(margem + x1, linha + y1, margem + x2, linha + y2) for x1, y1, x2, y2 in forma["linhas"]]
        arcos += [(margem + cx, linha + cy, raio, a, b) for cx, cy, raio, a, b in forma["arcos"]]
        circulos += [(margem + cx, linha + cy, raio) for cx, cy, raio in forma["circulos"]]
        rotulos += [(margem + x, linha + yt, t, alt) for x, yt, t, alt in forma["textos"]]
        x_texto = margem + X_DESCRICAO_LEGENDA * h
        rotulos.append((x_texto, linha - texto / 2, descricoes[chave], texto))
        largura = max(largura, x_texto + len(descricoes[chave]) * 0.6 * texto)
        y = linha + baixo - FOLGA_LEGENDA * h
    if exemplo and "circuito" in chaves:
        y -= 0.4 * h
        rotulos.append((margem, y - texto, "Leitura de um circuito", texto * 1.2))
        y -= texto * 1.2 + 1.8 * h
        forma = geometria(h, dr=True, fases=1, neutro=True, terra=True)
        linhas += [(margem + x1, y + y1, margem + x2, y + y2) for x1, y1, x2, y2 in forma["linhas"]]
        arcos += [(margem + cx, y + cy, raio, a, b) for cx, cy, raio, a, b in forma["arcos"]]
        circulos += [(margem + cx, y + cy, raio) for cx, cy, raio in forma["circulos"]]
        for chave, valor in EXEMPLO_LEGENDA.items():
            x, yt = forma["textos"][chave]
            rotulos.append((margem + x, y + yt, valor, ALTURA_TEXTO * h * (1.25 if chave == "numero" else 1.0)))
        largura = max(largura, margem + (COMPRIMENTO + 0.4) * h + len(EXEMPLO_LEGENDA["descricao"]) * 0.6 * ALTURA_TEXTO * h)
        y -= 1.6 * h
        for frase in LEITURA_DO_EXEMPLO:
            rotulos.append((margem, y - texto, frase, texto))
            largura = max(largura, margem + len(frase) * 0.6 * texto)
            y -= texto * 1.6
    largura += margem
    altura = -y + margem
    linhas += _retangulo(0.0, 0.0, largura, -altura)
    return {"linhas": linhas, "arcos": arcos, "circulos": circulos, "textos": rotulos,
            "largura": largura, "altura": altura}

"""Geometria de um circuito do diagrama unifilar, sem FreeCAD.

Os símbolos são os da série ABNT de símbolos gráficos para diagramas (NBR 12523 para
manobra e proteção; ``core.simbolos_diagrama``), e os condutores têm os mesmos traços
da planta (NBR 5444). Cada circuito sai do barramento (x = 0) para a direita, numa
linha horizontal:

    ───/×───/o─(○)───/ /o /┬──────►  C1  Tomadas sala
     disjuntor   DR     condutores

- **Disjuntor:** contato aberto com o ``×`` no contato fixo. Em cima, a proteção
  (``C16A``); embaixo, as fases (``R``).
- **DR:** contato de interruptor (``o``) e o toroide que a linha atravessa, ligados
  por tracejado; embaixo, ``DR``; em cima, a sensibilidade (``30mA``).
- **Condutores:** um traço oblíquo por condutor, na ordem fase, neutro (bolinha) e
  terra de proteção (barra). Em cima, a seção (``#2,5``); embaixo, a potência.
- **Seta** na ponta e, depois dela, o número e a descrição do circuito.

**DR por grupo** (coluna ``Grupo_DR``): os circuitos do grupo são desenhados juntos,
na posição do primeiro deles; um ramo sai do barramento, passa pelo DR do grupo e
chega a um sub-barramento vertical, de onde sai cada circuito, sem DR próprio:

    ──/o─(○)──┬──/×──/ /o /┬──►  C1
      DR1     └──/×──/ /o /┬──►  C2

Todas as medidas são múltiplos de ``h`` (a altura do texto do diagrama).
"""
from freecad.Circuits.core import quadro as regras_quadro
from freecad.Circuits.core import simbolos_diagrama as sd

# Posições ao longo da linha, em alturas de texto.
X_DISJUNTOR = 1.0  # terminal do disjuntor
LARGURA_DISJUNTOR = 1.0  # do terminal ao contato fixo
RAIO_TERMINAL = 0.08  # pontos de ligação no barramento e no sub-barramento
X_DR = 2.6
LARGURA_DR = 0.8  # contato do DR (o toroide vem depois)
ALTURA_DR = 0.9  # espaço do DR acima e abaixo da linha (textos)
X_CONDUTORES = 5.2
ALTURA_TRACO = 0.7  # comprimento dos traços dos condutores
PASSO_TRACO = 0.45  # distância entre os traços dos condutores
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
    a = X_DISJUNTOR * h
    disjuntor = sd.disjuntor(a, 0.0, LARGURA_DISJUNTOR * h)
    partes = [{"linhas": [(0.0, 0.0, a, 0.0)]}, disjuntor]
    x = disjuntor["fim"][0]

    textos_dr = {"dr": ((X_DR + 0.3) * h, -0.9 * h), "sensibilidade": (X_DR * h, ALTURA_DR * h)}
    if dr:  # contato de interruptor e o toroide; a linha continua depois dele
        e = X_DR * h
        simbolo = sd.interruptor_dr(e, 0.0, h, LARGURA_DR * h)
        partes += [{"linhas": [(x, 0.0, e, 0.0)]}, simbolo]
        textos_dr = simbolo["textos"]
        x = simbolo["fim"][0]

    fim = COMPRIMENTO * h
    partes.append({"linhas": [(x, 0.0, fim, 0.0)]})

    # Condutores: um traço oblíquo por condutor (fase, neutro, terra), como na planta
    base = X_CONDUTORES * h
    partes.append(sd.marcas_condutores(base, 0.0, sd.lista_do_circuito(fases, neutro, terra),
                                       ALTURA_TRACO * h, PASSO_TRACO * h))

    # Seta
    s = TAMANHO_SETA * h
    partes.append({"linhas": [(fim, 0.0, fim - s, s * 0.6), (fim, 0.0, fim - s, -s * 0.6)]})
    forma = sd.juntar(*partes)

    textos = {
        "protecao": (a - 0.1 * h, 0.85 * h),
        "fases": (a + 0.3 * h, -0.8 * h),
        "dr": textos_dr["dr"],
        "sensibilidade": textos_dr["sensibilidade"],
        "secao": (base - 0.2 * h, 0.75 * h),
        "potencia": (base - 0.2 * h, -0.85 * h),
        "numero": (fim + 0.4 * h, 0.15 * h),
        "descricao": (fim + 0.4 * h, -0.6 * h),
    }
    return {"linhas": forma["linhas"], "arcos": forma["arcos"], "circulos": forma["circulos"], "textos": textos}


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
    e = X_DR_GRUPO * h
    sub = X_SUB_BARRAMENTO * h
    simbolo = sd.interruptor_dr(e, 0.0, h, LARGURA_DR * h)
    linhas = [(0.0, 0.0, e, 0.0), (simbolo["fim"][0], 0.0, sub, 0.0)]
    if quantidade > 1:
        linhas.append((sub, 0.0, sub, -(quantidade - 1) * passo))
    textos = {
        "dr": simbolo["textos"]["dr"],
        "nome": (e, -1.5 * h),
        "especificacao": (e - 0.7 * h, -2.15 * h),  # embaixo do nome: em cima fica o texto do DPS
    }
    circulos = [(sub, -i * passo, RAIO_TERMINAL * h) for i in range(quantidade)] if quantidade > 1 else []
    return {"linhas": linhas + simbolo["linhas"], "arcos": simbolo["arcos"], "circulos": circulos + simbolo["circulos"],
            "textos": textos, "inicio_circuitos": sub}


def textos_grupo_dr(nome, membros):
    """Textos do DR do grupo: 'DR', a especificação ('2P 40 A, 30mA') e o nome do grupo."""
    dr = regras_quadro.dr_do_grupo(membros)
    return {"dr": "DR", "especificacao": dr["especificacao"], "nome": nome}


X_IDR = 15.6  # DR geral (IDR) na entrada: depois do DPS (15) e antes do barramento (18)
LARGURA_IDR = 0.8  # contato do IDR (o toroide vem depois)
ALTURA_IDR = 1.0
X_SAIDA_GERAL = 13.0  # segundo terminal do disjuntor geral
X_BARRAMENTO = 18.0


def entrada_com_idr(h, idr):
    """Linha do disjuntor geral ao barramento e, com IDR, o retângulo dele interrompendo a linha.

    Coordenadas do diagrama do quadro (a entrada está em y = ``Y_ENTRADA_QUADRO``·h).

    Args:
        idr: de ``core.quadro.idr_geral`` (ou None, sem IDR).
    Returns:
        {'linhas', 'arcos', 'circulos' (o símbolo do DR, ``core.simbolos_diagrama.interruptor_dr``),
        'textos': [(x, y, texto, altura)]}.
    """
    y = Y_ENTRADA_QUADRO * h
    inicio, fim = X_SAIDA_GERAL * h, X_BARRAMENTO * h
    if not idr:
        return {"linhas": [(inicio, y, fim, y)], "arcos": [], "circulos": [], "textos": []}
    simbolo = sd.interruptor_dr(X_IDR * h, y, h, LARGURA_IDR * h)
    linhas = [(inicio, y, X_IDR * h, y), (simbolo["fim"][0], y, fim, y)] + simbolo["linhas"]
    altura = ALTURA_TEXTO * h
    tx, ty = simbolo["textos"]["dr"]
    sx, sy = simbolo["textos"]["sensibilidade"]
    textos = [(tx - 0.1 * h, ty, "IDR", altura),
              (sx - 0.6 * h, sy, idr["especificacao"], altura)]  # em cima: embaixo fica o DPS
    return {"linhas": linhas, "arcos": simbolo["arcos"], "circulos": simbolo["circulos"], "textos": textos}


def condutores_do_circuito(circuito):
    """(número de fases, neutro, terra) do circuito; sem fase marcada vale 1, e o terra vai sempre."""
    fases = len(fases_do_circuito(circuito)) or 1
    neutro = _sim(circuito.get("Neutro", ""), padrao=fases == 1)
    terra = _sim(circuito.get("Terra", ""), padrao=True)
    return fases, neutro, terra


# --- Gerador e transferência (QTA) -------------------------------------------

MAXIMO_CARGAS_LISTADAS = 8
Y_SAIDA_TRANSFERENCIA = -2.0  # altura da saída do QTA, em alturas de texto
Y_ENTRADA_QUADRO = 2.5  # entrada do diagrama do quadro (linha do disjuntor geral), em alturas de texto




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
        disjuntor = sd.disjuntor(2 * h, y, h)
        contator = sd.contato(6 * h, y, 1.0 * h, sd.CONTATOR)
        linhas += [(0.0, y, 2 * h, y), (disjuntor["fim"][0], y, 6 * h, y), (contator["fim"][0], y, x_barra, y)]
        linhas += disjuntor["linhas"] + contator["linhas"]
        arcos += contator["arcos"]
    # Gerador: círculo com a senoide, ligado à linha do gerador
    raio = 0.9 * h
    simbolo = sd.gerador(-raio, y_gerador, raio)
    circulos += simbolo["circulos"]
    arcos += simbolo["arcos"]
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

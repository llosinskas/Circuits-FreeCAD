"""Detalhes típicos do projeto (detalhamentos): catálogo, desenho 2D cotado de cada um e a tabela.

Cada desenho é um dicionário com ``linhas`` [(x1, y1, x2, y2)], ``tracejadas`` [(x1, y1, x2, y2)],
``circulos`` [(cx, cy, r)] e ``textos`` [(x, y, texto, altura, ângulo)], em mm do modelo, x na horizontal e
y para cima (elevação ou corte). Os textos têm a altura no papel × a escala do detalhe, para saírem do
mesmo tamanho na folha. As medidas vêm do projeto (``dados``); onde ele não diz, valem as usuais.
"""
import math

from freecad.Circuits.core import detalhe_quadro
from freecad.Circuits.core import termotecnica as tel

ALTURA_TEXTO_MM = 2.5  # no papel
ALTURA_COTA_MM = 2.0
PASSO_HACHURA_MM = 3.0  # no papel

# chave -> (título, descrição, escala, referência)
CATALOGO = {
    "alturas_montagem": ("Alturas de montagem dos pontos", "Alturas dos pontos usados no projeto, medidas do piso "
                         "acabado ao centro da caixa", 25, "NBR 5410"),
    "eletroduto_embutido": ("Eletrodutos embutidos", "Eletroduto na laje (teto) e no contrapiso (piso), com o "
                            "cobrimento mínimo", 5, "NBR 5410 6.2.11"),
    "caixa_passagem": ("Caixa de passagem", "Planta e corte da caixa de passagem com os eletrodutos", 5,
                       "NBR 5410 6.2.11.1"),
    "eletrocalha_suporte": ("Eletrocalha suspensa", "Seção da eletrocalha sobre perfilado, presa à laje por "
                            "tirantes", 10, "NBR 5410 6.2.11.4"),
    "quadro_frontal": ("Quadro", "Vista frontal, corte e porta, dados do quadro, relação de circuitos com a posição de "
                       "cada um e notas", detalhe_quadro.ESCALA_PADRAO, "NBR IEC 61439"),
    "aterramento": ("Haste de aterramento", "Haste cravada, caixa de inspeção, conexão e cabo de cobre nu", 20,
                    "NBR 5410 6.4"),
    "bep": ("Barramento de equipotencialização principal", "Ligações ao BEP: aterramento, PE do quadro geral, "
            "tubulações metálicas, SPDA e telecomunicações", 5, "NBR 5410 6.4.2"),
    "spda_captor": ("Captor Franklin", "Captor no mastro sobre a cobertura, com a base e o cabo de captação",
                    25, "NBR 5419-3:2026"),
    "spda_terminal": ("Terminal aéreo", "Terminal aéreo (minicaptor) na platibanda com o cabo de captação", 10,
                      "NBR 5419-3:2026"),
    "spda_descida": ("Descida do SPDA", "Descida pela fachada com fixadores, conector de medição, proteção "
                     "mecânica, caixa de inspeção e anel", 50, "NBR 5419-3:2026"),
    "spda_fixacao": ("Fixação do condutor do SPDA", "Corte e planta de um ponto de fixação, com o parafuso, a bucha, "
                     "a arruela, a vedação ou o isolador", 2, "NBR 5419-3:2026"),
    "spda_emenda": ("Emenda da barra chata", "Emenda entre duas barras chatas de alumínio, em planta e corte", 2,
                    "NBR 5419-3:2026"),
    "spda_conexao": ("Conexões da captação", "Cruzamento e derivação em T dos condutores, com o grampo", 2,
                     "NBR 5419-3:2026"),
    "spda_curva": ("Curvas da barra chata", "Canto da cobertura e passagem da cobertura para a fachada", 5,
                   "NBR 5419-3:2026"),
    "spda_transicao": ("Conector de medição e proteção da descida", "Caixa de inspeção suspensa com o conector de "
                       "medição e o eletroduto até o solo", 10, "NBR 5419-3:2026"),
}
ORDEM = list(CATALOGO)
# detalhes que outros botões já desenham: marca do grupo -> (título, escala)
EXISTENTES = {
    "Detalhes_verticais": ("Subidas e descidas (elevação)", 20),
    "mural_de": ("Mural de medição", 20),
    "esquema_grupo_de": ("Esquema vertical das prumadas", 100),
}


def codigo(numero):
    return f"DT-{numero:02d}"


def _novo():
    return {"linhas": [], "tracejadas": [], "circulos": [], "textos": []}


def _juntar(destino, origem, dx=0.0, dy=0.0):
    destino["linhas"] += [(a + dx, b + dy, c + dx, d + dy) for a, b, c, d in origem["linhas"]]
    destino["tracejadas"] += [(a + dx, b + dy, c + dx, d + dy) for a, b, c, d in origem["tracejadas"]]
    destino["circulos"] += [(a + dx, b + dy, r) for a, b, r in origem["circulos"]]
    destino["textos"] += [(a + dx, b + dy, t, h, ang) for a, b, t, h, ang in origem["textos"]]
    return destino


def _ret(d, x0, y0, x1, y1, tracejado=False):
    destino = d["tracejadas"] if tracejado else d["linhas"]
    destino += [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]


def _texto(d, x, y, texto, escala, altura=ALTURA_TEXTO_MM, angulo=0.0):
    d["textos"].append((x, y, texto, altura * escala, angulo))


def _br(valor, casas=2):
    return f"{valor:.{casas}f}".replace(".", ",")


def _hachura(d, x0, y0, x1, y1, escala, passo=None):
    """Linhas a 45° dentro do retângulo (concreto, terreno)."""
    passo = passo or PASSO_HACHURA_MM * escala
    largura, altura = x1 - x0, y1 - y0
    k = -altura
    while k < largura:
        ax, ay = x0 + max(k, 0.0), y0 + max(-k, 0.0)
        fim = min(largura - k, altura)
        bx, by = ax + (fim - (ay - y0)), y0 + fim
        if bx > x1:
            by -= bx - x1
            bx = x1
        if by > ay:
            d["linhas"].append((ax, ay, bx, by))
        k += passo


def _terreno(d, x0, x1, y, escala, profundidade=None, vazios=()):
    """Linha do terreno com a hachura embaixo, interrompida nos ``vazios`` [(xa, xb)] (caixas enterradas)."""
    profundidade = profundidade or 4 * PASSO_HACHURA_MM * escala
    d["linhas"].append((x0, y, x1, y))
    inicio = x0
    for xa, xb in sorted(vazios) + [(x1, x1)]:
        if xa > inicio:
            _hachura(d, inicio, y - profundidade, min(xa, x1), y, escala)
        inicio = max(inicio, xb)


def _cota_v(d, x, y0, y1, escala, texto=None, lado=-1):
    """Cota vertical em x, de y0 a y1, com as linhas de chamada e o texto girado."""
    t = 1.2 * escala
    d["linhas"] += [(x, y0, x, y1), (x - t, y0, x + t, y0), (x - t, y1, x + t, y1),
                    (x - t, y0 - t, x + t, y0 + t), (x - t, y1 - t, x + t, y1 + t)]
    rotulo = texto if texto is not None else _br(abs(y1 - y0) / 1000.0)
    _texto(d, x + lado * (1.2 + ALTURA_COTA_MM) * escala, (y0 + y1) / 2.0 -
           len(rotulo) * 0.3 * ALTURA_COTA_MM * escala, rotulo, escala, ALTURA_COTA_MM, 90.0)


def _cota_h(d, y, x0, x1, escala, texto=None):
    t = 1.2 * escala
    d["linhas"] += [(x0, y, x1, y), (x0, y - t, x0, y + t), (x1, y - t, x1, y + t),
                    (x0 - t, y - t, x0 + t, y + t), (x1 - t, y - t, x1 + t, y + t)]
    rotulo = texto if texto is not None else f"{abs(x1 - x0):.0f}"
    _texto(d, (x0 + x1) / 2.0 - len(rotulo) * 0.3 * ALTURA_COTA_MM * escala, y + 0.8 * escala, rotulo, escala,
           ALTURA_COTA_MM)


def _chamada(d, x, y, xt, yt, texto, escala):
    """Linha de chamada do ponto (x, y) ao texto em (xt, yt), com um pequeno círculo no ponto."""
    d["linhas"] += [(x, y, xt, yt), (xt, yt, xt + (1 if xt >= x else -1) * 4 * escala, yt)]
    d["circulos"].append((x, y, 0.6 * escala))
    deslocamento = 5 * escala if xt >= x else -(5 * escala + len(texto) * 0.6 * ALTURA_TEXTO_MM * escala)
    _texto(d, xt + deslocamento, yt - 0.5 * ALTURA_TEXTO_MM * escala, texto, escala)


# --- desenhos --------------------------------------------------------------------------------------

def alturas_montagem(dados):
    """Elevação de parede com cada altura de ponto usada (``pontos`` [(legenda, altura mm)]) e o pé-direito."""
    e = CATALOGO["alturas_montagem"][2]
    d = _novo()
    por_altura = {}
    for legenda, altura in dados.get("pontos", []):
        lista = por_altura.setdefault(round(float(altura)), [])
        if legenda not in lista:
            lista.append(legenda)
    alturas = sorted(a for a in por_altura if a >= 0)
    pe_direito = float(dados.get("pe_direito", 2800.0))
    passo = 1100.0
    largura = max(2, len(alturas)) * passo + 600.0
    _terreno(d, 0, largura, 0, e, 150.0)
    d["linhas"].append((0, pe_direito, largura, pe_direito))
    _hachura(d, 0, pe_direito, largura, pe_direito + 150.0, e)
    d["linhas"].append((0, pe_direito + 150.0, largura, pe_direito + 150.0))
    _texto(d, 50.0, -350.0, "PISO ACABADO", e)
    _texto(d, 50.0, pe_direito + 250.0, "LAJE / FORRO", e)
    for i, altura in enumerate(alturas):
        x = 600.0 + i * passo
        _ret(d, x - 40, altura - 60, x + 40, altura + 60)
        _cota_v(d, x - 200, 0, altura, e)
        for j, legenda in enumerate(por_altura[altura]):
            _texto(d, x + 90, altura + 60 - j * 1.5 * ALTURA_TEXTO_MM * e, legenda, e)
    _cota_v(d, largura - 150, 0, pe_direito, e, f"PÉ-DIREITO {_br(pe_direito / 1000.0)}")
    _texto(d, 50.0, -650.0, "Alturas do piso acabado ao centro da caixa, em metros.", e)
    return d


def eletroduto_embutido(dados):
    """Cortes da laje (eletroduto do teto) e do contrapiso (eletroduto do piso)."""
    e = CATALOGO["eletroduto_embutido"][2]
    d = _novo()
    diametro = float(dados.get("diametro_externo", 25.0))
    laje, contrapiso, x = 120.0, 60.0, 0.0
    if dados.get("teto", True):
        _ret(d, 0, 0, 400, laje)
        _hachura(d, 0, 0, 400, laje, e)
        d["circulos"].append((200, 15 + diametro / 2, diametro / 2))
        _chamada(d, 200 + diametro / 2, 15 + diametro / 2, 470, 60, f"Eletroduto {dados.get('rotulo', '')} na laje",
                 e)
        _cota_v(d, -40, 0, 15, e, "15")
        _cota_v(d, -40, 0, laje, e, f"{laje:.0f}")
        _texto(d, 0, -60, "TETO (LAJE)", e)
        x = 900.0
    if dados.get("piso", False):
        _ret(d, x, 0, x + 400, laje)
        _hachura(d, x, 0, x + 400, laje, e)
        _ret(d, x, laje, x + 400, laje + contrapiso)
        d["circulos"].append((x + 200, laje + diametro / 2 + 5, diametro / 2))
        _chamada(d, x + 200 + diametro / 2, laje + diametro / 2 + 5, x + 470, laje + contrapiso + 50,
                 "Eletroduto no contrapiso", e)
        _cota_v(d, x - 40, laje, laje + contrapiso, e, f"{contrapiso:.0f}")
        _texto(d, x, -60, "PISO (CONTRAPISO)", e)
    _texto(d, 0, -130, "Medidas em mm. Cobrimento mínimo de 15 mm de argamassa sobre o eletroduto.", e)
    return d


def caixa_passagem(dados):
    """Planta e corte da caixa de passagem (``dims`` largura, profundidade, altura [mm])."""
    e = CATALOGO["caixa_passagem"][2]
    d = _novo()
    largura, prof, altura = dados.get("dims", (100.0, 100.0, 50.0))
    _ret(d, 0, 0, largura, prof)
    _ret(d, 8, 8, largura - 8, prof - 8)
    for cx, cy in ((12, 12), (largura - 12, 12), (12, prof - 12), (largura - 12, prof - 12)):
        d["circulos"].append((cx, cy, 2.5))
    _cota_h(d, -20, 0, largura, e)
    _cota_v(d, -20, 0, prof, e, f"{prof:.0f}")
    _texto(d, 0, prof + 20, "PLANTA (TAMPA)", e)
    x = largura + 120
    _ret(d, x, 0, x + largura, altura)
    d["linhas"].append((x - 2, altura + 3, x + largura + 2, altura + 3))
    for lado in (x - 60, x + largura):
        d["linhas"] += [(lado, altura / 2 - 12, lado + 60, altura / 2 - 12), (lado, altura / 2 + 12, lado + 60,
                                                                              altura / 2 + 12)]
    _cota_h(d, -20, x, x + largura, e)
    _cota_v(d, x + largura + 80, 0, altura, e, f"{altura:.0f}", lado=1)
    _texto(d, x, altura + 20, "CORTE", e)
    _texto(d, 0, -55, f"Caixa de passagem {largura:.0f} x {prof:.0f} x {altura:.0f} mm com tampa aparafusada.", e)
    return d


def eletrocalha_suporte(dados):
    """Seção da eletrocalha (``largura``, ``aba``, ``altura`` da base ao piso, ``tipo``, ``tampa``) no perfilado."""
    e = CATALOGO["eletrocalha_suporte"][2]
    d = _novo()
    largura, aba = float(dados.get("largura", 200.0)), float(dados.get("aba", 50.0))
    altura, pe_direito = float(dados.get("altura", 2500.0)), float(dados.get("pe_direito", 3000.0))
    vao = max(200.0, min(1500.0, pe_direito - altura - aba))  # do topo da aba à laje, desenhado até 1,5 m
    perfil, sobra = 38.0, 100.0
    y_laje = perfil + aba + vao
    meia = largura / 2 + sobra
    d["linhas"].append((-meia - 100, y_laje, meia + 100, y_laje))
    _hachura(d, -meia - 100, y_laje, meia + 100, y_laje + 120, e)
    _ret(d, -meia, 0, meia, perfil)
    for x in (-meia + 30, meia - 30):
        d["linhas"] += [(x - 4, perfil, x - 4, y_laje), (x + 4, perfil, x + 4, y_laje)]
    d["linhas"] += [(-largura / 2, perfil, largura / 2, perfil), (-largura / 2, perfil, -largura / 2, perfil + aba),
                    (largura / 2, perfil, largura / 2, perfil + aba)]
    if dados.get("tampa"):
        d["linhas"].append((-largura / 2 - 3, perfil + aba + 3, largura / 2 + 3, perfil + aba + 3))
    _cota_h(d, -60, -largura / 2, largura / 2, e)
    _cota_v(d, largura / 2 + 60, perfil, perfil + aba, e, f"{aba:.0f}", lado=1)
    _chamada(d, -meia + 34, y_laje - vao / 2, -meia - 250, y_laje - vao / 3, "Tirante 3/8\"", e)
    _chamada(d, -meia + 20, perfil / 2, -meia - 250, -120, "Perfilado 38 x 38 mm", e)
    _chamada(d, 0, perfil + aba / 2, meia + 250, perfil + aba + 150, str(dados.get("tipo", "Eletrocalha")), e)
    _texto(d, -meia - 100, -250, f"Base da eletrocalha a {_br(altura / 1000.0)} m do piso; suportes a cada 1,5 m "
                                 "e junto às conexões. Medidas em mm.", e)
    return d


def quadro_frontal(dados):
    """Detalhe do quadro (vistas, dados, circuitos e notas): ``core.detalhe_quadro.desenho``."""
    return detalhe_quadro.desenho(dados)


def aterramento(dados):
    """Corte: caixa de inspeção, haste de ``comprimento_haste`` mm, conexão e o cabo do anel a ``profundidade``."""
    e = CATALOGO["aterramento"][2]
    d = _novo()
    haste, caixa = float(dados.get("comprimento_haste", 2400.0)), float(dados.get("caixa", 300.0))
    profundidade = float(dados.get("profundidade", 500.0))
    _terreno(d, -800, 1400, 0, e, 200.0, [(-caixa / 2 - 40, caixa / 2 + 40)])
    _ret(d, -caixa / 2 - 40, -caixa, caixa / 2 + 40, 0)
    _ret(d, -caixa / 2, -caixa + 40, caixa / 2, 0)
    d["linhas"].append((-caixa / 2 - 50, 15, caixa / 2 + 50, 15))
    topo = -caixa + 100
    d["linhas"] += [(-8, topo, -8, topo - haste), (8, topo, 8, topo - haste), (-8, topo - haste, 0, topo - haste - 40),
                    (8, topo - haste, 0, topo - haste - 40)]
    d["circulos"].append((0, topo - 20, 25))
    d["linhas"] += [(25, topo - 20, 150, topo - 20), (150, topo - 20, 150, -profundidade),
                    (150, -profundidade, 1300, -profundidade)]
    _chamada(d, 0, 15, -600, 300, "Tampa de ferro fundido", e)
    _chamada(d, 25, topo - 20, -700, topo - 100, "Conexão (solda exotérmica ou conector)", e)
    _chamada(d, 0, topo - haste / 2, -700, topo - haste / 2, f"Haste cobreada 5/8\" x {_br(haste / 1000.0, 1)} m", e)
    _chamada(d, 900, -profundidade, 900, -profundidade - 400,
             f"Cabo de cobre nu {dados.get('secao', 50)} mm²", e)
    _cota_v(d, caixa / 2 + 150, -caixa, 0, e, f"{caixa:.0f}", lado=1)
    _cota_v(d, 1350, -profundidade, 0, e, f"{profundidade:.0f}", lado=1)
    _cota_v(d, 250, topo - haste, topo, e, f"{haste:.0f}", lado=1)
    _texto(d, -800, topo - haste - 300, f"Caixa de inspeção {caixa:.0f} x {caixa:.0f} mm. Medidas em mm.", e)
    return d


def bep(dados):
    """BEP com as ligações (``ligacoes``) por linhas de chamada."""
    e = CATALOGO["bep"][2]
    d = _novo()
    ligacoes = dados.get("ligacoes") or ["Anel de aterramento", "PE do quadro geral", "Tubulação metálica de água",
                                         "Tubulação de gás", "Descidas do SPDA", "Telecomunicações (DG)"]
    largura = max(300.0, 60.0 * len(ligacoes))
    _ret(d, 0, 0, largura, 40)
    for i, ligacao in enumerate(ligacoes):
        x = 30 + i * (largura - 60) / max(1, len(ligacoes) - 1)
        d["circulos"].append((x, 20, 7))
        acima = i % 2 == 0
        y = 40 if acima else 0
        yt = 140 + 40 * (i // 2) if acima else -100 - 40 * (i // 2)
        d["linhas"].append((x, y, x, yt))
        _texto(d, x + 10, yt + (5 if acima else -20), ligacao, e)
    _texto(d, 0, -60 - 40 * ((len(ligacoes) + 1) // 2) - 40, "BEP em barra de cobre, terminais de compressão, "
                                                              "em caixa com tampa identificada.", e)
    return d


def _chamadas(d, itens, xt, topo, escala, passo=2.2):
    """Chamadas [(x, y, texto)] com os textos numa coluna em ``xt``, de cima para baixo na ordem dos pontos, sem
    um texto sobre o outro. Devolve o y do último texto."""
    y = topo
    for x, yp, texto in sorted(itens, key=lambda i: (-i[1], -i[0])):
        _chamada(d, x, yp, xt, y, texto, escala)
        y -= passo * ALTURA_TEXTO_MM * escala
    return y


def _condutor(dados):
    """(é barra chata, material, seção, modo de fixação, texto do condutor com o código) do SPDA do detalhe."""
    material, secao = str(dados.get("material", "Cobre")), float(dados.get("secao", 35))
    modo = dados.get("fixacao") or tel.PARAFUSO
    if tel.eh_aluminio(material):
        codigo = tel.codigo_da_barra(secao, modo)
        return True, material, secao, modo, f"Barra chata de alumínio {tel.barra(secao)['medida']}, {tel.tel(codigo)}"
    codigo = tel.codigo_do_cabo(material, secao)
    return False, material, secao, modo, f"Condutor de {tel.nome_do_material(material).lower()} {secao:.0f} mm²" + (
        f", {tel.tel(codigo)}" if codigo else "")


def _parafuso(d, x, topo, diametro, comprimento, cabeca, bucha=None):
    """Parafuso vertical com a cabeça em ``topo`` e, se houver, a bucha ``(diâmetro, topo, comprimento)``."""
    _ret(d, x - cabeca / 2, topo, x + cabeca / 2, topo + 0.45 * cabeca)
    raio = diametro / 2
    d["linhas"] += [(x - raio, topo, x - raio, topo - comprimento), (x + raio, topo, x + raio, topo - comprimento),
                    (x - raio, topo - comprimento, x, topo - comprimento - diametro),
                    (x + raio, topo - comprimento, x, topo - comprimento - diametro)]
    if bucha:
        largura, y, altura = bucha
        _ret(d, x - largura / 2, y - altura, x + largura / 2, y)


def spda_fixacao(dados):
    """Corte transversal e planta de um ponto de fixação, pelo modo (``core.termotecnica.FIXACOES``)."""
    e = CATALOGO["spda_fixacao"][2]
    d = _novo()
    chata, material, secao, modo, condutor = _condutor(dados)
    largura, espessura = tel.medidas_da_barra(secao) if chata else (0.0, 0.0)
    cabo = 2.0 * math.sqrt(secao / math.pi) * 1.13  # diâmetro do cabo encordoado
    meio = largura / 2 if chata else cabo / 2
    notas = []

    def secao_do_condutor(x, y):
        if chata:
            _ret(d, x - meio, y, x + meio, y + espessura)
        else:
            d["circulos"].append((x, y + meio, meio))

    if modo == tel.ADERIBASE:
        d["linhas"] += [(-110, 0, 110, 0), (-110, -1.5, 110, -1.5)]  # a telha metálica
        notas.append((-90, 0, "Telha metálica ou superfície lisa"))
    else:
        d["linhas"].append((-110, 0, 110, 0))
        _hachura(d, -110, -55, 110, 0, e, 12.0)
    if modo == tel.PARAFUSO:
        if chata:
            xp, topo = 0.0, espessura
            secao_do_condutor(0, 0)
        else:
            xp, topo = meio + 9.0, 1.0
            secao_do_condutor(0, 0)
            d["linhas"] += [(-meio - 1, 0, -meio - 1, cabo + 1), (-meio - 1, cabo + 1, meio + 1, cabo + 1),
                            (meio + 1, cabo + 1, meio + 1, 1), (meio + 1, 1, xp + 9, 1), (xp + 9, 1, xp + 9, 0)]
            presilha = tel.codigo_da_presilha(material, secao)
            notas.append((-meio - 1, cabo * 0.7, f"Presilha {tel.tel(presilha)}"))
        _ret(d, xp - 7.5, topo, xp + 7.5, topo + 1.2)
        _parafuso(d, xp, topo + 1.2, 4.2, 30.0, 8.0, (6.0, 0.0, 30.0))
        notas += [(xp, topo + 4.5, "Parafuso autoatarraxante inox Ø 4,2 x 32 mm, Tel 5333"),
                  (xp + 7.5, topo + 0.6, "Arruela inox aba larga Ø 5 mm, Tel 5305"),
                  (xp + 3.0, -15.0, "Bucha de nylon Ø 6 mm, Tel 5306"),
                  (xp - 3.0, -1.0, "Furo vedado com PU, Tel 5905 (na cobertura)")]
        alto = max(topo + 6.0, cabo + 1)
    elif modo in (tel.ISOLADOR, tel.ISOLADOR_COLADO):
        base = 0.0
        if modo == tel.ISOLADOR_COLADO:
            base = 3.0
            d["linhas"] += [(-40, 0, -32, base), (32, base, 40, 0)]
            notas.append((36, 1.5, "Adesivo epóxi para superfície porosa, Tel 5904"))
        _ret(d, -30, base, 30, base + 35)
        d["linhas"].append((-30, base + 16, 30, base + 16))
        secao_do_condutor(0, base + 16 - (0 if chata else meio))
        notas.append((-30, base + 28, "Isolador (suporte termoplástico) FIXATEL, Tel 726"))
        if modo == tel.ISOLADOR:
            for x in (-21, 21):
                _parafuso(d, x, base + 35, 4.2, 58.0, 8.0, (6.0, 0.0, 28.0))
            notas += [(21, base + 38, "Parafusos inox fornecidos com o isolador"),
                      (24, -12.0, "Bucha de nylon Ø 6 mm, Tel 5306"),
                      (18, -1.0, "Furos vedados com PU, Tel 5905 (na cobertura)")]
        alto = base + 39.0
    else:
        d["linhas"] += [(-45, 0, -38, 3), (38, 3, 45, 0), (-38, 3, 38, 3), (-30, 3, -24, 40), (30, 3, 24, 40),
                        (-24, 40, 24, 40)]
        xp = meio + 8.0 if not chata else 0.0
        if chata:
            secao_do_condutor(0, 40)
            _ret(d, -meio - 2, 40, meio + 2, 40 + espessura + 1.5)
            topo = 40 + espessura + 1.5
        else:
            secao_do_condutor(0, 40)
            d["linhas"] += [(-meio - 1, 40, -meio - 1, 41 + cabo), (-meio - 1, 41 + cabo, meio + 1, 41 + cabo),
                            (meio + 1, 41 + cabo, meio + 1, 41.5), (meio + 1, 41.5, xp + 9, 41.5)]
            topo = 41.5
        _parafuso(d, xp, topo, 6.35, 15.0, 11.0)
        notas += [(xp, topo + 4.0, "Parafuso Ø 1/4\" da ADERIBASE"),
                  (-meio - 1.5, topo - 1.0, f"Presilha {tel.tel(tel.codigo_da_presilha(material, secao, True))}"),
                  (27, 20, "Suporte colável ADERIBASE em alumínio, Tel 757"),
                  (42, 1.5, "Adesivo PU para superfície lisa, Tel 5907")]
        alto = max(topo + 5.0, 41 + cabo)
    altura_condutor = {tel.PARAFUSO: 0.0, tel.ADERIBASE: 40.0}.get(modo, 16.0)
    notas.append((-meio * 0.8, altura_condutor + (espessura / 2 if chata else cabo / 2), condutor))
    fim = _chamadas(d, notas, 135.0, alto + 8 * e, e)
    _texto(d, -110, alto + 8 * e, "CORTE", e)
    # planta, com a distância até o ponto seguinte (interrompida)
    y0 = min(fim, -60.0) - 55.0 - meio
    _texto(d, -110, y0 + meio + 38.0, "PLANTA", e)
    for x0, x1 in ((-110, 40), (60, 210)):
        d["linhas"] += [(x0, y0 - meio, x1, y0 - meio), (x0, y0 + meio, x1, y0 + meio)]
        d["linhas"].append((x0 if x0 > 0 else x1, y0 - meio - 5, x0 if x0 > 0 else x1, y0 + meio + 5))
    for x in (-60, 160):
        if modo == tel.PARAFUSO and chata:
            d["circulos"] += [(x, y0, 7.5), (x, y0, 4.0)]
        elif modo == tel.PARAFUSO:
            _ret(d, x - 9, y0 - meio - 1, x + 9, y0 + meio + 18)
            d["circulos"].append((x, y0 + meio + 9, 4.0))
        elif modo == tel.ADERIBASE:
            d["circulos"] += [(x, y0, 30.0), (x, y0 + (0 if chata else meio + 8), 5.5)]
        else:
            _ret(d, x - 20, y0 - 30, x + 20, y0 + 30)
            if modo == tel.ISOLADOR:
                d["circulos"] += [(x, y0 - 21, 4.0), (x, y0 + 21, 4.0)]
    _cota_h(d, y0 - 42, -60, 160, e, "máx. 1,0 m (fachada: 1,5 m)")
    _texto(d, -110, y0 - 60, "Superfície limpa e seca. Medidas em mm. Códigos do catálogo Termotécnica "
           f"{tel.EDICAO}.", e)
    return d


def _grampo(d, cx, cy, lado=60.0):
    """Grampo de barras em planta: a chapa e os quatro parafusos."""
    _ret(d, cx - lado / 2, cy - lado / 2, cx + lado / 2, cy + lado / 2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            d["circulos"].append((cx + sx * (lado / 2 - 8), cy + sy * (lado / 2 - 8), 4.5))


def spda_emenda(dados):
    """Emenda entre barras chatas: os dois parafusos na ponta conformada da barra furada, ou o grampo na sem furos."""
    e = CATALOGO["spda_emenda"][2]
    d = _novo()
    dados = dict({"material": "Alumínio", "secao": 70}, **dados)
    if not tel.eh_aluminio(dados["material"]):
        dados.update(material="Alumínio", secao=70)
    _, _, secao, modo, condutor = _condutor(dados)
    largura, t = tel.medidas_da_barra(secao)
    meio, y1 = largura / 2, -90.0
    _texto(d, -150, 50, "CORTE", e)
    _texto(d, -150, y1 + 45, "PLANTA", e)
    if tel.usa_barra_furada(modo, secao):
        d["linhas"] += [(-150, 0, -45, 0), (-150, t, -47, t), (-45, 0, -33, t), (-47, t, -35, 2 * t), (-33, t, 65, t),
                        (-35, 2 * t, 65, 2 * t), (65, t, 65, 2 * t), (-28, 0, 200, 0), (65, t, 200, t), (-28, 0, -28, t)]
        for x in (0, 40):
            d["linhas"] += [(x - 5.5, 0, x - 3.2, t), (x + 5.5, 0, x + 3.2, t), (x - 3.2, 2 * t, x - 3.2, 2 * t + 8),
                            (x + 3.2, 2 * t, x + 3.2, 2 * t + 8), (x - 3.2, 2 * t + 8, x + 3.2, 2 * t + 8)]
            _ret(d, x - 5.5, 2 * t, x + 5.5, 2 * t + 5.5)
            d["circulos"] += [(x, y1, 6.2), (x, y1, 3.2)]
        d["linhas"] += [(-150, y1 - meio, 200, y1 - meio), (-150, y1 + meio, 200, y1 + meio), (65, y1 - meio, 65, y1 + meio),
                        (-47, y1 - meio, -47, y1 + meio), (-35, y1 - meio, -35, y1 + meio)]
        d["tracejadas"].append((-28, y1 - meio, -28, y1 + meio))
        notas = [(45, 2 * t + 4, "2 porcas de alumínio Ø 1/4\", Tel 5313"),
                 (4, 0.5 * t, "2 parafusos de alumínio Ø 1/4\" x 5/8\", Tel 5321"),
                 (-40, 1.4 * t, "Ponta conformada da barra"),
                 (120, 0.5 * t, condutor)]
        _cota_h(d, y1 - meio - 22, 0, 40, e)
    else:
        for y, x0, x1 in ((0, -150, 30), (t, -30, 200)):
            _ret(d, x0, y, x1, y + t)
        for y in (-3.0, 2 * t):
            _ret(d, -30, y, 30, y + 3.0)
        for x in (-22, 22):
            d["linhas"] += [(x - 3.2, -10, x - 3.2, 2 * t + 3), (x + 3.2, -10, x + 3.2, 2 * t + 3)]
            _ret(d, x - 5.5, -8.5, x + 5.5, -3.0)
            _ret(d, x - 5.5, 2 * t + 3, x + 5.5, 2 * t + 6)
        d["linhas"] += [(-150, y1 - meio, -30, y1 - meio), (-150, y1 + meio, -30, y1 + meio),
                        (30, y1 - meio, 200, y1 - meio), (30, y1 + meio, 200, y1 + meio)]
        _grampo(d, 0, y1)
        _cota_h(d, y1 - 52, -30, 30, e)
        notas = [(28, 2 * t + 1.5, "Grampo de alumínio, Tel 723"), (120, 1.5 * t, condutor)]
    notas.append((20, t, "Pasta antióxido no contato, Tel 5906"))
    _chamadas(d, notas, 225.0, 50.0, e)
    _texto(d, -150, y1 - 78, "Use o menor número de emendas; na descida, prefira só o conector de medição. "
           "Medidas em mm.", e)
    return d


def spda_conexao(dados):
    """Cruzamento e derivação em T, em planta, com o grampo de barras ou o multidirecional de cabos."""
    e = CATALOGO["spda_conexao"][2]
    d = _novo()
    chata, material, secao, _, condutor = _condutor(dados)
    meio = tel.medidas_da_barra(secao)[0] / 2 if chata else math.sqrt(secao / math.pi) * 1.13
    lado = 60.0 if chata else 40.0
    for cx, cruz in ((0.0, True), (260.0, False)):
        for sentido in (-1, 1):
            d["linhas"] += [(cx + sentido * lado / 2, y, cx + sentido * 110, y) for y in (-meio, meio)]
            if cruz or sentido < 0:
                d["linhas"] += [(cx + x, sentido * lado / 2, cx + x, sentido * 90) for x in (-meio, meio)]
        d["tracejadas"] += [(cx - lado / 2, y, cx + lado / 2, y) for y in (-meio, meio)]
        d["tracejadas"] += [(cx + x, -lado / 2, cx + x, lado / 2 if cruz else meio) for x in (-meio, meio)]
        if chata:
            _grampo(d, cx, 0.0)
        else:
            _ret(d, cx - lado / 2, -lado / 2, cx + lado / 2, lado / 2)
            d["circulos"] += [(cx, 0.0, 8.0), (cx, 0.0, 4.5)]
        _texto(d, cx - 110, 105, "CRUZAMENTO" if cruz else "DERIVAÇÃO EM T", e)
    grampo = ("Grampo de alumínio para barras chatas, Tel 723" if chata else
              "Grampo multidirecional estanhado, Tel 725")
    notas = [(260 + lado / 2, lado / 4, grampo), (350, -meio, condutor)]
    if chata:
        notas.append((260, 0, "Pasta antióxido no contato, Tel 5906"))
    _chamadas(d, notas, 395.0, 60.0, e)
    _texto(d, -110, -115, "Também na ligação de cada descida ao condutor da borda. Medidas em mm.", e)
    return d


def _arco(d, cx, cy, raio, de, ate, passos=12):
    pontos = [(cx + raio * math.cos(math.radians(de + (ate - de) * i / passos)),
               cy + raio * math.sin(math.radians(de + (ate - de) * i / passos))) for i in range(passos + 1)]
    d["linhas"] += [(*a, *b) for a, b in zip(pontos, pontos[1:])]


def spda_curva(dados):
    """Canto da cobertura (curva horizontal) em planta e a passagem para a fachada em corte."""
    e = CATALOGO["spda_curva"][2]
    d = _novo()
    dados = dict({"material": "Alumínio", "secao": 70}, **dados)
    if not tel.eh_aluminio(dados["material"]):
        dados.update(material="Alumínio", secao=70)
    _, _, secao, modo, condutor = _condutor(dados)
    b = tel.barra(secao)
    furada = tel.usa_barra_furada(modo, secao)
    meio = b["largura"] / 2
    # planta: canto da laje em (0, 0); a barra vem da esquerda e desce, com a curva no meio
    y, x, raio = -60.0, -60.0, 60.0
    d["linhas"] += [(-500, 0, 0, 0), (0, 0, 0, -500)]
    for s in (-meio, meio):
        d["linhas"] += [(-500, y + s, x - raio, y + s), (x + s, y - raio, x + s, -500)]
        _arco(d, x - raio, y - raio, raio + s, 0, 90)
    juntas = [(-240, y, True), (x, -240, False)]
    for jx, jy, deitada in juntas:
        if furada:
            d["circulos"] += [(jx + k * deitada, jy + k * (not deitada), 5.5) for k in (-20, 20)]
            k = 40
            d["linhas"].append((jx + k, jy - meio, jx + k, jy + meio) if deitada else (jx - meio, jy - k, jx + meio, jy - k))
        else:
            _grampo(d, jx, jy)
    for fx, fy in ((-400, y), (x, -400)):
        d["circulos"] += [(fx, fy, 7.5), (fx, fy, 4.0)]
    curva = b["curva_plana" if furada else "curva_plana_lisa"]
    junta = "Emenda: 2 parafusos Tel 5321 e 2 porcas Tel 5313" if furada else "Emenda com grampo de alumínio, Tel 723"
    _chamadas(d, [(x - 0.29 * raio, y - 0.29 * raio, f"Curva horizontal 90° de 300 mm, {tel.tel(curva)}"),
                  (x + meio, -240, junta), (x + meio, -460, condutor)], 60.0, -60.0, e)
    _texto(d, -500, 40, "CANTO DA COBERTURA (PLANTA)", e)
    # corte: a borda da laje em (x0, 0)
    x0, t = 1100.0, b["espessura"]
    d["linhas"] += [(x0 - 450, 0, x0, 0), (x0, 0, x0, -500)]
    _hachura(d, x0 - 450, -120, x0, 0, e)
    _hachura(d, x0 - 100, -500, x0, -120, e)
    d["linhas"] += [(x0 - 450, t, x0 + t, t), (x0 + t, t, x0 + t, -500)]
    for px in (x0 - 170, x0 - 130):
        _ret(d, px - 5.5, t, px + 5.5, t + 6)
    for py in (-170, -130):
        _ret(d, x0 + t, py - 5.5, x0 + t + 6, py + 5.5)
    _ret(d, x0 - 380, t, x0 - 365, t + 5)
    _ret(d, x0 + t, -400, x0 + t + 5, -385)
    _chamadas(d, [(x0 + t, t, f"Curva 90° de 300 mm, {tel.tel(b['curva_fachada'])}"), (x0 + t + 6, -150, junta),
                  (x0 + t + 5, -392, "Ponto de fixação da descida, a cada 1,5 m"), (x0 + t, -470, condutor)],
              x0 + 80, 0.0, e)
    _texto(d, x0 - 450, 40, "COBERTURA PARA A FACHADA (CORTE)", e)
    _texto(d, -500, -560, "Cantos fora de 90°: dobrar a barra na obra com raio grande. Medidas em mm.", e)
    return d


def spda_transicao(dados):
    """Vista da caixa suspensa com o conector de medição, o eletroduto de proteção e o cabo até o anel."""
    e = CATALOGO["spda_transicao"][2]
    d = _novo()
    chata, material, secao, _, condutor = _condutor(dados)
    meio = tel.medidas_da_barra(secao)[0] / 2 if chata else math.sqrt(secao / math.pi) * 1.13
    conector = tel.codigo_da_medicao(material)
    d["linhas"] += [(-meio, 1330, -meio, 1700), (meio, 1330, meio, 1700)]
    _ret(d, -75, 1080, 75, 1330)
    _ret(d, -60, 1095, 60, 1315)
    _ret(d, -30, 1175, 30, 1235)
    for sx in (-22, 22):
        for sy in (1183, 1227):
            d["circulos"].append((sx, sy, 4.5))
    d["linhas"] += [(-meio, 1235, -meio, 1330), (meio, 1235, meio, 1330)]
    d["linhas"] += [(-4, 1080, -4, 1175), (4, 1080, 4, 1175)]
    for y0, y1 in ((640, 1080), (-300, 560)):  # o eletroduto, interrompido
        d["linhas"] += [(-16, y0, -16, y1), (16, y0, 16, y1)]
    d["linhas"] += [(-40, 640, 40, 655), (-40, 545, 40, 560)]
    for y in (900, 250):
        _ret(d, -28, y - 14, 28, y + 14)
        d["circulos"] += [(-22, y, 3.0), (22, y, 3.0)]
    _terreno(d, -500, 500, 0, e, 200.0, [(-40, 40)])
    d["linhas"] += [(-4, -300, -4, -496), (4, -300, 4, -504), (4, -496, 500, -496), (-4, -504, 500, -504)]
    descida = "Cabo de cobre nu 50 mm², Tel 5750" if chata else "O mesmo condutor segue até o anel"
    if chata:
        rotulo = "Conector bimetálico barra-cabo, Tel 722"
    else:
        rotulo = f"Conector de medição, {tel.tel(conector)}"
    _chamadas(d, [(meio, 1600, condutor), (75, 1300, "Caixa de inspeção suspensa em PP, Tel 541"), (30, 1205, rotulo),
                  (4, 1120, descida), (28, 900, "Abraçadeiras PVC Ø 1\", Tel 5510"),
                  (16, 760, "Eletroduto de PVC Ø 1\" x 3 m, Tel 5501")],
              560.0, 1600.0, e, 7.0)
    _chamada(d, 440, -500, 560, -420, "Segue para o anel e a haste", e)
    _cota_v(d, -250, 0, 1205, e, f"{_br(float(dados.get('transicao', 2500.0)) / 1000.0)} m")
    _cota_v(d, -400, -500, 0, e, "0,50 m")
    _texto(d, -500, -640, ("O alumínio não pode ser enterrado nem embutido: o cobre começa no conector." if chata else
                           "O conector é aberto só para medir a resistência do aterramento."), e)
    return d


def detalhes_do_spda(material):
    """Detalhes do condutor que se aplicam ao material: emenda e curvas, só na barra chata."""
    if tel.eh_aluminio(material):
        return ["spda_fixacao", "spda_emenda", "spda_conexao", "spda_curva", "spda_transicao"]
    return ["spda_fixacao", "spda_conexao", "spda_transicao"]


def spda_captor(dados):
    """Captor Franklin no mastro de ``altura_mastro`` mm sobre a cobertura, com os estais e as peças."""
    e = CATALOGO["spda_captor"][2]
    d = _novo()
    h = float(dados.get("altura_mastro", 3000.0))
    mastro, estais, fixadores = tel.kit_do_mastro(h)
    _, material, _, _, condutor = _condutor(dados)
    d["linhas"].append((-1200, 0, 1200, 0))
    _hachura(d, -1200, -200, 1200, 0, e)
    _ret(d, -150, 0, 150, 20)
    d["linhas"] += [(-25, 20, -25, h), (25, 20, 25, h)]
    for dx in (-60, 0, 60):
        d["linhas"].append((0, h, dx, h + 250))
    d["linhas"] += [(-60, h + 250, 60, h + 250)]
    estai = min(h * 0.55, 1500.0)
    _ret(d, -40, estai - 20, 40, estai + 20)
    for lado in (-1, 1):
        d["linhas"] += [(lado * 40, estai, lado * 600, 0)]
        _ret(d, lado * 600 - 50, 0, lado * 600 + 50, 12)
    _ret(d, -40, 230, 40, 270)
    d["linhas"] += [(40, 250, 300, 250), (300, 250, 300, 30), (300, 30, 1200, 30)]
    nomes = " e ".join(tel.tel(c) for c in estais)
    _chamadas(d, [(60, h + 250, "Captor tipo Franklin em latão cromado, Tel 010"),
                  (25, h * 0.7, f"Mastro {tel.PRODUTOS[mastro][1]}, {tel.tel(mastro)}"),
                  (320, estai * 0.5, f"Estais rígidos, {nomes}" if len(estais) == 1 else f"Estais, {nomes}"),
                  (40, 260, f"Abraçadeira de aterramento, {tel.tel(tel.codigo_da_abracadeira(material))}"),
                  (650, 6, f"{fixadores} parafusos inox M6 x 45 mm Tel 5346, com arruela Tel 5303 e bucha Tel 5308"),
                  (900, 30, condutor)], 1300.0, h + 300, e, 7.0)
    _chamada(d, -150, 10, -1250, 300, "Base, Tel 075", e)
    _cota_v(d, -800, 0, h, e, f"{h:.0f}")
    _texto(d, -1200, -450, "Fixar em bloco ou laje de concreto. Medidas em mm.", e)
    return d


def spda_terminal(dados):
    """Terminal aéreo na platibanda, ligado ao condutor da captação."""
    e = CATALOGO["spda_terminal"][2]
    d = _novo()
    chata, material, secao, modo, condutor = _condutor(dados)
    codigo = tel.kit_do_terminal(1, material, secao, modo)[0][0]
    h = float(dados.get("altura", 600.0 if codigo == "922" else 300.0))
    _ret(d, 0, 0, 150, 800)
    _hachura(d, 0, 0, 150, 800, e)
    d["linhas"] += [(-200, 0, 0, 0)]
    d["linhas"] += [(70, 810, 70, 800 + h), (80, 810, 80, 800 + h), (70, 800 + h, 80, 800 + h)]
    _ret(d, 45, 800, 105, 812)
    d["linhas"] += [(-300, 806, 45, 806), (105, 806, 300, 806)]
    d["circulos"].append((58, 806, 5))
    if chata:
        fixacao = ("Parafuso Tel 5321 e porca Tel 5313 no pé do terminal" if tel.usa_barra_furada(modo, secao)
                   else "Grampo de alumínio, Tel 723")
    else:
        fixacao = "Fixador universal estanhado, Tel 5024"
    _chamadas(d, [(80, 800 + h * 0.8, f"Terminal aéreo de {h:.0f} mm, {tel.tel(codigo)}"), (105, 809, fixacao),
                  (260, 806, condutor)], 480.0, 800 + h * 0.8, e, 3.0)
    _cota_v(d, -60, 800, 800 + h, e, f"{h:.0f}")
    _texto(d, -300, -100, "PLATIBANDA. Medidas em mm.", e)
    return d


def spda_descida(dados):
    """Descida pela fachada: fixadores, conector de medição, proteção, caixa de inspeção e o anel."""
    e = CATALOGO["spda_descida"][2]
    d = _novo()
    chata, material, _, _, condutor = _condutor(dados)
    conector = float(dados.get("conector", 2500.0))
    prof, afastamento = float(dados.get("profundidade", 500.0)), float(dados.get("afastamento", 1000.0))
    topo = 6000.0
    d["linhas"] += [(0, -300, 0, 3800), (0, 4300, 0, topo), (-150, 3800, 150, 3900), (-150, 4200, 150, 4300)]
    _hachura(d, -300, -300, 0, topo, e, 150.0)
    _terreno(d, 0, afastamento + 1500, 0, e, 300.0, [(afastamento - 150, afastamento + 150)])
    x = 150.0
    d["linhas"] += [(x, conector, x, 3800), (x, 4300, x, topo), (x, conector, x, -prof + 100)]
    for y in (2900, 3500, 4600, 5700):
        d["linhas"].append((0, y, x + 30, y))
    _ret(d, x - 75, conector - 100, x + 75, conector + 100)
    _ret(d, x - 25, -prof + 100, x + 25, conector - 100, tracejado=True)
    for y in (400, conector - 500):
        _ret(d, 0, y - 20, x + 45, y + 20)
    _ret(d, afastamento - 150, -300, afastamento + 150, 0)
    d["linhas"] += [(x, -prof + 100, afastamento, -prof + 100), (afastamento, -prof + 100, afastamento, -prof - 1500),
                    (afastamento - 200, -prof, afastamento + 1500, -prof)]
    medicao = tel.tel(tel.codigo_da_medicao(material))
    _chamadas(d, [(x, 5200, condutor), (x + 30, 4600, "Fixadores a cada 1,5 m"),
                  (x + 75, conector, f"Caixa suspensa Tel 541 com o conector de medição {medicao}"),
                  (x + 25, conector * 0.55, "Eletroduto de PVC Ø 1\" x 3 m, Tel 5501")]
              + ([(x, 150, "Cabo de cobre nu 50 mm², Tel 5750")] if chata else [])
              + [(afastamento + 100, -100, "Caixa de inspeção Tel 552 com tampa Tel 551")],
              afastamento + 700, 5200.0, e, 6.0)
    _chamada(d, afastamento, -prof - 1000, afastamento + 600, -prof - 900, "Haste de aterramento", e)
    _chamada(d, afastamento + 1200, -prof, afastamento + 1200, -prof - 400, "Anel de aterramento", e)
    _cota_v(d, -500, 0, conector, e, f"{conector:.0f}")
    _cota_v(d, afastamento + 1600, -prof, 0, e, f"{prof:.0f}", lado=1)
    _cota_h(d, -prof - 1800, 0, afastamento, e, f"{afastamento:.0f}")
    _texto(d, -900, topo + 200, "FACHADA (altura variável)", e)
    return d


DESENHOS = {"alturas_montagem": alturas_montagem, "eletroduto_embutido": eletroduto_embutido,
            "caixa_passagem": caixa_passagem, "eletrocalha_suporte": eletrocalha_suporte,
            "quadro_frontal": quadro_frontal, "aterramento": aterramento, "bep": bep, "spda_captor": spda_captor,
            "spda_terminal": spda_terminal, "spda_descida": spda_descida, "spda_fixacao": spda_fixacao,
            "spda_emenda": spda_emenda, "spda_conexao": spda_conexao, "spda_curva": spda_curva,
            "spda_transicao": spda_transicao}


def desenho(chave, dados=None):
    return DESENHOS[chave](dados or {})


def limites(d):
    """(xmin, ymin, xmax, ymax) do desenho, com os textos pela largura aproximada."""
    xs, ys = [], []
    for x1, y1, x2, y2 in d["linhas"] + d["tracejadas"]:
        xs += [x1, x2]
        ys += [y1, y2]
    for cx, cy, r in d["circulos"]:
        xs += [cx - r, cx + r]
        ys += [cy - r, cy + r]
    for x, y, texto, h, ang in d["textos"]:
        comprimento = len(texto) * 0.6 * h
        if abs(ang - 90.0) < 1:
            xs += [x, x - h]
            ys += [y, y + comprimento]
        else:
            xs += [x, x + comprimento]
            ys += [y, y + h]
    if d.get("formas") or d.get("rotulos"):  # o detalhe do quadro
        x0, y0, x1, y1 = detalhe_quadro.limites(d)
        xs, ys = xs + [x0, x1], ys + [y0, y1]
    if not xs:
        return 0.0, 0.0, 0.0, 0.0
    return min(xs), min(ys), max(xs), max(ys)


def arranjo(tamanhos, largura_maxima, folga):
    """Posições (x, y) do canto inferior esquerdo de cada detalhe, em linhas de até ``largura_maxima``, de
    cima para baixo (y negativo a partir de 0)."""
    posicoes, x, y, altura_linha = [], 0.0, 0.0, 0.0
    for largura, altura in tamanhos:
        if x > 0 and x + largura > largura_maxima:
            x, y, altura_linha = 0.0, y - altura_linha - folga, 0.0
        posicoes.append((x, y - altura))
        x += largura + folga
        altura_linha = max(altura_linha, altura)
    return posicoes


# --- planilha ---------------------------------------------------------------------------------------

COLUNAS = ["Código", "Detalhe", "Descrição", "Onde se aplica", "Ocorrências", "Escala", "Referência", "Desenho",
           "Folha"]


def tabela(itens):
    """Linhas da planilha de detalhamentos: [[valores de ``COLUNAS``]]."""
    return [[i["codigo"], i["titulo"], i["descricao"], i["aplicacao"], str(i.get("ocorrencias", "")),
             f"1:{i['escala']}", i.get("referencia", ""), i.get("desenho", ""), i.get("folha", "")] for i in itens]


def numerar(itens):
    """Dá o código DT-01, DT-02... na ordem da lista."""
    for n, item in enumerate(itens, start=1):
        item["codigo"] = codigo(n)
    return itens


def comprimento_texto(texto, altura):
    return len(texto) * 0.6 * altura


def diagonal(d):
    x0, y0, x1, y1 = limites(d)
    return math.hypot(x1 - x0, y1 - y0)

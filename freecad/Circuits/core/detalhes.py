"""Detalhes típicos do projeto (detalhamentos): catálogo, desenho 2D cotado de cada um e a tabela.

Cada desenho é um dicionário com ``linhas`` [(x1, y1, x2, y2)], ``tracejadas`` [(x1, y1, x2, y2)],
``circulos`` [(cx, cy, r)] e ``textos`` [(x, y, texto, altura, ângulo)], em mm do modelo, x na horizontal e
y para cima (elevação ou corte). Os textos têm a altura no papel × a escala do detalhe, para saírem do
mesmo tamanho na folha. As medidas vêm do projeto (``dados``); onde ele não diz, valem as usuais.
"""
import math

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
    "quadro_frontal": ("Quadro - vista frontal", "Disposição dos dispositivos nos trilhos DIN, barramentos e "
                       "identificação dos circuitos", 10, "NBR IEC 61439"),
    "aterramento": ("Haste de aterramento", "Haste cravada, caixa de inspeção, conexão e cabo de cobre nu", 20,
                    "NBR 5410 6.4"),
    "bep": ("Barramento de equipotencialização principal", "Ligações ao BEP: aterramento, PE do quadro geral, "
            "tubulações metálicas, SPDA e telecomunicações", 5, "NBR 5410 6.4.2"),
    "spda_captor": ("Captor Franklin", "Captor no mastro sobre a cobertura, com a base e o cabo de captação",
                    25, "NBR 5419-3"),
    "spda_terminal": ("Terminal aéreo", "Terminal aéreo (minicaptor) na platibanda com o cabo de captação", 10,
                      "NBR 5419-3"),
    "spda_descida": ("Descida do SPDA", "Descida pela fachada com fixadores, conector de medição, proteção "
                     "mecânica, caixa de inspeção e anel", 50, "NBR 5419-3"),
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
    _texto(d, x + lado * 1.2 * escala - (ALTURA_COTA_MM * escala if lado < 0 else 0), (y0 + y1) / 2.0 -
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
    """Vista frontal do quadro a partir das peças de ``core.quadro_3d.montar`` (``montagem``) e da ``sigla``."""
    e = CATALOGO["quadro_frontal"][2]
    d = _novo()
    montagem = dados["montagem"]
    largura, _, altura = montagem["dimensoes"]
    for peca in montagem["pecas"]:
        if peca["tipo"] in ("porta", "fundo", "isolador", "caixa"):
            continue
        blocos = peca["blocos"][:1] if peca["tipo"] not in ("trilho", "fases", "neutro", "terra", "alavanca") \
            else peca["blocos"]
        for b in blocos:
            (x, _, z), (dx, _, dz) = b["origem"], b["dims"]
            _ret(d, x, z, x + dx, z + dz)
        if peca["tipo"] in ("geral", "disjuntor", "dr", "idr", "dps"):
            (x, _, z), (dx, _, dz) = peca["blocos"][0]["origem"], peca["blocos"][0]["dims"]
            rotulo = ", ".join(peca.get("circuitos") or []) or {"geral": "GERAL", "dps": "DPS", "idr": "IDR",
                                                                 "dr": "DR"}.get(peca["tipo"], "")
            if rotulo:
                _texto(d, x + dx / 2 + 0.9 * e, z + dz + 3, rotulo, e, 1.8, 90.0)
    _ret(d, -largura / 2, -altura / 2, largura / 2, altura / 2)
    _ret(d, -largura / 2 + 15, -altura / 2 + 15, largura / 2 - 15, altura / 2 - 15, tracejado=True)
    _cota_h(d, -altura / 2 - 60, -largura / 2, largura / 2, e)
    _cota_v(d, -largura / 2 - 60, -altura / 2, altura / 2, e, f"{altura:.0f}")
    _texto(d, -largura / 2, -altura / 2 - 130, f"{montagem['por_fileira'] * montagem['fileiras']} módulos DIN, "
                                               f"{montagem['fileiras']} fileira(s), reserva de {montagem['reserva']} "
                                               "módulo(s). Medidas em mm.", e)
    _texto(d, -largura / 2, altura / 2 + 40, f"QUADRO {dados.get('sigla', '')}".strip(), e, 3.0)
    return d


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


def spda_captor(dados):
    """Captor Franklin no mastro de ``altura_mastro`` mm sobre a cobertura."""
    e = CATALOGO["spda_captor"][2]
    d = _novo()
    h = float(dados.get("altura_mastro", 3000.0))
    d["linhas"].append((-1200, 0, 1200, 0))
    _hachura(d, -1200, -200, 1200, 0, e)
    _ret(d, -150, 0, 150, 20)
    d["linhas"] += [(-25, 20, -25, h), (25, 20, 25, h)]
    for dx in (-60, 0, 60):
        d["linhas"].append((0, h, dx, h + 250))
    d["linhas"] += [(-60, h + 250, 60, h + 250)]
    for y in (h * 0.35, h * 0.7):
        _ret(d, -40, y - 20, 40, y + 20)
    d["linhas"] += [(40, h * 0.7, 300, h * 0.7), (300, h * 0.7, 300, 30), (300, 30, 1200, 30)]
    _chamada(d, 0, h + 250, 500, h + 300, "Captor tipo Franklin", e)
    _chamada(d, 25, h * 0.5, 500, h * 0.5, "Mastro de aço galvanizado Ø 2\"", e)
    _chamada(d, 40, h * 0.7, 500, h * 0.8, "Isolador e cabo de descida", e)
    _chamada(d, -150, 10, -600, 400, "Base com chumbadores", e)
    _cota_v(d, -400, 0, h, e, f"{h:.0f}")
    _texto(d, -1200, -450, "Medidas em mm.", e)
    return d


def spda_terminal(dados):
    """Terminal aéreo de ``altura`` mm na platibanda, com o cabo de captação e o fixador."""
    e = CATALOGO["spda_terminal"][2]
    d = _novo()
    h = float(dados.get("altura", 300.0))
    _ret(d, 0, 0, 150, 800)
    _hachura(d, 0, 0, 150, 800, e)
    d["linhas"] += [(-200, 0, 0, 0)]
    d["linhas"] += [(70, 800, 70, 800 + h), (80, 800, 80, 800 + h)]
    _ret(d, 40, 800, 110, 830)
    d["linhas"] += [(-300, 840, 300, 840)]
    d["circulos"].append((75, 840, 8))
    _chamada(d, 75, 800 + h, 300, 800 + h + 50, "Terminal aéreo Ø 3/8\"", e)
    _chamada(d, 110, 815, 350, 650, "Base do terminal fixada na platibanda", e)
    _chamada(d, -200, 840, -350, 1000, "Cabo de captação", e)
    _cota_v(d, 200, 800, 800 + h, e, f"{h:.0f}", lado=1)
    _texto(d, -300, -100, "PLATIBANDA. Medidas em mm.", e)
    return d


def spda_descida(dados):
    """Descida pela fachada: fixadores, conector de medição, proteção, caixa de inspeção e o anel."""
    e = CATALOGO["spda_descida"][2]
    d = _novo()
    conector, protecao = float(dados.get("conector", 1500.0)), float(dados.get("protecao", 2500.0))
    prof, afastamento = float(dados.get("profundidade", 500.0)), float(dados.get("afastamento", 1000.0))
    topo = 6000.0
    d["linhas"] += [(0, -300, 0, 3800), (0, 4300, 0, topo), (-150, 3800, 150, 3900), (-150, 4200, 150, 4300)]
    _hachura(d, -300, -300, 0, topo, e, 150.0)
    _terreno(d, 0, afastamento + 1500, 0, e, 300.0, [(afastamento - 150, afastamento + 150)])
    x = 150.0
    d["linhas"] += [(x, 0, x, 3800), (x, 4300, x, topo), (x, 0, x, -prof + 100)]
    for y in range(500, 3800, 1000):
        d["linhas"].append((0, y, x + 30, y))
    _ret(d, x - 60, conector - 80, x + 60, conector + 80)
    _ret(d, x - 25, 0, x + 25, protecao, tracejado=True)
    _ret(d, afastamento - 150, -300, afastamento + 150, 0)
    d["linhas"] += [(x, -prof + 100, afastamento, -prof + 100), (afastamento, -prof + 100, afastamento, -prof - 1500),
                    (afastamento - 200, -prof, afastamento + 1500, -prof)]
    _chamada(d, x + 60, conector, 900, conector + 300, "Conector de medição", e)
    _chamada(d, x + 25, protecao * 0.85, 900, protecao + 400, "Eletroduto de PVC rígido (proteção)", e)
    _chamada(d, x + 30, 3500, 900, protecao + 1100, "Fixadores a cada 1 m", e)
    _chamada(d, afastamento, -150, afastamento + 600, 400, "Caixa de inspeção", e)
    _chamada(d, afastamento, -prof - 1000, afastamento + 600, -prof - 900, "Haste de aterramento", e)
    _chamada(d, afastamento + 1200, -prof, afastamento + 1200, -prof - 400, "Anel de cobre nu", e)
    _cota_v(d, -500, 0, conector, e, f"{conector:.0f}")
    _cota_v(d, -900, 0, protecao, e, f"{protecao:.0f}")
    _cota_v(d, afastamento + 1600, -prof, 0, e, f"{prof:.0f}", lado=1)
    _cota_h(d, -prof - 1800, 0, afastamento, e, f"{afastamento:.0f}")
    _texto(d, -900, topo + 200, "FACHADA (altura variável)", e)
    return d


DESENHOS = {"alturas_montagem": alturas_montagem, "eletroduto_embutido": eletroduto_embutido,
            "caixa_passagem": caixa_passagem, "eletrocalha_suporte": eletrocalha_suporte,
            "quadro_frontal": quadro_frontal, "aterramento": aterramento, "bep": bep, "spda_captor": spda_captor,
            "spda_terminal": spda_terminal, "spda_descida": spda_descida}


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

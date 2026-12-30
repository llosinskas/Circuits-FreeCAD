"""Catálogo e geometria dos símbolos de pontos elétricos em planta, sem FreeCAD.

Cada símbolo é descrito em coordenadas unitárias (1.0 = tamanho do símbolo) e
devolvido como uma lista de primitivas, para ser desenhado por qualquer camada:

    ("linha", x1, y1, x2, y2)
    ("circulo", cx, cy, raio)
    ("arco", cx, cy, raio, angulo_inicial, angulo_final)   # graus, anti-horário

A origem (0, 0) é o ponto de inserção: o encosto na parede, para tomadas e
arandelas, ou o centro, para pontos de teto.
"""
import math
import unicodedata

TOMADA = "Tomada"
ENERGIA = "Energia"
ILUMINACAO = "Iluminação"
QUADRO = "Quadro"  # quadros e medição: aparecem na planta, mas não são carga de circuito
COMANDO = "Comando"  # botão de campainha e fotocélula: comandam outros pontos, como um interruptor
PASSAGEM = "Passagem"  # caixa de passagem: só um nó da rede de eletrodutos
ATERRAMENTO = "Aterramento"  # haste, caixa de inspeção e BEP
SPDA = "SPDA"  # captor, terminal aéreo, conector de medição e descida do SPDA (NBR 5419)

# Categorias sem carga própria: não entram nos circuitos nem na demanda.
SEM_CARGA = (QUADRO, COMANDO, PASSAGEM, ATERRAMENTO, SPDA)

# Tipo de circuito conforme a NBR 5410: iluminação, tomadas de uso geral (TUG)
# e tomadas de uso específico (TUE), que têm circuito exclusivo.
ILUM, TUG, TUE = "ILUM", "TUG", "TUE"

# Cor do símbolo na planta por tensão do ponto (vermelho para 220 V, como nas tomadas do mercado).
COR_SEM_TENSAO = (0.0, 0.0, 0.0)
CORES_DA_TENSAO = (  # (abaixo de [V], cor RGB de 0 a 1, nome da cor)
    (200, (0.05, 0.28, 0.75), "azul"),  # 115, 127
    (300, (0.83, 0.07, 0.07), "vermelho"),  # 220, 230, 254
    (float("inf"), (0.48, 0.12, 0.64), "roxo"),  # 380, 440
)

# Cor dos que não são carga, pelo tipo (longe do azul, do vermelho e do roxo das tensões).
COR_INTERRUPTOR = (0.1, 0.5, 0.1)  # verde: interruptores, botão de campainha e fotocélula
CORES_DA_CATEGORIA = {
    QUADRO: (0.0, 0.6, 0.7),  # azul-petróleo
    COMANDO: COR_INTERRUPTOR,
    ATERRAMENTO: (0.75, 0.45, 0.2),  # cobre, como os condutores do SPDA
    SPDA: (0.75, 0.45, 0.2),
}


def cor_do_simbolo(simbolo, tensao):
    """Cor do símbolo na planta: a da tensão nas cargas, a do tipo nos outros; None se não tem (caixa de passagem)."""
    volts = tensao_do_simbolo(simbolo, tensao)
    if volts is not None:
        return cor_da_tensao(volts)
    return CORES_DA_CATEGORIA.get(CATALOGO.get(simbolo, {}).get("categoria"))


def tensao_em_volts(texto):
    """Volts (inteiro) do texto da propriedade Tensao; "Bifásica" (tomada antiga) é 220. None se não for número."""
    texto = str(texto).strip()
    if texto == "Bifásica":
        return 220
    try:
        volts = int(round(float(texto.rstrip("Vv ").replace(",", "."))))
    except ValueError:
        return None
    return volts if volts > 0 else None


def tensao_do_simbolo(simbolo, tensao):
    """Tensão que dá a cor do símbolo, ou None nos que não são carga (quadros, passagem, aterramento...)."""
    if CATALOGO.get(simbolo, {}).get("categoria") in SEM_CARGA:
        return None
    return tensao_em_volts(tensao)


def cor_da_tensao(volts):
    """Cor RGB da faixa da tensão [V]; preto sem tensão."""
    return _faixa(volts)[1] if volts else COR_SEM_TENSAO


def _faixa(volts):
    return next(faixa for faixa in CORES_DA_TENSAO if volts < faixa[0])


# Tomadas de parede: (abaixo de [mm do piso], símbolo). Os limites ficam no meio das alturas usuais (0,30, 1,30 e 2,00 m).
TOMADAS_POR_ALTURA = ((800.0, "tomada_baixa"), (1650.0, "tomada_media"), (float("inf"), "tomada_alta"))
CENTRO_DO_BOTAO = 0.55  # do botão de campainha à parede / tamanho do símbolo
# Sinais apoiados na parede, em frações do tamanho: até onde o desenho vai no ambiente, meia largura e centro.
SINAIS = {
    "campainha": {"alcance": 0.65, "meia_largura": 0.5, "centro": 0.25},
    "cigarra": {"alcance": 0.45, "meia_largura": 0.5, "centro": 0.25},
    "botao_campainha": {"alcance": 0.9, "meia_largura": 0.35, "centro": CENTRO_DO_BOTAO},
}
TOMADAS_DE_PAREDE = tuple(simbolo for _, simbolo in TOMADAS_POR_ALTURA)


def tomada_pela_altura(simbolo, altura_mm):
    """Tomada baixa, média ou alta pela altura de montagem; os outros símbolos (e a tomada de piso) não mudam."""
    if simbolo not in TOMADAS_DE_PAREDE:
        return simbolo
    return next(tomada for limite, tomada in TOMADAS_POR_ALTURA if altura_mm < limite)


def dica_da_tomada(simbolo, alturas_mm):
    """Texto da legenda com as alturas em que a tomada de parede está na planta; nos outros, a dica do catálogo."""
    alturas = sorted({round(a / 10.0) for a in alturas_mm})  # cm
    if simbolo not in TOMADAS_DE_PAREDE or not alturas:
        return CATALOGO[simbolo]["dica"]
    textos = [f"{a / 100:.2f}".replace(".", ",") for a in alturas]
    faixa = f"{textos[0]} a {textos[-1]}" if len(textos) > 2 else " e ".join(textos)
    return f"Tomada a {faixa} m do piso"


def itens_de_legenda_tensao(tensoes, tamanho):
    """Linhas da legenda com a cor de cada tensão usada: (chave, primitivas, texto)."""
    return [(f"tensao_{v}", [("circulo", 0.0, 0.0, tamanho * 0.3), ("circulo", 0.0, 0.0, tamanho * 0.15)],
             f"Símbolo em {_faixa(v)[2]} - Ponto em {v} V") for v in sorted(set(tensoes))]


LIGACOES = {"F+N": 1, "F+F": 2, "3F": 3}  # número de fases de cada ligação


def _ponto(legenda, dica, categoria, tipo, potencia, fp, tensao, ligacao, altura, caixa=(60.0, 40.0, 100.0)):
    return {
        "descricao": legenda,  # texto inicial da propriedade Descricao
        "legenda": legenda,
        "dica": dica,
        "categoria": categoria,
        "tipo_circuito": tipo,
        "potencia_va": potencia,
        "fator_potencia": fp,
        "tensao": tensao,  # V
        "ligacao": ligacao,
        "altura_mm": altura,  # altura de montagem em relação ao piso
        "caixa_mm": caixa,  # largura, profundidade, altura da caixa 3D
    }


_DADOS_NA_LUZ = ": potência (VA) em cima, circuito e comando embaixo"

# A ordem deste dicionário é a ordem dos botões nas barras.
CATALOGO = {
    "tomada_baixa": _ponto("Tomada baixa", "Tomada a 0,30 m do piso", TOMADA, TUG, 100, 0.8, 127, "F+N", 300),
    "tomada_media": _ponto("Tomada média", "Tomada a 1,30 m do piso", TOMADA, TUG, 100, 0.8, 127, "F+N", 1300),
    "tomada_alta": _ponto("Tomada alta", "Tomada a 2,00 m do piso", TOMADA, TUG, 100, 0.8, 127, "F+N", 2000),
    "tomada_piso": _ponto("Tomada de piso", "Tomada em caixa de piso", TOMADA, TUG, 100, 0.8, 127, "F+N", 0),
    "chuveiro": _ponto("Chuveiro", "Ponto para chuveiro elétrico, em circuito exclusivo", ENERGIA, TUE, 5500, 1.0, 220, "F+F", 2200),
    "ar_condicionado": _ponto("Ar-condicionado", "Ponto para ar-condicionado, em circuito exclusivo", ENERGIA, TUE, 1500, 0.9, 220, "F+F", 2200),
    "ventilador": _ponto("Ventilador", "Ponto para ventilador de teto", ENERGIA, ILUM, 100, 0.8, 127, "F+N", 2800, (100.0, 100.0, 50.0)),
    "exaustor": _ponto("Exaustor", "Ponto para exaustor no teto do banheiro, ligado pelo interruptor", ENERGIA, ILUM,
                       30, 0.8, 127, "F+N", 2800, (100.0, 100.0, 50.0)),
    "ponto_forca": _ponto("Ponto de força", "Ponto de força para equipamento de uso específico", ENERGIA, TUE, 1000, 0.9, 220, "F+F", 300),
    "luz_teto": _ponto("Luz de teto", "Ponto de luz no teto" + _DADOS_NA_LUZ, ILUMINACAO, ILUM, 100, 1.0, 127, "F+N", 2800, (100.0, 100.0, 50.0)),
    "arandela": _ponto("Arandela", "Ponto de luz na parede" + _DADOS_NA_LUZ, ILUMINACAO, ILUM, 100, 1.0, 127, "F+N", 2100),
    "fluorescente": _ponto("Luminária tubular", "Luminária tubular (fluorescente ou LED) no teto" + _DADOS_NA_LUZ, ILUMINACAO, ILUM, 40, 0.9, 127, "F+N", 2800, (1200.0, 100.0, 50.0)),
    "embutida": _ponto("Luz embutida", "Luminária embutida ou spot no forro" + _DADOS_NA_LUZ, ILUMINACAO, ILUM, 20, 1.0, 127, "F+N", 2800, (100.0, 100.0, 50.0)),
    "emergencia": _ponto("Luz de emergência", "Luminária de emergência autônoma" + _DADOS_NA_LUZ, ILUMINACAO, ILUM, 30, 0.9, 127, "F+N", 2300),
}



def _quadro(legenda, dica, sigla, altura, caixa, medidores=None):
    """Quadro ou medição: sem carga própria, identificado pela sigla (QD1, QM...)."""
    dados = _ponto(legenda, dica, QUADRO, None, 0, 1.0, 220, "3F", altura, caixa)
    dados["descricao"] = sigla
    if medidores is not None:
        dados["medidores"] = medidores  # quantidade inicial de medidores
    return dados


CATALOGO.update({
    "quadro_distribuicao": _quadro(
        "Quadro distribuição", "Quadro de distribuição e proteção dos circuitos (QD)", "QD", 1500, (400.0, 100.0, 500.0)),
    "quadro_comando": _quadro(
        "Quadro de comando", "Quadro de comando e proteção de motores: bombas, pressurização, portões (QC)",
        "QC", 1500, (600.0, 200.0, 800.0)),
    "quadro_medicao": _quadro(
        "Quadro de medição", "Caixa de medição individual, com um medidor (QM)", "QM", 1600, (300.0, 200.0, 500.0), 1),
    "medicao_agrupada": _quadro(
        "Medição agrupada", "Centro de medição agrupada, com vários medidores (CM)",
        "CM", 1200, (1500.0, 250.0, 1200.0), 6),
    "gerador": _quadro(
        "Grupo gerador", "Grupo motor-gerador diesel (GMG), dimensionado pelo botão Gerador diesel",
        "GMG", 0, (2500.0, 1000.0, 1500.0)),
    "qta": _quadro(
        "Quadro transferência", "Quadro de transferência automática entre a rede e o gerador (QTA)",
        "QTA", 1500, (800.0, 300.0, 1200.0)),
})

CATALOGO.update({
    # Campainha e comando automático de iluminação
    "campainha": _ponto("Campainha", "Campainha (sino), comandada por botão", ENERGIA, ILUM, 20, 1.0, 127, "F+N",
                        2200),
    "cigarra": _ponto("Cigarra", "Cigarra da campainha (som de zumbido), comandada por botão", ENERGIA, ILUM, 20, 1.0,
                      127, "F+N", 2200),
    "botao_campainha": _ponto("Botão de campainha", "Botão (pulsador) que comanda a campainha ou a cigarra", COMANDO, ILUM, 0,
                              1.0, 127, "F+N", 1300),
    "fotocelula": _ponto("Fotocélula", "Relé fotoelétrico que liga a iluminação ao anoitecer", COMANDO, ILUM, 0,
                         1.0, 127, "F+N", 2500),
    # Infraestrutura
    "caixa_passagem": _ponto("Caixa de passagem", "Caixa de passagem da rede de eletrodutos", PASSAGEM, None, 0,
                             1.0, 127, "F+N", 2800, (100.0, 100.0, 50.0)),
    # Aterramento: as alturas ficam abaixo do piso (negativas)
    "haste_aterramento": _ponto("Haste de aterramento", "Haste de aterramento cravada no solo", ATERRAMENTO, None,
                                0, 1.0, 127, "F+N", -1200, (16.0, 16.0, 2400.0)),
    "caixa_inspecao": _ponto("Caixa de inspeção", "Caixa de inspeção do aterramento, sobre a haste", ATERRAMENTO,
                             None, 0, 1.0, 127, "F+N", -150, (300.0, 300.0, 300.0)),
    "bep": _ponto("BEP", "Barramento de equipotencialização principal", ATERRAMENTO, None, 0, 1.0, 127, "F+N", 300,
                  (300.0, 60.0, 100.0)),
    # SPDA (NBR 5419): na cobertura (captor, terminal aéreo) e na fachada (descida, conector de medição)
    "captor_franklin": _ponto("Captor Franklin", "Captor tipo Franklin num mastro de 3 m, na cobertura", SPDA, None,
                              0, 1.0, 127, "F+N", 1500, (50.0, 50.0, 3000.0)),
    "terminal_aereo": _ponto("Terminal aéreo", "Terminal aéreo (minicaptor) de 300 mm na borda da cobertura", SPDA,
                             None, 0, 1.0, 127, "F+N", 150, (12.0, 12.0, 300.0)),
    "descida_spda": _ponto("Descida do SPDA", "Descida do condutor do SPDA pela fachada, da cobertura ao "
                                              "aterramento", SPDA, None, 0, 1.0, 127, "F+N", 0, (20.0, 20.0, 20.0)),
    "conector_medicao": _ponto("Conector de medição", "Conector de medição (desconectável) na descida, a 1,50 m do "
                                                      "piso", SPDA, None, 0, 1.0, 127, "F+N", 1500,
                               (150.0, 80.0, 200.0)),
    "conector_cruzamento": _ponto("Conector de cruzamento", "Conector de cruzamento (ou emenda) dos cabos da malha de "
                                                            "captação", SPDA, None, 0, 1.0, 127, "F+N", 15,
                                  (50.0, 50.0, 30.0)),
    "suporte_cabo": _ponto("Suporte do cabo", "Suporte (fixador) do cabo de captação ou de descida; os desenhados no "
                                              "pavimento substituem a contagem a cada 1 m", SPDA, None, 0, 1.0, 127,
                           "F+N", 25, (30.0, 30.0, 50.0)),
    "protecao_descida": _ponto("Proteção da descida", "Eletroduto de PVC rígido que protege a descida até 2,5 m do "
                                                      "piso", SPDA, None, 0, 1.0, 127, "F+N", 1250,
                               (32.0, 32.0, 2500.0)),
    "bel": _ponto("BEL", "Barramento de equipotencialização local (caixa de equalização)", ATERRAMENTO, None, 0, 1.0,
                  127, "F+N", 300, (200.0, 60.0, 100.0)),
})

_BASE = 1 / 3  # posição X da base do triângulo de tomada
_MEIA = 1 / 4  # meia altura da base do triângulo


def _triangulo():
    return [
        ("linha", 0, 0, _BASE, 0),
        ("linha", _BASE, _MEIA, _BASE, -_MEIA),
        ("linha", _BASE, _MEIA, 1, 0),
        ("linha", _BASE, -_MEIA, 1, 0),
    ]


def _hachura_triangulo(so_metade):
    """Traços verticais dentro do triângulo: cheio (alta) ou só embaixo (média)."""
    linhas = []
    for passo in range(1, 6):
        x = _BASE + passo * (1 - _BASE) / 6
        meia = _MEIA * (1 - x) / (1 - _BASE)
        linhas.append(("linha", x, -meia, x, 0 if so_metade else meia))
    if so_metade:
        linhas.append(("linha", _BASE, 0, 1, 0))
    return linhas


def _retangulo(x1, y1, x2, y2):
    return [
        ("linha", x1, y1, x2, y1),
        ("linha", x2, y1, x2, y2),
        ("linha", x2, y2, x1, y2),
        ("linha", x1, y2, x1, y1),
    ]


def _polar(raio, graus):
    return raio * math.cos(math.radians(graus)), raio * math.sin(math.radians(graus))


def _pas_ventilador():
    linhas = []
    for graus in (90, 210, 330):
        ponta = _polar(0.42, graus)
        for lado in (-40, 40):
            raiz = _polar(0.1, graus + lado)
            linhas.append(("linha", raiz[0], raiz[1], ponta[0], ponta[1]))
    return linhas


def _terra(x, topo, escala=1.0):
    """Símbolo de terra: haste vertical e três traços que diminuem para baixo."""
    base = topo - 0.45 * escala
    return [
        ("linha", x, topo, x, base),
        ("linha", x - 0.35 * escala, base, x + 0.35 * escala, base),
        ("linha", x - 0.22 * escala, base - 0.12 * escala, x + 0.22 * escala, base - 0.12 * escala),
        ("linha", x - 0.09 * escala, base - 0.24 * escala, x + 0.09 * escala, base - 0.24 * escala),
    ]


def _medidor(x):
    """Mostrador de um medidor: círculo com o ponteiro."""
    return [("circulo", x, 0, 0.18), ("linha", x, 0, x + 0.1, 0.1)]


def _unitario(simbolo):
    if simbolo == "tomada_baixa":
        return _triangulo()
    if simbolo == "tomada_media":
        return _triangulo() + _hachura_triangulo(so_metade=True)
    if simbolo == "tomada_alta":
        return _triangulo() + _hachura_triangulo(so_metade=False)
    if simbolo == "tomada_piso":
        return _triangulo() + _retangulo(0.2, -0.4, 1.1, 0.4)
    if simbolo == "chuveiro":
        return [
            ("circulo", 0, 0, 0.5),
            ("linha", -0.22, 0.15, 0.22, 0.15),
            ("linha", -0.15, 0.15, -0.25, -0.25),
            ("linha", 0, 0.15, 0, -0.3),
            ("linha", 0.15, 0.15, 0.25, -0.25),
        ]
    if simbolo == "ar_condicionado":
        return _retangulo(-0.6, -0.25, 0.6, 0.25) + [
            ("linha", -0.45, 0.08, 0.45, 0.08),
            ("linha", -0.45, -0.08, 0.45, -0.08),
        ]
    if simbolo == "ventilador":
        return [("circulo", 0, 0, 0.5), ("circulo", 0, 0, 0.1)] + _pas_ventilador()
    if simbolo == "exaustor":  # hélice na moldura quadrada da grelha
        return _retangulo(-0.5, -0.5, 0.5, 0.5) + [("circulo", 0, 0, 0.1)] + _pas_ventilador()
    if simbolo == "ponto_forca":
        return _retangulo(-0.4, -0.4, 0.4, 0.4) + [
            ("linha", -0.4, -0.4, 0.4, 0.4),
            ("linha", -0.4, 0.4, 0.4, -0.4),
        ]
    if simbolo in LUZES:  # sem os dados do ponto: na planta, geometria_luz com eles
        circulo, *linhas = geometria_luz(1.0, simbolo=simbolo)
        cx, cy, raio = circulo[1:]
        return [circulo] + linhas + [("linha", cx, cy, cx, cy - raio)]
    if simbolo == "quadro_distribuicao":
        # Retângulo com a diagonal e a metade de baixo hachurada.
        hachura = [("linha", x, -0.25, x, -0.25 + (0.6 - x) * 0.5 / 1.2) for x in (-0.4, -0.2, 0.0, 0.2, 0.4)]
        return _retangulo(-0.6, -0.25, 0.6, 0.25) + [("linha", -0.6, 0.25, 0.6, -0.25)] + hachura
    if simbolo == "quadro_comando":
        # Retângulo em três painéis, com a diagonal no painel do meio.
        return _retangulo(-0.6, -0.25, 0.6, 0.25) + [
            ("linha", -0.2, -0.25, -0.2, 0.25),
            ("linha", 0.2, -0.25, 0.2, 0.25),
            ("linha", -0.2, -0.25, 0.2, 0.25),
        ]
    if simbolo == "quadro_medicao":
        return _retangulo(-0.45, -0.3, 0.45, 0.3) + _medidor(0.0)
    if simbolo == "medicao_agrupada":
        return _retangulo(-0.8, -0.3, 0.8, 0.3) + _medidor(-0.5) + _medidor(0.0) + _medidor(0.5)
    if simbolo == "gerador":
        # Círculo com a senoide da corrente alternada.
        return [("circulo", 0, 0, 0.5), ("arco", -0.15, 0, 0.15, 0, 180), ("arco", 0.15, 0, 0.15, 180, 360)]
    if simbolo == "qta":
        # Retângulo com as duas entradas (rede e gerador) e a chave que escolhe uma delas.
        return _retangulo(-0.6, -0.3, 0.6, 0.3) + [
            ("linha", -0.6, 0.15, -0.25, 0.15),
            ("linha", -0.6, -0.15, -0.25, -0.15),
            ("linha", -0.25, 0.15, 0.15, 0.0),
            ("linha", -0.25, -0.15, 0.05, -0.2),
            ("linha", 0.15, 0.0, 0.6, 0.0),
        ]
    if simbolo == "campainha":
        # Sino: base apoiada na parede, cúpula virada para o ambiente (+x) e o badalo na frente dela.
        return [("arco", 0, 0, 0.45, -90, 90), ("linha", 0, -0.5, 0, 0.5), ("circulo", 0.55, 0, 0.1)]
    if simbolo == "cigarra":
        # Como a campainha, com as ondas do zumbido no lugar do badalo.
        return [("linha", 0, -0.5, 0, 0.5)] + [("arco", 0, 0, raio, -90, 90) for raio in (0.45, 0.3, 0.15)]
    if simbolo == "botao_campainha":
        # Quadrado com o botão no meio, preso à parede pela linha, como os interruptores.
        return [("linha", 0, 0, 0.2, 0), ("circulo", CENTRO_DO_BOTAO, 0, 0.14)] + _retangulo(0.2, -0.35, 0.9, 0.35)
    if simbolo == "fotocelula":
        # Célula com duas setas de luz chegando.
        raios = []
        for dy in (0.0, 0.3):
            raios += [("linha", -0.8, 0.5 + dy, -0.35, 0.05 + dy),
                      ("linha", -0.35, 0.05 + dy, -0.35, 0.2 + dy), ("linha", -0.35, 0.05 + dy, -0.5, 0.05 + dy)]
        return [("circulo", 0, 0, 0.3), ("linha", -0.3, 0, 0.3, 0)] + raios
    if simbolo == "caixa_passagem":
        return _retangulo(-0.4, -0.4, 0.4, 0.4) + [("linha", -0.4, 0, 0.4, 0), ("linha", 0, -0.4, 0, 0.4)]
    if simbolo == "haste_aterramento":
        return _terra(0.0, 0.45)
    if simbolo == "caixa_inspecao":
        return [("circulo", 0, 0, 0.5)] + _terra(0.0, 0.3, escala=0.6)
    if simbolo == "bel":
        terminais = [("linha", x, 0.15, x, 0.35) for x in (-0.25, 0.0, 0.25)]
        return _retangulo(-0.4, 0.0, 0.4, 0.15) + terminais + _terra(0.0, 0.0, escala=0.5)
    if simbolo == "bep":
        terminais = [("linha", x, 0.15, x, 0.35) for x in (-0.4, -0.2, 0.0, 0.2, 0.4)]
        return _retangulo(-0.55, 0.0, 0.55, 0.15) + terminais + _terra(0.0, 0.0, escala=0.6)
    if simbolo == "captor_franklin":
        # Círculo do mastro com a ponta do captor (seta para cima) e as três pontas do Franklin.
        return [("circulo", 0, 0, 0.45), ("linha", 0, -0.3, 0, 0.32), ("linha", 0, 0.32, -0.15, 0.14),
                ("linha", 0, 0.32, 0.15, 0.14), ("linha", -0.22, 0.05, 0.22, 0.05)]
    if simbolo == "terminal_aereo":
        # Ponto (círculo pequeno com cruz) do minicaptor.
        return [("circulo", 0, 0, 0.22), ("linha", -0.35, 0, 0.35, 0), ("linha", 0, -0.35, 0, 0.35)]
    if simbolo == "descida_spda":
        # Círculo com a seta que desce até o aterramento.
        return [("circulo", 0, 0, 0.35), ("linha", 0.25, 0.25, -0.5, -0.5), ("linha", -0.5, -0.5, -0.5, -0.25),
                ("linha", -0.5, -0.5, -0.25, -0.5)]
    if simbolo == "conector_cruzamento":
        # Os dois cabos que se cruzam e o conector (quadrado) no meio.
        return [("linha", -0.5, 0, 0.5, 0), ("linha", 0, -0.5, 0, 0.5)] + _retangulo(-0.18, -0.18, 0.18, 0.18)
    if simbolo == "suporte_cabo":
        # Cabo apoiado no suporte: linha com o apoio em U embaixo.
        return [("linha", -0.5, 0.1, 0.5, 0.1), ("linha", -0.15, 0.25, -0.15, -0.15), ("linha", 0.15, 0.25, 0.15, -0.15),
                ("linha", -0.15, -0.15, 0.15, -0.15), ("linha", -0.3, -0.35, 0.3, -0.35), ("linha", 0, -0.15, 0, -0.35)]
    if simbolo == "protecao_descida":
        # Círculo do cabo dentro do eletroduto (anel duplo).
        return [("circulo", 0, 0, 0.4), ("circulo", 0, 0, 0.22), ("circulo", 0, 0, 0.06)]
    if simbolo == "conector_medicao":
        # Caixa com o condutor interrompido no conector desconectável.
        return _retangulo(-0.35, -0.35, 0.35, 0.35) + [
            ("linha", 0, 0.35, 0, 0.1), ("linha", 0, -0.1, 0, -0.35),
            ("circulo", 0, 0.1, 0.05), ("circulo", 0, -0.1, 0.05)]
    raise KeyError(f"Símbolo desconhecido: {simbolo}")


def geometria(simbolo, tamanho=1.0):
    """Primitivas do símbolo, escaladas para ``tamanho`` (mesma unidade do desenho)."""
    escaladas = []
    for primitiva in _unitario(simbolo):
        tipo = primitiva[0]
        if tipo == "arco":  # os ângulos não escalam
            escaladas.append((tipo, *(v * tamanho for v in primitiva[1:4]), primitiva[4], primitiva[5]))
        else:
            escaladas.append((tipo, *(v * tamanho for v in primitiva[1:])))
    return escaladas


# Tipo do interruptor (propriedade Tipo do objeto Switch) -> (legenda, dica).
INTERRUPTORES = {
    "Simples": ("Interruptor simples", "Comanda a luz de um lugar, sigla S"),
    "Paralelo": ("Interruptor paralelo", "Comanda a luz de dois lugares (three-way), sigla P"),
    "Intermediário": ("Interruptor intermediário (four-way)", "Comanda a luz de três ou mais lugares, sigla FW"),
}


MAXIMO_SECOES = 6  # 1 a 3 seções na caixa 4x2; acima, na 4x4
# Ponto de inserção do interruptor: a ponta da linha, na parede, ou o centro do círculo (projetos antigos).
FIXACOES = ("Linha", "Centro")


def com_secoes(texto, secoes):
    """'Interruptor simples' -> 'Interruptor simples, 2 seções' (nada a mais com uma seção)."""
    return f"{texto}, {secoes} seções" if secoes > 1 else texto


def caixa_do_interruptor(secoes):
    """Caixa de embutir: 4x2 até três seções, 4x4 acima."""
    return "4x2" if secoes <= 3 else "4x4"


def _cortes(raio, secoes):
    """Linhas que dividem o círculo em ``secoes`` partes iguais, com a linha do símbolo no meio de uma delas."""
    if secoes < 2:
        return []
    if secoes == 2:  # um corte só, atravessando o círculo
        return [("linha", 0, -raio, 0, raio)]
    angulos = [math.radians(180.0 / secoes + 360.0 / secoes * k) for k in range(secoes)]
    return [("linha", 0, 0, raio * math.cos(a), raio * math.sin(a)) for a in angulos]


def geometria_interruptor(tipo, tamanho=1.0, secoes=1, fixacao="Centro", raio=None, linha=None):
    """Primitivas do interruptor, as mesmas do objeto Switch: círculo e linha saindo da borda.

    O paralelo tem uma linha a mais, e o intermediário duas. O círculo é cortado
    pelo número de seções (NBR 5444): ao meio com duas, em três setores com
    três... Com ``tamanho`` 200 dá o desenho do interruptor padrão (raio 80,
    linha de 40).

    Args:
        secoes: interruptores na mesma caixa (1 a ``MAXIMO_SECOES``).
        fixacao: 'Centro', com a origem no centro do círculo e a linha para +x;
            'Linha', com a origem na ponta da linha (a parede) e o círculo para +x (o ambiente).
        raio, linha: medidas do símbolo; None usa as proporções de ``tamanho``.
    """
    raio = 0.4 * tamanho if raio is None else raio
    linha = 0.2 * tamanho if linha is None else linha
    afastamento = raio * 0.2
    primitivas = [("circulo", 0, 0, raio)]
    if linha > 0:
        deslocamentos = {"Paralelo": [afastamento], "Intermediário": [afastamento, -afastamento]}.get(tipo, [])
        primitivas += [("linha", raio, dy, raio + linha, dy) for dy in [0] + deslocamentos]
    primitivas += _cortes(raio, int(secoes))
    if fixacao != "Linha":
        return primitivas
    ponta = raio + max(linha, 0)  # espelha o desenho e leva a ponta da linha para a origem
    return [("circulo", ponta, 0, raio) if p[0] == "circulo" else ("linha", ponta - p[1], p[2], ponta - p[3], p[4])
            for p in primitivas]


# Sigla do tipo, escrita ao lado do círculo: simples, paralelo e four-way.
SIGLAS_INTERRUPTOR = {"Simples": "S", "Paralelo": "P", "Intermediário": "FW"}
# Traços das letras: (largura, [polilinhas]), com altura 1.
_LETRAS = {
    "S": (0.6, [[(0.6, 0.85), (0.45, 1), (0.15, 1), (0, 0.85), (0, 0.65), (0.6, 0.35), (0.6, 0.15), (0.45, 0),
                 (0.15, 0), (0, 0.15)]]),
    "P": (0.6, [[(0, 0), (0, 1), (0.45, 1), (0.6, 0.85), (0.6, 0.62), (0.45, 0.47), (0, 0.47)]]),
    "F": (0.55, [[(0, 0), (0, 1), (0.55, 1)], [(0, 0.52), (0.42, 0.52)]]),
    "W": (0.8, [[(0, 1), (0.2, 0), (0.4, 0.7), (0.6, 0), (0.8, 1)]]),
}
_ESPACO_LETRAS = 0.2


def sigla_interruptor(tipo, tamanho=1.0, fixacao="Centro", angulo=0.0, raio=None, linha=None):
    """Linhas com a sigla do tipo (S, P ou FW), depois do círculo, do lado oposto ao da linha do símbolo.

    Args:
        angulo: rotação do símbolo na planta [graus]: as letras giram ao contrário e ficam de pé.
        fixacao, raio, linha: como em ``geometria_interruptor``.
    """
    raio = 0.4 * tamanho if raio is None else raio
    linha = 0.2 * tamanho if linha is None else linha
    altura = raio * 0.75
    letras = [_LETRAS[letra] for letra in SIGLAS_INTERRUPTOR.get(tipo, "")]
    largura = sum(l for l, _ in letras) + _ESPACO_LETRAS * (len(letras) - 1)
    cosseno, seno = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    # Meia caixa da sigla na direção do símbolo, para ela não encostar no círculo.
    distancia = raio * 1.3 + altura / 2 * (abs(cosseno) * largura + abs(seno))
    cx = raio + max(linha, 0) + distancia if fixacao == "Linha" else -distancia

    def ponto(x, y):
        x, y = (x - largura / 2) * altura, (y - 0.5) * altura
        return cx + x * cosseno + y * seno, y * cosseno - x * seno

    linhas, inicio = [], 0.0
    for largura_letra, polilinhas in letras:
        for pontos in polilinhas:
            for (x1, y1), (x2, y2) in zip(pontos, pontos[1:]):
                linhas.append(("linha", *ponto(inicio + x1, y1), *ponto(inicio + x2, y2)))
        inicio += largura_letra + _ESPACO_LETRAS
    return linhas


# Traços dos números e das letras minúsculas do texto dentro dos símbolos: altura 1, com descendentes até -0.25.
_O = [(0.15, 0), (0, 0.15), (0, 0.45), (0.15, 0.6), (0.35, 0.6), (0.5, 0.45), (0.5, 0.15), (0.35, 0), (0.15, 0)]
_TRACOS = {
    "0": (0.6, [[(0.18, 0), (0, 0.2), (0, 0.8), (0.18, 1), (0.42, 1), (0.6, 0.8), (0.6, 0.2), (0.42, 0), (0.18, 0)]]),
    "1": (0.35, [[(0, 0.75), (0.35, 1), (0.35, 0)]]),
    "2": (0.6, [[(0, 0.8), (0.17, 1), (0.43, 1), (0.6, 0.83), (0.6, 0.62), (0, 0), (0.6, 0)]]),
    "3": (0.6, [[(0, 1), (0.6, 1), (0.27, 0.6), (0.43, 0.6), (0.6, 0.43), (0.6, 0.17), (0.43, 0), (0.17, 0), (0, 0.15)]]),
    "4": (0.6, [[(0.45, 0), (0.45, 1), (0, 0.32), (0.6, 0.32)]]),
    "5": (0.6, [[(0.55, 1), (0.05, 1), (0, 0.55), (0.4, 0.62), (0.6, 0.45), (0.6, 0.18), (0.42, 0), (0.15, 0), (0, 0.14)]]),
    "6": (0.6, [[(0.52, 1), (0.2, 0.75), (0, 0.4), (0, 0.18), (0.18, 0), (0.42, 0), (0.6, 0.18), (0.6, 0.38),
                 (0.42, 0.56), (0.18, 0.56), (0, 0.4)]]),
    "7": (0.6, [[(0, 1), (0.6, 1), (0.2, 0)]]),
    "8": (0.6, [[(0.18, 0.54), (0.03, 0.68), (0.03, 0.86), (0.18, 1), (0.42, 1), (0.57, 0.86), (0.57, 0.68), (0.42, 0.54),
                 (0.18, 0.54), (0, 0.38), (0, 0.17), (0.18, 0), (0.42, 0), (0.6, 0.17), (0.6, 0.38), (0.42, 0.54)]]),
    "9": (0.6, [[(0.08, 0), (0.4, 0.25), (0.6, 0.6), (0.6, 0.82), (0.42, 1), (0.18, 1), (0, 0.82), (0, 0.62),
                 (0.18, 0.44), (0.42, 0.44), (0.6, 0.6)]]),
    "a": (0.5, [_O, [(0.5, 0.6), (0.5, 0)]]),
    "b": (0.5, [_O, [(0, 1), (0, 0)]]),
    "c": (0.45, [[(0.45, 0.5), (0.33, 0.6), (0.15, 0.6), (0, 0.45), (0, 0.15), (0.15, 0), (0.33, 0), (0.45, 0.1)]]),
    "d": (0.5, [_O, [(0.5, 1), (0.5, 0)]]),
    "e": (0.5, [[(0, 0.32), (0.5, 0.32), (0.5, 0.45), (0.35, 0.6), (0.15, 0.6), (0, 0.45), (0, 0.15), (0.15, 0),
                 (0.35, 0), (0.48, 0.1)]]),
    "f": (0.4, [[(0.4, 1), (0.28, 1), (0.15, 0.85), (0.15, 0)], [(0, 0.6), (0.37, 0.6)]]),
    "g": (0.5, [_O, [(0.5, 0.6), (0.5, -0.1), (0.35, -0.25), (0.05, -0.25)]]),
    "h": (0.5, [[(0, 1), (0, 0)], [(0, 0.42), (0.18, 0.6), (0.35, 0.6), (0.5, 0.45), (0.5, 0)]]),
    "i": (0.1, [[(0.05, 0.6), (0.05, 0)], [(0.05, 0.85), (0.05, 0.95)]]),
    "j": (0.3, [[(0.25, 0.6), (0.25, -0.1), (0.1, -0.25), (0, -0.25)], [(0.25, 0.85), (0.25, 0.95)]]),
    "k": (0.45, [[(0, 1), (0, 0)], [(0.42, 0.6), (0, 0.22)], [(0.15, 0.36), (0.45, 0)]]),
    "l": (0.2, [[(0, 1), (0, 0.12), (0.12, 0), (0.2, 0)]]),
    "m": (0.75, [[(0, 0.6), (0, 0)], [(0, 0.45), (0.15, 0.6), (0.25, 0.6), (0.37, 0.47), (0.37, 0)],
                 [(0.37, 0.45), (0.52, 0.6), (0.62, 0.6), (0.75, 0.47), (0.75, 0)]]),
    "n": (0.5, [[(0, 0.6), (0, 0)], [(0, 0.42), (0.18, 0.6), (0.35, 0.6), (0.5, 0.45), (0.5, 0)]]),
    "o": (0.5, [_O]),
    "p": (0.5, [_O, [(0, 0.6), (0, -0.25)]]),
    "q": (0.5, [_O, [(0.5, 0.6), (0.5, -0.25)]]),
    "r": (0.35, [[(0, 0.6), (0, 0)], [(0, 0.4), (0.18, 0.6), (0.35, 0.6)]]),
    "s": (0.45, [[(0.43, 0.52), (0.32, 0.6), (0.13, 0.6), (0.02, 0.5), (0.02, 0.4), (0.13, 0.32), (0.32, 0.28), (0.45, 0.2),
                  (0.45, 0.1), (0.32, 0), (0.12, 0), (0, 0.08)]]),
    "t": (0.38, [[(0.13, 0.9), (0.13, 0.12), (0.25, 0), (0.38, 0)], [(0, 0.6), (0.36, 0.6)]]),
    "u": (0.5, [[(0, 0.6), (0, 0.15), (0.15, 0), (0.32, 0), (0.5, 0.18)], [(0.5, 0.6), (0.5, 0)]]),
    "v": (0.5, [[(0, 0.6), (0.25, 0), (0.5, 0.6)]]),
    "w": (0.75, [[(0, 0.6), (0.18, 0), (0.37, 0.5), (0.57, 0), (0.75, 0.6)]]),
    "x": (0.45, [[(0, 0.6), (0.45, 0)], [(0.45, 0.6), (0, 0)]]),
    "y": (0.5, [[(0, 0.6), (0.25, 0)], [(0.5, 0.6), (0.15, -0.25), (0, -0.25)]]),
    "z": (0.45, [[(0, 0.6), (0.45, 0.6), (0, 0), (0.45, 0)]]),
    ",": (0.15, [[(0.15, 0.1), (0.15, 0), (0, -0.17)]]),
    ".": (0.1, [[(0.05, 0), (0.05, 0.1)]]),
    "-": (0.4, [[(0, 0.4), (0.4, 0.4)]]),
    "+": (0.4, [[(0, 0.4), (0.4, 0.4)], [(0.2, 0.2), (0.2, 0.6)]]),
    "/": (0.4, [[(0, 0), (0.4, 1)]]),
    "_": (0.5, [[(0, 0), (0.5, 0)]]),
    "#": (0.6, [[(0.12, 0), (0.24, 1)], [(0.36, 0), (0.48, 1)], [(0, 0.33), (0.56, 0.33)], [(0.04, 0.67), (0.6, 0.67)]]),
    "C": (0.6, [[(0.6, 0.8), (0.42, 1), (0.18, 1), (0, 0.8), (0, 0.2), (0.18, 0), (0.42, 0), (0.6, 0.2)]]),
}


def texto_em_tracos(texto, altura):
    """(largura, linhas) do texto desenhado com traços, a partir de (0, 0) na base da primeira letra.

    A maiúscula sem desenho sai minúscula, sem acento; o outro caractere sem desenho é ignorado.
    """
    linhas, x = [], 0.0
    sem_acento = unicodedata.normalize("NFD", str(texto))
    letras = [_TRACOS[c] for c in (c if c in _TRACOS else c.lower() for c in sem_acento) if c in _TRACOS]
    for largura, polilinhas in letras:
        for pontos in polilinhas:
            linhas += [("linha", (x + x1) * altura, y1 * altura, (x + x2) * altura, y2 * altura)
                       for (x1, y1), (x2, y2) in zip(pontos, pontos[1:])]
        x += largura + _ESPACO_LETRAS
    return (max(0.0, x - _ESPACO_LETRAS) * altura if letras else 0.0), linhas


# --- luminárias: círculo com a potência, o circuito e o comando dentro ------------------------------

LUZES = ("luz_teto", "arandela", "fluorescente", "embutida", "emergencia")
AMPLIACAO_LUZ = 2.0  # diâmetro do círculo / Tamanho: 8 mm em 1:50, para o texto de dentro ser legível
# Campos do texto em raios: (x do meio, y da base, altura, meia largura disponível)
_CAMPO_POTENCIA = (0.0, 0.17, 0.5, 0.62)
_CAMPO_CIRCUITO = (-0.4, -0.62, 0.44, 0.3)
_CAMPO_COMANDO = (0.36, -0.6, 0.5, 0.26)
_CAMPO_CIRCUITO_SOZINHO = (0.0, -0.67, 0.5, 0.62)


_HASTE_DA_ARANDELA = 0.25  # raios, da parede ao círculo


def _contorno_da_luz(simbolo):
    """Linhas de cada tipo em volta do círculo, em raios, a partir do ponto de inserção."""
    def simetricas(*linhas):
        """Cada linha e a espelhada nos dois eixos, sem repetir."""
        todas = [("linha", sx * x1, sy * y1, sx * x2, sy * y2) for x1, y1, x2, y2 in linhas for sx in (1, -1) for sy in (1, -1)]
        return list(dict.fromkeys(todas))
    if simbolo == "arandela":  # presa à parede por uma haste
        return [("linha", -0.6, 0.0, 0.6, 0.0), ("linha", 0.0, 0.0, 0.0, _HASTE_DA_ARANDELA)]
    if simbolo == "embutida":  # dentro do quadrado do forro
        return _retangulo(-1.0, -1.0, 1.0, 1.0)
    if simbolo == "fluorescente":  # no meio da barra da luminária
        meia, ponta = 0.35, 1.7
        return simetricas((math.sqrt(1 - meia ** 2), meia, ponta, meia)) + [
            ("linha", ponta, -meia, ponta, meia), ("linha", -ponta, -meia, -ponta, meia)]
    if simbolo == "emergencia":  # no retângulo com as diagonais
        lado = 1.35
        diagonal = math.hypot(lado, 1.0)
        return _retangulo(-lado, -1.0, lado, 1.0) + simetricas((lado / diagonal, 1.0 / diagonal, lado, 1.0))
    return []


def centro_da_luz(simbolo, diametro):
    """(x, y) do centro do círculo no sistema do símbolo: o ponto de inserção ou, na arandela, afastado da parede."""
    return (0.0, (1.0 + _HASTE_DA_ARANDELA) * diametro / 2.0) if simbolo == "arandela" else (0.0, 0.0)


def borda_da_luz(simbolo, diametro, angulo=0.0):
    """Distância do centro do círculo à borda direita do desenho na planta, com o símbolo girado ``angulo`` graus."""
    raio, (cx, cy) = diametro / 2.0, centro_da_luz(simbolo, diametro)
    cosseno, seno = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    pontos = [(x * raio - cx, y * raio - cy) for _, x1, y1, x2, y2 in _contorno_da_luz(simbolo) for x, y in ((x1, y1), (x2, y2))]
    na_altura = [x * cosseno - y * seno for x, y in pontos]
    return max([raio] + na_altura)


def ampliacao(simbolo):
    """Quantas vezes o desenho na planta é maior que o ``Tamanho`` do ponto (as luminárias levam texto dentro)."""
    return AMPLIACAO_LUZ if simbolo in LUZES else 1.0


def texto_da_potencia(potencia_va):
    """'100', '12,5'; '' sem potência."""
    return f"{round(float(potencia_va or 0), 1):g}".replace(".", ",") if potencia_va else ""


def geometria_luz(diametro, potencia="", circuito="", comando="", angulo=0.0, simbolo="luz_teto"):
    """Luminária: círculo dividido, com a potência em cima e, embaixo, o circuito e a letra do comando.

    Args:
        potencia, circuito, comando: textos; sem comando, o circuito fica no meio.
        angulo: rotação do símbolo na planta [graus]: o círculo dividido e os textos giram ao contrário e
            ficam de pé; o contorno do tipo acompanha o símbolo.
        simbolo: um de ``LUZES``.
    Returns:
        Primitivas: o círculo, a linha do meio, o contorno do tipo e os dados.
    """
    raio = diametro / 2.0
    potencia, circuito, comando = (str(t or "").strip() for t in (potencia, circuito, comando))
    linhas = [("linha", -raio, 0.0, raio, 0.0)]
    if comando:
        linhas.append(("linha", 0.0, 0.0, 0.0, -raio))
    for texto, campo in ((potencia, _CAMPO_POTENCIA), (circuito, _CAMPO_CIRCUITO if comando else _CAMPO_CIRCUITO_SOZINHO),
                         (comando, _CAMPO_COMANDO)):
        meio, base, altura, meia_largura = (v * raio for v in campo)
        largura, _ = texto_em_tracos(texto, altura)
        if not largura:
            continue
        reducao = min(1.0, 2 * meia_largura / largura)  # texto comprido: letras menores
        largura, tracos = texto_em_tracos(texto, altura * reducao)
        dx, dy = meio - largura / 2.0, base + altura * (1 - reducao) / 2.0
        linhas += [("linha", x1 + dx, y1 + dy, x2 + dx, y2 + dy) for _, x1, y1, x2, y2 in tracos]
    cosseno, seno = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    if angulo:
        linhas = [("linha", x1 * cosseno + y1 * seno, y1 * cosseno - x1 * seno, x2 * cosseno + y2 * seno,
                   y2 * cosseno - x2 * seno) for _, x1, y1, x2, y2 in linhas]
    cx, cy = centro_da_luz(simbolo, diametro)
    linhas = [("linha", x1 + cx, y1 + cy, x2 + cx, y2 + cy) for _, x1, y1, x2, y2 in linhas]
    contorno = [("linha", *(v * raio for v in linha[1:])) for linha in _contorno_da_luz(simbolo)]
    return [("circulo", cx, cy, raio), linhas[0]] + contorno + linhas[1:]


def fundos(primitivas):
    """Contornos fechados do símbolo, pintados de branco embaixo dos traços: a linha do eletroduto, que chega à
    caixa, não aparece dentro dele. As linhas soltas (a que prende à parede, setas) ficam sem fundo.

    Returns:
        [("circulo", x, y, raio) ou ("poligono", [(x, y), ...])], sem os que ficam dentro de outro.
    """
    achados, k = [], 0
    while k < len(primitivas):
        p = primitivas[k]
        poligono = None
        if p[0] == "circulo":
            achados.append(tuple(p))
        elif p[0] == "arco" and _tem_corda(p, primitivas):
            angulos = [math.radians(p[4] + (p[5] - p[4]) * n / 36.0) for n in range(37)]
            achados.append(("poligono", [(p[1] + p[3] * math.cos(a), p[2] + p[3] * math.sin(a)) for a in angulos]))
        elif p[0] == "linha":
            poligono = _poligono(primitivas[k:k + 3], 3) or _poligono(primitivas[k:k + 4], 4)
            if poligono:
                achados.append(("poligono", poligono))
        k += len(poligono) if poligono else 1
    caixas = [_caixa_do_fundo(f) for f in achados]
    return [f for i, f in enumerate(achados)
            if not any(_dentro(caixas[i], c) and (c != caixas[i] or j < i) for j, c in enumerate(caixas) if j != i)]


def _igual(a, b):
    return math.dist(a, b) <= 1e-6 * (1 + abs(a[0]) + abs(a[1]))


def _tem_corda(arco, primitivas):
    """Se uma linha do símbolo fecha o arco de meia volta, passando pelas duas pontas dele."""
    _, cx, cy, raio, inicio, fim = arco
    if abs(fim - inicio - 180.0) > 1e-6:
        return False
    pontas = [(cx + raio * math.cos(math.radians(a)), cy + raio * math.sin(math.radians(a))) for a in (inicio, fim)]
    return any(p[0] == "linha" and all(abs(math.dist(p[1:3], q) + math.dist(q, p[3:5]) - math.dist(p[1:3], p[3:5]))
                                       <= 1e-6 * (1 + raio) for q in pontas) for p in primitivas)


def _poligono(linhas, lados):
    """Vértices, em ordem, se as linhas dadas (em qualquer sentido) fecham um polígono; senão None."""
    if len(linhas) < lados or any(p[0] != "linha" for p in linhas):
        return None
    sobram = [(p[1:3], p[3:5]) for p in linhas[1:]]
    pontos = [linhas[0][1:3], linhas[0][3:5]]
    while sobram:
        proxima = next((s for s in sobram if _igual(s[0], pontos[-1]) or _igual(s[1], pontos[-1])), None)
        if proxima is None:
            return None
        sobram.remove(proxima)
        pontos.append(proxima[1] if _igual(proxima[0], pontos[-1]) else proxima[0])
    return pontos[:-1] if _igual(pontos[0], pontos[-1]) else None


def _caixa_do_fundo(fundo):
    if fundo[0] == "circulo":
        return limites_de([fundo])
    xs, ys = zip(*fundo[1])
    return min(xs), min(ys), max(xs), max(ys)


def _dentro(a, b):
    folga = 1e-6 * (1 + abs(b[2] - b[0]))
    return a[0] >= b[0] - folga and a[1] >= b[1] - folga and a[2] <= b[2] + folga and a[3] <= b[3] + folga


def limites_de(primitivas):
    """Caixa envolvente de uma lista de primitivas: (xmin, ymin, xmax, ymax)."""
    xs, ys = [], []
    for primitiva in primitivas:
        if primitiva[0] == "linha":
            xs += [primitiva[1], primitiva[3]]
            ys += [primitiva[2], primitiva[4]]
        else:  # círculo ou arco: usa o círculo inteiro, que é o pior caso
            _, cx, cy, raio = primitiva[:4]
            xs += [cx - raio, cx + raio]
            ys += [cy - raio, cy + raio]
    return min(xs), min(ys), max(xs), max(ys)


def limites(simbolo, tamanho=1.0):
    """Caixa envolvente do símbolo do catálogo: (xmin, ymin, xmax, ymax)."""
    return limites_de(geometria(simbolo, tamanho))


def textos_do_sinal(simbolo, ux, uy, tamanho, altura_fio, fios):
    """Lugar do texto e da fiação de um dos ``SINAIS``, no ambiente e fora do desenho; None nos outros símbolos.

    Args:
        ux, uy: direção do ambiente na planta (o +x do símbolo).
        tamanho: do símbolo; o texto tem 0,45 dele de altura.
        altura_fio, fios: altura dos traços e número de condutores (``core.simbologia.fiacao``).
    Returns:
        ((x, y, alinhamento) da base do texto, (x, y) do começo da linha da fiação), a partir do ponto de inserção.
    """
    if simbolo not in SINAIS:
        return None
    t, meia, alcance = float(tamanho), SINAIS[simbolo]["meia_largura"], SINAIS[simbolo]["alcance"]
    if abs(ux) >= abs(uy):  # parede na vertical: texto embaixo do símbolo, fiação na frente dele
        y, x = -(meia + 0.6) * t, (alcance + 0.1) * t
        if ux < 0:
            return (-0.2 * t, y, "Right"), (-x - altura_fio / 2.0 * (fios + 1), 0.0)
        return (0.2 * t, y, "Left"), (x, 0.0)
    x = (meia + 0.2) * t  # parede na horizontal: os dois ao lado do símbolo, a fiação mais longe da parede
    if uy > 0:
        return (x, 0.1 * t, "Left"), (x, 0.7 * t + altura_fio / 2.0)
    return (x, -0.55 * t, "Left"), (x, -0.75 * t - altura_fio / 2.0)


def posicao_da_caixa(simbolo):
    """Onde fica o volume 3D da caixa em relação ao ponto de inserção.

    - 'parede': tomadas de parede, campainha, cigarra e botão de campainha. O ponto de inserção é a face da parede (onde
      o traço do triângulo encosta) e a caixa entra na parede, para trás do
      triângulo, que aponta para o ambiente (+x do símbolo).
    - 'piso': tomada de piso, com o topo da caixa no piso.
    - 'centro': os outros símbolos, com a caixa centrada no ponto.
    """
    dados = CATALOGO.get(simbolo)
    if simbolo in SINAIS:
        return "parede"
    if dados is None or dados["categoria"] != TOMADA:
        return "centro"
    return "piso" if simbolo == "tomada_piso" else "parede"


def caixa_local(posicao, largura, profundidade, altura):
    """Canto e medidas da caixa no sistema do símbolo, com z a partir da cota da caixa.

    Args:
        posicao: de ``posicao_da_caixa``.
        largura, profundidade, altura: medidas da caixa [mm]; na parede, a
            largura corre ao longo da parede (y do símbolo) e a profundidade
            entra nela (−x).
    Returns:
        (x, y, z, comprimento em x, comprimento em y, comprimento em z) [mm].
    """
    largura, profundidade, altura = float(largura), float(profundidade), float(altura)
    if posicao == "parede":
        return (-profundidade, -largura / 2, -altura / 2, profundidade, largura, altura)
    if posicao == "piso":
        return (-largura / 2, -profundidade / 2, -altura, largura, profundidade, altura)
    return (-largura / 2, -profundidade / 2, -altura / 2, largura, profundidade, altura)

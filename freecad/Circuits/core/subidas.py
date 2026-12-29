"""Subida vertical entre pavimentos: eletroduto, eletrocalha ou busway, de um pavimento a outro.

O usuário escolhe o tipo, o pavimento de origem e o de destino e a altura de saída e de
chegada (do piso de cada um); a subida vai, num ponto da planta, da cota de saída à de
chegada. Daqui saem:

- ``trecho``: as cotas, o comprimento, as lajes atravessadas e o papel de cada pavimento
  (no de baixo ela sobe pelo teto, no de cima chega pelo piso, nos do meio só passa), com
  os mesmos níveis dos símbolos de ``core.verticais``;
- ``simbolo``: o desenho em planta de cada pavimento (eletroduto com círculo duplo,
  eletrocalha e busway com a seção e as duas diagonais) e o texto
  (``Ø1" sobe ao 3º Pavimento 8,80 m``, ``BW 630 A passa (Térreo → 3º Pavimento)``);
- ``pecas_3d``: os sólidos (tubos lado a lado, perfil U da eletrocalha, invólucro do busway com
  as emendas) e uma barreira corta-fogo em cada laje atravessada;
- ``materiais``: metros verticais de eletroduto (para os quantitativos, como as outras
  verticais) e os componentes (luvas, abraçadeiras, eletrocalha com curvas, emendas e suportes
  de parede, busway com emendas e suportes, selagem ou barreira corta-fogo por laje).

Comprimentos em mm; nos materiais e nos textos, em m.
"""
import math

from freecad.Circuits.core import bandejas
from freecad.Circuits.core import centro_medicao
from freecad.Circuits.core import pecas_eletroduto
from freecad.Circuits.core import verticais
from freecad.Circuits.core.tables.eletrodutos import DIAMETROS_EXTERNOS

ELETRODUTO, ELETROCALHA, BUSWAY = "Eletroduto", "Eletrocalha", "Busway"
TIPOS = (ELETRODUTO, ELETROCALHA, BUSWAY)
PASTA_DO_TIPO = {ELETRODUTO: "eletrodutos", ELETROCALHA: "bandejas", BUSWAY: "busway"}
DIAMETROS = list(DIAMETROS_EXTERNOS)
TIPOS_ELETRODUTO = pecas_eletroduto.TIPOS
MATERIAIS = pecas_eletroduto.MATERIAIS
TIPOS_ELETROCALHA = list(bandejas.TIPOS)
CORRENTES = [str(c) for c in centro_medicao.CORRENTES_BUSWAY]

PADROES = {
    "Tipo": ELETRODUTO, "AlturaSaida": 0.0, "AlturaChegada": 2800.0,
    "DiametroEletroduto": "1", "TipoEletroduto": "Rígido", "MaterialEletroduto": "PVC", "Quantidade": 1,
    "TipoEletrocalha": bandejas.TIPO_PADRAO, "LarguraEletrocalha": float(bandejas.LARGURA_PADRAO_MM),
    "AbaEletrocalha": float(bandejas.ABA_PADRAO_MM), "Corrente": "630",
}
AFASTAMENTO_ELETRODUTOS_MM = 20.0  # entre os tubos lado a lado
ESPESSURA_CHAPA_MM = 3.0  # chapa da eletrocalha no 3D
EMENDA_BUSWAY_MM = 80.0  # altura da junção do busway no 3D
FOLGA_EMENDA_MM = 10.0
FOLGA_CORTA_FOGO_MM = 100.0  # a barreira passa disto da seção em cada lado
ESPESSURA_CORTA_FOGO_MM = 50.0
TAMANHO_SIMBOLO = verticais.TAMANHO_PADRAO
ALTURA_TEXTO = 120.0
SELAGEM = "Selagem corta-fogo da passagem na laje"
CORES = {"eletroduto": (0.55, 0.55, 0.6), "eletrocalha": (0.72, 0.74, 0.78), "busway": (0.85, 0.62, 0.2),
         "emenda": (0.45, 0.32, 0.12), "corta_fogo": (0.85, 0.15, 0.1)}


def _numero(valor):
    return f"{float(valor):.2f}".replace(".", ",")


def pavimentos_do_texto(linhas, separador="|"):
    """['Térreo|0', '1º Pavimento|3000'] -> [(nome, cota)]; linhas inválidas são ignoradas."""
    lista = []
    for linha in linhas or []:
        nome, _, cota = str(linha).rpartition(separador)
        try:
            lista.append((nome, float(cota)))
        except ValueError:
            continue
    return lista


def pavimentos_em_texto(pavimentos, separador="|"):
    return [f"{nome}{separador}{float(cota):g}" for nome, cota in pavimentos]


def origem_e_destino_iniciais(pavimentos, ativo=None):
    """Origem no pavimento ativo (ou no mais baixo) e destino no de cima dele (no último, o de baixo)."""
    nomes = [nome for nome, _ in sorted(pavimentos, key=lambda p: p[1])]
    if not nomes:
        return "", ""
    origem = ativo if ativo in nomes else nomes[0]
    i = nomes.index(origem)
    destino = nomes[i + 1] if i + 1 < len(nomes) else nomes[max(0, i - 1)]
    return origem, destino


def trecho(pavimentos, origem, destino, altura_saida, altura_chegada):
    """Cotas e papéis da subida.

    Args:
        pavimentos: [(nome, cota do piso [mm])] do projeto.
        origem, destino: nomes dos pavimentos (podem ser o mesmo; o destino pode estar abaixo).
        altura_saida: altura da saída a partir do piso da origem [mm].
        altura_chegada: altura da chegada a partir do piso do destino [mm].
    Returns:
        {'base' (cota do piso do pavimento mais baixo, onde fica o objeto), 'z0', 'z1' (de baixo para
        cima, a partir da base), 'comprimento' [mm], 'lajes' [(nome, z a partir da base)] dos pisos
        atravessados, 'papeis' [{'pavimento', 'cota', 'nivel', 'sentido', 'destino', 'origem'}] de
        baixo para cima, 'sobe' (o destino está acima da origem)}.
    Raises:
        ValueError: pavimento desconhecido ou subida sem altura.
    """
    cotas = {nome: float(cota) for nome, cota in pavimentos}
    for nome in (origem, destino):
        if nome not in cotas:
            raise ValueError(f"O pavimento {nome!r} não existe no projeto.")
    z_saida = cotas[origem] + float(altura_saida)
    z_chegada = cotas[destino] + float(altura_chegada)
    if abs(z_chegada - z_saida) < 1.0:
        raise ValueError("A saída e a chegada estão na mesma cota: a subida não tem altura.")
    sobe = z_chegada > z_saida
    baixo_nome, cima_nome = (origem, destino) if sobe else (destino, origem)
    if cotas[baixo_nome] > cotas[cima_nome]:  # alturas que invertem a ordem dos pisos
        baixo_nome, cima_nome = cima_nome, baixo_nome
    base = cotas[baixo_nome]
    z_min, z_max = min(z_saida, z_chegada), max(z_saida, z_chegada)
    lajes = [(nome, cota - base) for nome, cota in sorted(cotas.items(), key=lambda i: i[1]) if z_min < cota < z_max]
    entre = [(nome, cota) for nome, cota in sorted(cotas.items(), key=lambda i: i[1])
             if cotas[baixo_nome] <= cota <= cotas[cima_nome]]
    papeis = []
    if baixo_nome == cima_nome:
        papeis.append({"pavimento": baixo_nome, "cota": base, "nivel": verticais.PAVIMENTO,
                       "sentido": "sobe" if sobe else "desce", "destino": cima_nome, "origem": baixo_nome})
    else:
        for nome, cota in entre:
            if nome == baixo_nome:
                papel = {"nivel": verticais.TETO, "sentido": "sobe", "destino": cima_nome}
            elif nome == cima_nome:
                papel = {"nivel": verticais.PISO, "sentido": "desce", "destino": baixo_nome}
            else:
                papel = {"nivel": verticais.PASSA, "sentido": "sobe_desce", "destino": cima_nome}
            papeis.append(dict(papel, pavimento=nome, cota=cota, origem=baixo_nome))
    return {"base": base, "z0": z_min - base, "z1": z_max - base, "comprimento": z_max - z_min, "lajes": lajes,
            "papeis": papeis, "sobe": sobe}


def secao(dados):
    """Medidas da seção em planta: eletroduto (raio externo, quantidade); eletrocalha e busway
    (largura, profundidade) [mm]."""
    tipo = dados["Tipo"]
    if tipo == ELETRODUTO:
        externo = DIAMETROS_EXTERNOS.get(str(dados["DiametroEletroduto"]), DIAMETROS_EXTERNOS["1"])
        return {"raio": externo / 2.0, "quantidade": max(1, int(dados.get("Quantidade", 1)))}
    if tipo == ELETROCALHA:
        return {"largura": float(dados["LarguraEletrocalha"]), "profundidade": float(dados["AbaEletrocalha"])}
    largura, profundidade = centro_medicao.secao_busway(int(dados["Corrente"]))
    return {"largura": float(largura), "profundidade": float(profundidade)}


def descricao(dados):
    """'Ø1"', '3 × Ø1"', 'EL 200x50', 'LT 300x100' ou 'BW 630 A'."""
    tipo = dados["Tipo"]
    if tipo == ELETRODUTO:
        quantidade = max(1, int(dados.get("Quantidade", 1)))
        nominal = f'Ø{dados["DiametroEletroduto"]}"'
        return f"{quantidade} × {nominal}" if quantidade > 1 else nominal
    if tipo == ELETROCALHA:
        sigla = verticais.SIGLA_BANDEJA.get(dados["TipoEletrocalha"], "EL")
        return f'{sigla} {float(dados["LarguraEletrocalha"]):g}x{float(dados["AbaEletrocalha"]):g}'
    return f'BW {int(dados["Corrente"])} A'


def texto(dados, papel, comprimento_mm):
    """Texto do símbolo no pavimento do papel."""
    nome = descricao(dados)
    if papel["nivel"] == verticais.TETO:
        return f"{nome} sobe ao {papel['destino']} {_numero(comprimento_mm / 1000.0)} m"
    if papel["nivel"] == verticais.PISO:
        return f"{nome} desce ao {papel['destino']} {_numero(comprimento_mm / 1000.0)} m"
    if papel["nivel"] == verticais.PASSA:
        return f"{nome} passa ({papel['origem']} → {papel['destino']})"
    return f"{nome} {verticais.SENTIDOS[papel['sentido']]} {_numero(comprimento_mm / 1000.0)} m"


def simbolo(dados, papel, comprimento_mm, angulo=0.0, tamanho=TAMANHO_SIMBOLO):
    """Desenho em planta no pavimento do papel, centrado no ponto da subida.

    Returns:
        {'linhas', 'circulos', 'textos' [(x, y, texto, altura, ângulo)]}, como os de ``services.prumadas``.
    """
    item = {"nivel": papel["nivel"], "sentido": papel["sentido"]}
    s = secao(dados)
    if dados["Tipo"] == ELETRODUTO:
        item["tipo"] = "eletroduto"
    else:  # a seção em planta; o busway com o mesmo desenho da eletrocalha
        item.update(tipo="eletrocalha", largura=s["largura"], aba=s["profundidade"], angulo=float(angulo) + 90.0)
    desenho = verticais.simbolo(item, tamanho)
    x, y = desenho["texto"]
    return {"linhas": desenho["linhas"], "circulos": desenho["circulos"],
            "textos": [(x, y, texto(dados, papel, comprimento_mm), ALTURA_TEXTO, 0.0)]}


def _caixa(x0, y0, z0, dx, dy, dz, cor):
    return {"forma": "caixa", "origem": (x0, y0, z0), "dims": (dx, dy, dz), "cor_tipo": cor}


def pecas_3d(dados, t):
    """Sólidos da subida no sistema do objeto (x, y em planta, z a partir da base do trecho ``t``).

    A seção fica centrada no ponto de inserção; a eletrocalha tem o fundo em −y e as abas para +y
    (o giro do objeto orienta a seção), o busway é o invólucro com uma junção a cada 3 m.
    """
    z0, comprimento = t["z0"], t["comprimento"]
    s = secao(dados)
    pecas = []
    if dados["Tipo"] == ELETRODUTO:
        raio, n = s["raio"], s["quantidade"]
        passo = 2 * raio + AFASTAMENTO_ELETRODUTOS_MM
        for i in range(n):
            x = (i - (n - 1) / 2.0) * passo
            pecas.append({"forma": "cilindro", "origem": (x, 0.0, z0), "raio": raio, "comprimento": comprimento,
                          "eixo": (0.0, 0.0, 1.0), "cor_tipo": "eletroduto"})
        largura, profundidade = n * passo, 2 * raio
    elif dados["Tipo"] == ELETROCALHA:
        largura, profundidade, e = s["largura"], s["profundidade"], ESPESSURA_CHAPA_MM
        pecas += [_caixa(-largura / 2, -profundidade / 2, z0, largura, e, comprimento, "eletrocalha"),
                  _caixa(-largura / 2, -profundidade / 2 + e, z0, e, profundidade - e, comprimento, "eletrocalha"),
                  _caixa(largura / 2 - e, -profundidade / 2 + e, z0, e, profundidade - e, comprimento, "eletrocalha")]
    else:
        largura, profundidade = s["largura"], s["profundidade"]
        pecas.append(_caixa(-largura / 2, -profundidade / 2, z0, largura, profundidade, comprimento, "busway"))
        emendas, _ = centro_medicao.emendas_e_suportes(comprimento)
        f = FOLGA_EMENDA_MM
        for z in emendas:
            pecas.append(_caixa(-largura / 2 - f, -profundidade / 2 - f, z0 + z - EMENDA_BUSWAY_MM / 2,
                                largura + 2 * f, profundidade + 2 * f, EMENDA_BUSWAY_MM, "emenda"))
    f = FOLGA_CORTA_FOGO_MM
    for _, z in t["lajes"]:
        pecas.append(_caixa(-largura / 2 - f, -profundidade / 2 - f, z - ESPESSURA_CORTA_FOGO_MM / 2,
                            largura + 2 * f, profundidade + 2 * f, ESPESSURA_CORTA_FOGO_MM, "corta_fogo"))
    return pecas


def _item(grupo, item, especificacao, quantidade, unidade="un"):
    return {"item": item, "especificacao": especificacao, "quantidade": quantidade, "unidade": unidade, "grupo": grupo}


def materiais(dados, t):
    """Materiais da subida, contados no pavimento de baixo.

    Returns:
        (verticais de eletroduto [{'diametro', 'comprimento' m}], como as outras verticais dos
        quantitativos; componentes no formato de ``core.quadro.componentes``).
    """
    metros = t["comprimento"] / 1000.0
    lajes = len(t["lajes"])
    tipo = dados["Tipo"]
    if tipo == ELETRODUTO:
        n = max(1, int(dados.get("Quantidade", 1)))
        nominal = str(dados["DiametroEletroduto"])
        rigido = str(dados.get("TipoEletroduto", "Rígido")) == "Rígido"
        espec = pecas_eletroduto.especificacao({"diametro": nominal, "tipo": "Rígido" if rigido else "Flexível",
                                                "material": str(dados.get("MaterialEletroduto", "PVC"))})
        grupo = pecas_eletroduto.GRUPO
        itens = []
        if rigido:
            luvas = max(0, math.ceil(t["comprimento"] / pecas_eletroduto.COMPRIMENTO_BARRA_MM - 1e-9) - 1) * n
            itens.append(_item(grupo, pecas_eletroduto.LUVA, espec, luvas))
        abracadeiras = math.ceil(t["comprimento"] / pecas_eletroduto.ESPACO_ABRACADEIRA_MM - 1e-9) * n
        itens.append(_item(pecas_eletroduto.GRUPO_FIXACAO, "Abraçadeira tipo D", f'{nominal}", na prumada', abracadeiras))
        itens.append(_item(grupo, SELAGEM, f'{n} × Ø{nominal}"', lajes))
        return [{"diametro": nominal, "comprimento": round(metros * n, 3), "especificacao": espec}], [i for i in itens if i["quantidade"]]
    if tipo == ELETROCALHA:
        largura, aba = float(dados["LarguraEletrocalha"]), float(dados["AbaEletrocalha"])
        medida = bandejas.medida(largura, aba)
        nome = bandejas.nome_do_tipo(dados["TipoEletrocalha"])
        g, gs = bandejas.GRUPO, bandejas.GRUPO_SUPORTES
        emendas = max(0, math.ceil(t["comprimento"] / bandejas.COMPRIMENTO_BARRA_MM - 1e-9) - 1) + 2  # e nas curvas
        vao = bandejas.VAO_SUPORTE.get(dados["TipoEletrocalha"], bandejas.VAO_SUPORTE[bandejas.TIPO_PADRAO])
        itens = [
            _item(g, nome, f"{medida}, barras de 3 m (inclui {bandejas.PERDA_BANDEJA:.0%} de perdas)",
                  round(metros * (1 + bandejas.PERDA_BANDEJA), 2), "m"),
            _item(g, bandejas.CURVA_VERTICAL_INTERNA, f"{nome} {medida}", 1),
            _item(g, bandejas.CURVA_VERTICAL_EXTERNA, f"{nome} {medida}", 1),
            _item(g, "Emenda (par de talas)", medida, emendas),
            _item(gs, "Suporte de parede para trecho vertical", f"para largura {largura:g} mm",
                  max(1, math.ceil(t["comprimento"] / vao - 1e-9))),
            _item(g, SELAGEM, f"{nome} {medida}", lajes),
        ]
        return [], [i for i in itens if i["quantidade"]]
    trechos = [{"nominal": int(dados["Corrente"]), "horizontal": 0.0, "vertical": metros, "cotovelos": 0,
                "lajes": lajes}]
    return [], centro_medicao.materiais_do_busway(trechos)


def resumo(dados, t):
    """Linhas para a propriedade ``Resumo`` e para a janela."""
    linhas = [f"{descricao(dados)}: {_numero(t['comprimento'] / 1000.0)} m"
              f" ({'sobe' if t['sobe'] else 'desce'}, {len(t['lajes'])} laje(s) atravessada(s))"]
    for papel in t["papeis"]:
        linhas.append(f"{papel['pavimento']}: {texto(dados, papel, t['comprimento'])}")
    return linhas


# --- rota dos circuitos ---------------------------------------------------------------------------

TIPO_NA_REDE = {ELETRODUTO: "eletroduto", ELETROCALHA: "bandeja"}  # o busway é alimentador, fica de fora


def ligacao(dados, t, ponto, nome):
    """Ligação entre pavimentos para ``core.rede.Rede.construir``, ou None (busway).

    Em cada pavimento que a subida toca há um ponto (x, y) da rede, na altura de saída (no de
    baixo), de chegada (no de cima) ou no piso (nos do meio); os comprimentos entre eles somam o
    comprimento da subida.
    """
    tipo = TIPO_NA_REDE.get(dados["Tipo"])
    if tipo is None or len(t["papeis"]) < 2:
        return None
    z0, z1 = t["base"] + t["z0"], t["base"] + t["z1"]
    cotas = []
    for i, papel in enumerate(t["papeis"]):
        z = z0 if i == 0 else z1 if i == len(t["papeis"]) - 1 else min(max(papel["cota"], z0), z1)
        cotas.append(z)
    return {"nome": nome, "tipo": tipo,
            "pontos": [(p["pavimento"], (float(ponto[0]), float(ponto[1])), z - p["cota"])
                       for p, z in zip(t["papeis"], cotas)],
            "comprimentos": [b - a for a, b in zip(cotas, cotas[1:])]}


def grupos_de_pavimentos(nomes, ligacoes):
    """Pavimentos que precisam ser analisados juntos: [[nomes]] (cada um sozinho, se nenhuma subida o
    liga a outro), na ordem dos nomes."""
    pai = {nome: nome for nome in nomes}

    def raiz(nome):
        while pai[nome] != nome:
            pai[nome] = pai[pai[nome]]
            nome = pai[nome]
        return nome

    for lig in ligacoes:
        pavs = [p for p, _, _ in lig["pontos"] if p in pai]
        for a, b in zip(pavs, pavs[1:]):
            pai[raiz(a)] = raiz(b)
    grupos = {}
    for nome in nomes:
        grupos.setdefault(raiz(nome), []).append(nome)
    return list(grupos.values())

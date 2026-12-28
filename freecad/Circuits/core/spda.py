"""SPDA externo pela NBR 5419-3:2026 (e a frequência de descargas da NBR 5419-2), sem FreeCAD.

A partir do contorno da cobertura (polígono em planta), das cotas da cobertura e do terreno e da
nível de proteção (NP I a IV, a antiga classe do SPDA, chave ``classe``), ``dimensionar`` monta tudo o que o projeto precisa:

- **captação**: em malha (condutores no perímetro e malha de ``MALHA`` m dentro dele) ou por
  captores tipo Franklin posicionados pela esfera rolante (raio ``RAIO_ESFERA``), ligados ao
  perímetro; terminais aéreos nos cantos e ao longo da borda (``minicaptores``);
- **descidas**: em todos os cantos e, entre eles, a no máximo ``ESPACAMENTO_DESCIDAS`` m;
- **aterramento**: anel enterrado a ``AFASTAMENTO_ANEL_MM`` da fachada e ``PROFUNDIDADE_ANEL_MM`` de
  profundidade, com uma haste e uma caixa de inspeção em cada descida, e a verificação do raio
  equivalente do anel contra o comprimento mínimo l1 (``comprimento_minimo_eletrodo``);
- **frequência de descargas** Nd = Ng · Ad · Cd · 10⁻⁶ (área de exposição equivalente Ad);
- **alumínio em barra chata**: o SPDA de alumínio usa barra chata na captação e na descida até a
  ``ALTURA_TRANSICAO_MM``, onde um conector bimetálico passa para o cabo de cobre que desce ao anel (o
  alumínio não pode ser enterrado); conexões, fixação e códigos vêm de ``core.termotecnica``;
- os sólidos do 3D (``pecas_3d``), o desenho em planta (``desenho_2d``) e os materiais (``materiais``).

Comprimentos em mm nas posições; m nos textos, nas áreas (m²) e nos materiais.
"""
import math

from freecad.Circuits.core import termotecnica

NORMA = "NBR 5419:2026"
CLASSES = ("I", "II", "III", "IV")
RAIO_ESFERA = {"I": 20.0, "II": 30.0, "III": 45.0, "IV": 60.0}  # m
MALHA = {"I": 5.0, "II": 10.0, "III": 15.0, "IV": 20.0}  # lado da malha de captação [m]
ESPACAMENTO_DESCIDAS = {"I": 10.0, "II": 10.0, "III": 15.0, "IV": 20.0}  # m
MALHA_CAPTACAO, CAPTORES = "Malha de captação", "Captores (esfera rolante)"
METODOS = (MALHA_CAPTACAO, CAPTORES)
CAPTACAO, DESCIDA, ANEL, EQUIPOTENCIALIZACAO = "Captação", "Descida", "Anel de aterramento", "Equipotencialização"
FUNCOES_CONDUTOR = (CAPTACAO, DESCIDA, ANEL, EQUIPOTENCIALIZACAO)
_CHAVE_DA_FUNCAO = {CAPTACAO: "captacao", DESCIDA: "descida", ANEL: "aterramento"}
SECOES_CONDUTOR = ["16", "25", "35", "50", "70", "74", "80", "95", "120"]  # mm²
# Seções mínimas [mm²]: captação e descidas (Tabela 7) e aterramento (Tabela 8), cabo encordoado
# (alumínio em fita); a chave é o nome gravado nos projetos (``termotecnica.nome_do_material`` dá o da norma)
MATERIAIS = {
    "Cobre": {"captacao": 35, "descida": 35, "aterramento": 50, "aterramento_material": "Cobre nu"},
    "Alumínio": {"captacao": 70, "descida": 70, "aterramento": 50, "aterramento_material": "Cobre nu"},
    "Aço cobreado": {"captacao": 35, "descida": 35, "aterramento": 50, "aterramento_material": "Aço cobreado"},
    "Aço galvanizado a fogo": {"captacao": 50, "descida": 50, "aterramento": 74,
                               "aterramento_material": "Aço galvanizado a fogo"},
}
LOCALIZACAO = {  # fator de localização Cd (NBR 5419-2, anexo A)
    "Cercada por objetos mais altos": 0.25,
    "Cercada por objetos da mesma altura ou mais baixos": 0.5,
    "Isolada, sem outros objetos perto": 1.0,
    "Isolada no topo de uma colina ou morro": 2.0,
}
LOCAL_PADRAO = "Cercada por objetos da mesma altura ou mais baixos"
AFASTAMENTO_ANEL_MM = 1000.0  # o anel fica a pelo menos 1 m da fachada
PROFUNDIDADE_ANEL_MM = 500.0  # e a pelo menos 0,5 m de profundidade
COMPRIMENTO_HASTE_MM = 2400.0
ESPACAMENTO_MINICAPTORES_MM = 5000.0  # terminais aéreos ao longo da borda (regra da bancada)
ALTURA_MINICAPTOR_MM = 300.0
ALTURA_SEM_VENTO_MM = 1000.0  # acima disto, o captor vertical pede o dimensionamento ao vento (NBR 6123)
ALTURA_CAPTOR_MM = 3000.0  # mastro do captor acima da cobertura
ANGULO_CANTO = 30.0  # graus: vértices com desvio maior são cantos (recebem descida e terminal aéreo)
FIXADOR_A_CADA_MM = 1000.0  # na horizontal
FIXADOR_VERTICAL_MM = 1500.0  # na vertical ou inclinado
ALTURA_TRANSICAO_MM = 2500.0  # conector de medição: o eletroduto de 3 m vai dele até 0,5 m no solo
PROTECAO_DESCIDA_MM = 2500.0  # proteção mecânica da descida até esta altura do terreno
PERDA_CABO = 0.10
CAIXA_INSPECAO_MM = 300.0
PADROES = {
    "classe": "III", "metodo": MALHA_CAPTACAO, "material": "Cobre", "altura_captor": ALTURA_CAPTOR_MM,
    "minicaptores": True, "espacamento_minicaptores": ESPACAMENTO_MINICAPTORES_MM, "hastes": True,
    "comprimento_haste": COMPRIMENTO_HASTE_MM, "afastamento_anel": AFASTAMENTO_ANEL_MM,
    "profundidade_anel": PROFUNDIDADE_ANEL_MM, "resistividade": 500.0, "ng": 5.0, "local": LOCAL_PADRAO,
    "fixacao": termotecnica.PARAFUSO, "barra": termotecnica.NOMES_DAS_BARRAS[0],
}
GRUPO = "SPDA"
# propriedade do objeto ``SPDA`` -> chave de ``PADROES``
PROPRIEDADES = {"Classe": "classe", "Metodo": "metodo", "MaterialCondutor": "material", "AlturaCaptor": "altura_captor",
                "Minicaptores": "minicaptores", "EspacamentoMinicaptores": "espacamento_minicaptores",
                "Hastes": "hastes", "ComprimentoHaste": "comprimento_haste", "AfastamentoAnel": "afastamento_anel",
                "ProfundidadeAnel": "profundidade_anel", "Resistividade": "resistividade", "Ng": "ng",
                "Localizacao": "local", "FixacaoCondutor": "fixacao", "BarraChata": "barra"}
CORES = {"captacao": (0.75, 0.45, 0.2), "descida": (0.75, 0.45, 0.2), "anel": (0.55, 0.35, 0.15),
         "captor": (0.6, 0.6, 0.65), "minicaptor": (0.6, 0.6, 0.65), "haste": (0.45, 0.3, 0.15),
         "caixa": (0.45, 0.45, 0.45), "captacao_aluminio": (0.78, 0.8, 0.83), "descida_aluminio": (0.78, 0.8, 0.83),
         "conexao": (0.62, 0.64, 0.68), "inspecao": (0.35, 0.36, 0.38), "protecao": (0.2, 0.2, 0.2)}
CONEXAO_MM = 60.0  # lado do grampo de conexão no 3D
CAIXA_SUSPENSA_MM = (150.0, 100.0, 200.0)  # caixa de inspeção do conector de medição
RAIO_ELETRODUTO_MM = 16.0
RAIO_VISIVEL_MM = 4.0  # o cabo no 3D tem pelo menos este raio, para aparecer


def _br(valor, casas=2):
    return f"{float(valor):.{casas}f}".replace(".", ",")


# --- polígono ---------------------------------------------------------------------------------------

def area(poligono):
    """Área com sinal [mm²] (positiva no sentido anti-horário)."""
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(poligono, poligono[1:] + poligono[:1])) / 2.0


def perimetro(poligono):
    return sum(math.dist(a, b) for a, b in zip(poligono, poligono[1:] + poligono[:1]))


def normalizar(poligono):
    """Pontos [(x, y)] sem o último repetido nem pontos duplicados, no sentido anti-horário."""
    pontos = []
    for x, y in poligono:
        p = (float(x), float(y))
        if not pontos or math.dist(p, pontos[-1]) > 1.0:
            pontos.append(p)
    if len(pontos) > 1 and math.dist(pontos[0], pontos[-1]) <= 1.0:
        pontos.pop()
    if len(pontos) < 3 or abs(area(pontos)) < 1.0:
        raise ValueError("O contorno da cobertura precisa ser uma forma fechada com área (três vértices ou mais).")
    return pontos if area(pontos) > 0 else pontos[::-1]


def dentro(ponto, poligono):
    x, y = ponto
    resultado = False
    for (x1, y1), (x2, y2) in zip(poligono, poligono[1:] + poligono[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            resultado = not resultado
    return resultado


def deslocar(poligono, distancia):
    """Polígono deslocado ``distancia`` [mm] para fora (anti-horário), com os cantos em quina."""
    linhas = []
    for (x1, y1), (x2, y2) in zip(poligono, poligono[1:] + poligono[:1]):
        comprimento = math.dist((x1, y1), (x2, y2))
        nx, ny = (y2 - y1) / comprimento, -(x2 - x1) / comprimento  # normal para fora
        linhas.append(((x1 + nx * distancia, y1 + ny * distancia), (x2 + nx * distancia, y2 + ny * distancia)))
    resultado = []
    for (a1, a2), (b1, b2) in zip(linhas[-1:] + linhas[:-1], linhas):
        d1 = (a2[0] - a1[0], a2[1] - a1[1])
        d2 = (b2[0] - b1[0], b2[1] - b1[1])
        det = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(det) < 1e-9:  # trechos alinhados: o ponto deslocado do vértice
            resultado.append(b1)
            continue
        t = ((b1[0] - a1[0]) * d2[1] - (b1[1] - a1[1]) * d2[0]) / det
        resultado.append((a1[0] + t * d1[0], a1[1] + t * d1[1]))
    return resultado


def cantos(poligono, angulo=ANGULO_CANTO):
    """Índices dos vértices em que a borda muda de direção mais que ``angulo`` graus."""
    indices = []
    n = len(poligono)
    for i in range(n):
        a, b, c = poligono[i - 1], poligono[i], poligono[(i + 1) % n]
        u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        desvio = abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))
        if desvio > angulo:
            indices.append(i)
    return indices or [0]


def pontos_na_borda(poligono, espacamento):
    """Pontos nos cantos e, entre dois cantos seguidos, igualmente espaçados a no máximo ``espacamento``."""
    n = len(poligono)
    marcos = cantos(poligono)
    pontos = []
    for k, inicio in enumerate(marcos):
        fim = marcos[(k + 1) % len(marcos)]
        trecho = [poligono[inicio]]
        i = inicio
        while True:
            i = (i + 1) % n
            trecho.append(poligono[i])
            if i == fim:
                break
        comprimento = sum(math.dist(a, b) for a, b in zip(trecho, trecho[1:]))
        divisoes = max(1, math.ceil(comprimento / float(espacamento) - 1e-9))
        pontos.append(poligono[inicio])
        for j in range(1, divisoes):
            pontos.append(_ponto_ao_longo(trecho, comprimento * j / divisoes))
    return pontos


def _ponto_ao_longo(trecho, s):
    for a, b in zip(trecho, trecho[1:]):
        d = math.dist(a, b)
        if s <= d or (a, b) == (trecho[-2], trecho[-1]):
            t = s / d if d else 0.0
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        s -= d
    return trecho[-1]


def _cortes(poligono, valor, eixo):
    """Trechos [(início, fim)] da reta (x = valor, eixo 0; y = valor, eixo 1) dentro do polígono."""
    cruzamentos = []
    for p1, p2 in zip(poligono, poligono[1:] + poligono[:1]):
        a1, a2 = p1[eixo], p2[eixo]
        if (a1 > valor) != (a2 > valor):
            t = (valor - a1) / (a2 - a1)
            cruzamentos.append(p1[1 - eixo] + t * (p2[1 - eixo] - p1[1 - eixo]))
    cruzamentos.sort()
    return list(zip(cruzamentos[::2], cruzamentos[1::2]))


def malha(poligono, passo):
    """Condutores de captação em malha: o perímetro e as retas a cada ``passo`` [mm] dentro dele.

    Returns:
        (segmentos [(x1, y1, x2, y2)], cruzamentos dentro da malha).
    """
    segmentos = [(a[0], a[1], b[0], b[1]) for a, b in zip(poligono, poligono[1:] + poligono[:1])]
    xs, ys = [p[0] for p in poligono], [p[1] for p in poligono]
    verticais, horizontais = [], []
    for eixo, (menor, maior), destino in ((0, (min(xs), max(xs)), verticais), (1, (min(ys), max(ys)), horizontais)):
        quantidade = math.ceil((maior - menor) / passo - 1e-9)
        for k in range(1, quantidade):
            valor = menor + (maior - menor) * k / quantidade  # malha igual, no máximo ``passo``
            for inicio, fim in _cortes(poligono, valor, eixo):
                destino.append((valor, inicio, fim))
    for x, y1, y2 in verticais:
        segmentos.append((x, y1, x, y2))
    for y, x1, x2 in horizontais:
        segmentos.append((x1, y, x2, y))
    cruzamentos = sum(1 for x, y1, y2 in verticais for y, x1, x2 in horizontais if x1 < x < x2 and y1 < y < y2)
    return segmentos, cruzamentos


def raio_protegido(altura_captor_mm, raio_esfera_m):
    """Raio protegido na cobertura por um captor de altura h acima dela, pela esfera rolante: √(h·(2R − h))."""
    h, r = float(altura_captor_mm), float(raio_esfera_m) * 1000.0
    return r if h >= r else math.sqrt(h * (2 * r - h))


def captores(poligono, raio):
    """Captores numa grade de passo r·√2 (todo ponto da cobertura a até r de um deles) dentro do contorno,
    e um captor em cada canto que ficaria fora do alcance dos outros."""
    passo = raio * math.sqrt(2.0)
    xs, ys = [p[0] for p in poligono], [p[1] for p in poligono]
    nx = max(1, math.ceil((max(xs) - min(xs)) / passo - 1e-9))
    ny = max(1, math.ceil((max(ys) - min(ys)) / passo - 1e-9))
    px, py = (max(xs) - min(xs)) / nx, (max(ys) - min(ys)) / ny
    lista = [(min(xs) + px * (i + 0.5), min(ys) + py * (j + 0.5)) for i in range(nx) for j in range(ny)]
    lista = [p for p in lista if dentro(p, poligono)]
    for v in poligono:
        if all(math.dist(v, c) > raio for c in lista):
            lista.append(v)
    return lista


def mais_perto_na_borda(ponto, poligono):
    """Ponto do perímetro mais perto de ``ponto``."""
    melhor = None
    for a, b in zip(poligono, poligono[1:] + poligono[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((ponto[0] - a[0]) * dx + (ponto[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        p = (a[0] + dx * t, a[1] + dy * t)
        if melhor is None or math.dist(p, ponto) < math.dist(melhor, ponto):
            melhor = p
    return melhor


# --- norma ------------------------------------------------------------------------------------------

def area_de_exposicao(comprimento_m, largura_m, altura_m):
    """Área de exposição equivalente Ad [m²] de uma estrutura retangular isolada (NBR 5419-2, A.2):
    L·W + 2·3H·(L + W) + π·(3H)²."""
    l, w, h = float(comprimento_m), float(largura_m), float(altura_m)
    return l * w + 2 * 3 * h * (l + w) + math.pi * (3 * h) ** 2


def frequencia_de_descargas(ng, ad_m2, cd):
    """Nd = Ng · Ad · Cd · 10⁻⁶ [descargas por ano]."""
    return float(ng) * float(ad_m2) * float(cd) * 1e-6


def comprimento_minimo_eletrodo(classe, resistividade):
    """Comprimento mínimo l1 [m] do eletrodo pelo nível de proteção e pela resistividade do solo [Ω·m]
    (5 m nos NP III e IV; nos I e II, cresce com a resistividade acima de cerca de 500 e 800 Ω·m)."""
    rho = float(resistividade)
    if classe == "I":
        return max(5.0, 0.03 * rho - 10.0)
    if classe == "II":
        return max(5.0, 0.02 * rho - 11.0)
    return 5.0


def secoes(material, barra=None):
    """Seções do material; no alumínio, a da ``barra`` chata (``termotecnica.NOMES_DAS_BARRAS``)."""
    s = dict(MATERIAIS.get(material, MATERIAIS["Cobre"]))
    if barra and termotecnica.eh_aluminio(material):
        s["captacao"] = s["descida"] = termotecnica.secao_da_barra(barra)
    return s


def altura_da_transicao(altura_mm):
    """Altura do conector de medição (e da passagem do alumínio para o cobre) acima do terreno [mm]."""
    return min(ALTURA_TRANSICAO_MM, float(altura_mm) / 2.0)


def trechos_e_curvas(pontos, fechado=False):
    """([trechos retos ou de desvio suave, m], curvas de 90°) de uma linha [(x, y) ou (x, y, z)].

    O trecho vai de um canto a outro (desvio acima de ``ANGULO_CANTO``); só o canto de 80° a 100° leva a curva
    pronta, os outros são dobrados na obra.
    """
    pontos = [tuple(float(c) for c in p) for p in pontos]
    if fechado and len(pontos) > 1 and math.dist(pontos[0], pontos[-1]) > 1e-6:
        pontos = pontos + pontos[:1]
    vetores = [tuple(b - a for a, b in zip(p, q)) for p, q in zip(pontos, pontos[1:]) if math.dist(p, q) > 1e-6]
    trechos, curvas = [], 0

    def desvio(u, v):
        cosseno = sum(a * b for a, b in zip(u, v)) / (math.hypot(*u) * math.hypot(*v))
        return math.degrees(math.acos(max(-1.0, min(1.0, cosseno))))

    for i, v in enumerate(vetores):
        angulo = desvio(vetores[i - 1], v) if i else None
        if angulo is None or angulo > ANGULO_CANTO:
            trechos.append(0.0)
        if angulo is not None and 80.0 <= angulo <= 100.0:
            curvas += 1
        trechos[-1] += math.hypot(*v) / 1000.0
    if fechado and len(vetores) > 2:
        angulo = desvio(vetores[-1], vetores[0])
        if angulo <= ANGULO_CANTO and len(trechos) > 1:
            trechos[0] += trechos.pop()
        elif 80.0 <= angulo <= 100.0:
            curvas += 1
    return trechos, curvas


def normal_da_borda(ponto, poligono):
    """Normal (x, y, 0) para fora da fachada (lado do contorno anti-horário) mais perto do ponto."""
    melhor, normal = None, (0.0, -1.0, 0.0)
    for a, b in zip(poligono, poligono[1:] + poligono[:1]):
        distancia = math.dist(ponto, mais_perto_na_borda(ponto, [a, b]))
        if melhor is None or distancia < melhor - 1e-6:
            comprimento = math.dist(a, b)
            melhor, normal = distancia, ((b[1] - a[1]) / comprimento, -(b[0] - a[0]) / comprimento, 0.0)
    return normal


# --- dimensionamento ----------------------------------------------------------------------------------

def dimensionar(poligono, cota_cobertura, cota_base, dados=None, bep=None):
    """Projeto completo do SPDA externo.

    Args:
        poligono: contorno da cobertura [(x, y)] [mm].
        cota_cobertura, cota_base: cotas absolutas da cobertura (onde fica a captação) e do terreno [mm].
        dados: chaves de ``PADROES`` (as que faltam valem o padrão).
        bep: (x, y) do BEP no terreno, para a ligação equipotencial do anel; None se não houver.
    Returns:
        dict com as entradas, ``contorno``, ``altura`` [m], ``ad`` [m²], ``nd``, ``descidas`` [(x, y)],
        ``captacao`` [(x1, y1, x2, y2)], ``cruzamentos``, ``captores`` [(x, y)], ``raio_captor`` [mm],
        ``minicaptores`` [(x, y)], ``anel`` [(x, y)], ``hastes`` [(x, y)], ``ligacao_bep`` [(x1, y1, x2, y2)],
        ``re`` e ``l1`` [m], ``comprimento_haste_minimo`` [mm], os comprimentos [m] e ``avisos``.
    Raises:
        ValueError: contorno inválido ou cobertura abaixo do terreno.
    """
    d = dict(PADROES, **(dados or {}))
    if d["classe"] not in CLASSES:
        raise ValueError(f"Nível de proteção desconhecido: {d['classe']}.")
    contorno = normalizar(poligono)
    altura_mm = float(cota_cobertura) - float(cota_base)
    if altura_mm <= 0:
        raise ValueError("A cobertura precisa estar acima do terreno (cota da cobertura maior que a do terreno).")
    classe, avisos = d["classe"], []
    xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
    comprimento_m, largura_m = (max(xs) - min(xs)) / 1000.0, (max(ys) - min(ys)) / 1000.0
    ad = area_de_exposicao(max(comprimento_m, largura_m), min(comprimento_m, largura_m), altura_mm / 1000.0)
    cd = LOCALIZACAO.get(d["local"], LOCALIZACAO[LOCAL_PADRAO])
    nd = frequencia_de_descargas(d["ng"], ad, cd)

    descidas = pontos_na_borda(contorno, ESPACAMENTO_DESCIDAS[classe] * 1000.0)
    if len(descidas) < 2:
        descidas = pontos_na_borda(contorno, perimetro(contorno) / 2.0)
    raio = 0.0
    lista_captores = []
    if d["metodo"] == CAPTORES:
        raio = raio_protegido(d["altura_captor"], RAIO_ESFERA[classe])
        lista_captores = captores(contorno, raio)
        captacao = [(a[0], a[1], b[0], b[1]) for a, b in zip(contorno, contorno[1:] + contorno[:1])]
        for c in lista_captores:  # cada captor ligado ao condutor do perímetro
            p = mais_perto_na_borda(c, contorno)
            if math.dist(p, c) > 1.0:
                captacao.append((c[0], c[1], p[0], p[1]))
        cruzamentos = 0
    else:
        captacao, cruzamentos = malha(contorno, MALHA[classe] * 1000.0)
    mini = pontos_na_borda(contorno, float(d["espacamento_minicaptores"])) if d["minicaptores"] else []

    anel = deslocar(contorno, float(d["afastamento_anel"]))
    hastes = [mais_perto_na_borda(p, anel) for p in descidas] if d["hastes"] else []
    area_anel = abs(area(anel)) / 1e6
    re = math.sqrt(area_anel / math.pi)
    l1 = comprimento_minimo_eletrodo(classe, d["resistividade"])
    haste_minima = 0.0
    if re < l1:  # eletrodos verticais de (l1 − re)/2 em cada descida
        haste_minima = (l1 - re) / 2.0 * 1000.0
        if not d["hastes"] or float(d["comprimento_haste"]) < haste_minima:
            avisos.append(f"O raio equivalente do anel ({_br(re)} m) é menor que l1 = {_br(l1)} m: use hastes de "
                          f"pelo menos {_br(haste_minima / 1000.0)} m em cada descida.")
    ligacao_bep = []
    if bep is not None:
        p = mais_perto_na_borda(bep, anel)
        ligacao_bep = [(p[0], p[1], float(bep[0]), float(bep[1]))]
    else:
        avisos.append("Sem BEP na planta: ligue o anel de aterramento ao BEP da edificação (equipotencialização).")
    if d["metodo"] == CAPTORES and float(d["altura_captor"]) >= RAIO_ESFERA[classe] * 1000.0:
        avisos.append("O mastro do captor é mais alto que o raio da esfera rolante: confira a proteção lateral.")
    if lista_captores and float(d["altura_captor"]) > ALTURA_SEM_VENTO_MM:
        avisos.append("Mastro do captor com mais de 1 m: faça o dimensionamento mecânico ao vento (NBR 6123).")
    if termotecnica.eh_aco_zincado(d["material"]):
        avisos.append("O aço zincado a quente não pode ser usado na passagem do concreto para o solo (corrosão): nesse "
                      "trecho, use cobre, aço cobreado ou aço inox.")
    if altura_mm / 1000.0 > RAIO_ESFERA[classe]:
        avisos.append(f"A estrutura passa de {RAIO_ESFERA[classe]:g} m (raio da esfera do NP {classe}): "
                      "proteja também as fachadas contra descargas laterais.")

    captacao_m = sum(math.dist((x1, y1), (x2, y2)) for x1, y1, x2, y2 in captacao) / 1000.0
    transicao = altura_da_transicao(altura_mm)
    descida_mm, cobre_mm = altura_mm + float(d["profundidade_anel"]), 0.0
    if eh_barra(DESCIDA, d["material"]):  # o alumínio para no conector; dali ao anel, cabo de cobre
        descida_mm, cobre_mm = altura_mm - transicao, transicao + float(d["profundidade_anel"])
    descida_m, descida_cobre_m = len(descidas) * descida_mm / 1000.0, len(descidas) * cobre_mm / 1000.0
    n = len(contorno)
    tes = [p for x1, y1, x2, y2 in captacao[n:] for p in ((x1, y1), (x2, y2))
           if math.dist(p, mais_perto_na_borda(p, contorno)) <= 1.0]
    conexoes = pontos_de_cruzamento(captacao) + tes
    anel_m = perimetro(anel) / 1000.0 + len(descidas) * float(d["afastamento_anel"]) / 1000.0
    bep_m = sum(math.dist((x1, y1), (x2, y2)) for x1, y1, x2, y2 in ligacao_bep) / 1000.0
    return {
        "dados": d, "contorno": contorno, "cota_cobertura": float(cota_cobertura), "cota_base": float(cota_base),
        "altura": altura_mm / 1000.0, "comprimento": comprimento_m, "largura": largura_m,
        "area": abs(area(contorno)) / 1e6, "perimetro": perimetro(contorno) / 1000.0, "ad": ad, "cd": cd, "nd": nd,
        "descidas": descidas, "captacao": captacao, "cruzamentos": cruzamentos, "captores": lista_captores,
        "raio_captor": raio, "minicaptores": mini, "anel": anel, "hastes": hastes, "ligacao_bep": ligacao_bep,
        "area_anel": area_anel, "re": re, "l1": l1, "comprimento_haste_minimo": haste_minima,
        "captacao_m": captacao_m, "descida_m": descida_m, "anel_m": anel_m, "bep_m": bep_m,
        "secoes": secoes(d["material"], d["barra"]), "transicao": transicao, "descida_cobre_m": descida_cobre_m,
        "conexoes": conexoes, "avisos": avisos,
    }


def resumo(r):
    """Linhas do resultado, para a prévia da janela e a propriedade ``Resumo``."""
    d, s = r["dados"], r["secoes"]
    condutor = "barra chata" if eh_barra(CAPTACAO, d["material"]) else "cabo"
    linhas = [
        f"Nível de proteção {d['classe']} (NP {d['classe']}): esfera rolante de {RAIO_ESFERA[d['classe']]:g} m, malha de "
        f"{MALHA[d['classe']]:g} × {MALHA[d['classe']]:g} m, descidas a cada {ESPACAMENTO_DESCIDAS[d['classe']]:g} m",
        f"Estrutura {_br(r['comprimento'], 1)} × {_br(r['largura'], 1)} m, altura {_br(r['altura'])} m; "
        f"Ad = {_br(r['ad'], 0)} m², Nd = {_br(r['nd'], 4)} descargas/ano (Ng = {_br(d['ng'], 1)}, "
        f"Cd = {str(r['cd']).rstrip('0').rstrip('.').replace('.', ',')})",
    ]
    if d["metodo"] == CAPTORES:
        linhas.append(f"Captação: {len(r['captores'])} captor(es) de {_br(d['altura_captor'] / 1000.0)} m, raio "
                      f"protegido {_br(r['raio_captor'] / 1000.0)} m, {_br(r['captacao_m'], 1)} m de {condutor}")
    else:
        linhas.append(f"Captação em malha: {_br(r['captacao_m'], 1)} m de {condutor}, {r['cruzamentos']} cruzamento(s)")
    if r["minicaptores"]:
        linhas.append(f"Terminais aéreos: {len(r['minicaptores'])}")
    linhas += [
        f"Descidas: {len(r['descidas'])} ({_br(r['descida_m'], 1)} m) em "
        f"{descricao_do_condutor(DESCIDA, d['material'], s['descida'])}" + (
            f" e {_br(r['descida_cobre_m'], 1)} m de cabo de cobre do conector (a {_br(r['transicao'] / 1000.0)} m do "
            "piso) ao anel" if r["descida_cobre_m"] else ""),
        f"Fixação: {d['fixacao']}, a cada {FIXADOR_A_CADA_MM / 1000.0:g} m na cobertura e "
        f"{_br(FIXADOR_VERTICAL_MM / 1000.0, 1)} m na fachada",
        f"Anel de aterramento: {_br(r['anel_m'], 1)} m em "
        f"{termotecnica.nome_do_material(s['aterramento_material']).lower()} {s['aterramento']} mm², "
        f"re = {_br(r['re'])} m ≥ l1 = {_br(r['l1'])} m" if r["re"] >= r["l1"] else
        f"Anel de aterramento: {_br(r['anel_m'], 1)} m, re = {_br(r['re'])} m < l1 = {_br(r['l1'])} m",
        f"Hastes: {len(r['hastes'])} de {_br(d['comprimento_haste'] / 1000.0, 1)} m; caixas de inspeção: "
        f"{len(r['descidas'])}",
    ]
    return linhas + r["avisos"]


# --- 3D, planta e materiais ------------------------------------------------------------------------

def _cabo(x1, y1, z1, x2, y2, z2, raio, cor):
    comprimento = math.dist((x1, y1, z1), (x2, y2, z2))
    if comprimento < 1.0:
        return None
    eixo = ((x2 - x1) / comprimento, (y2 - y1) / comprimento, (z2 - z1) / comprimento)
    return {"forma": "cilindro", "origem": (x1, y1, z1), "raio": raio, "comprimento": comprimento, "eixo": eixo,
            "cor_tipo": cor}


def _barra(x1, y1, z1, x2, y2, z2, secao, normal, cor):
    """Barra chata: ``largura`` × ``espessura``, apoiada na reta e com a espessura para o lado da ``normal``."""
    peca = _cabo(x1, y1, z1, x2, y2, z2, 0.0, cor)
    if peca is None:
        return None
    largura, espessura = termotecnica.medidas_da_barra(secao)
    del peca["raio"]
    return dict(peca, forma="barra", largura=largura, espessura=espessura, normal=normal)


def raio_do_cabo(secao_mm2):
    return max(math.sqrt(float(secao_mm2) / math.pi), RAIO_VISIVEL_MM)


def pecas_3d(r):
    """Sólidos do SPDA em coordenadas absolutas: cabos (cilindros), captores, terminais aéreos, hastes e caixas."""
    d, s = r["dados"], r["secoes"]
    zc, zb = r["cota_cobertura"], r["cota_base"]
    zt = zb - float(d["profundidade_anel"])
    rc, rd, ra = raio_do_cabo(s["captacao"]), raio_do_cabo(s["descida"]), raio_do_cabo(s["aterramento"])
    chata = eh_barra(CAPTACAO, d["material"])
    zm = zb + r["transicao"]
    if chata:
        pecas = [_barra(x1, y1, zc, x2, y2, zc, s["captacao"], (0.0, 0.0, 1.0), "captacao_aluminio")
                 for x1, y1, x2, y2 in r["captacao"]]
    else:
        pecas = [_cabo(x1, y1, zc, x2, y2, zc, rc, "captacao") for x1, y1, x2, y2 in r["captacao"]]
    lado = CONEXAO_MM
    pecas += [{"forma": "caixa", "origem": (x - lado / 2, y - lado / 2, zc - 4.0), "dims": (lado, lado, 14.0),
               "cor_tipo": "conexao"} for x, y in r["conexoes"]]
    for x, y in r["captores"]:
        pecas.append(_cabo(x, y, zc, x, y, zc + float(d["altura_captor"]), 20.0, "captor"))
    for x, y in r["minicaptores"]:
        pecas.append(_cabo(x, y, zc, x, y, zc + ALTURA_MINICAPTOR_MM, 6.0, "minicaptor"))
    for (x, y), h in zip(r["descidas"], r["hastes"] or [None] * len(r["descidas"])):
        if chata:
            normal = normal_da_borda((x, y), r["contorno"])
            pecas.append(_barra(x, y, zc, x, y, zm, s["descida"], normal, "descida_aluminio"))
            pecas.append(_cabo(x, y, zm, x, y, zt, ra, "descida"))
        else:
            pecas.append(_cabo(x, y, zc, x, y, zt, rd, "descida"))
        lx, ly, lz = CAIXA_SUSPENSA_MM
        pecas.append({"forma": "caixa", "origem": (x - lx / 2, y - ly / 2, zm - lz / 2), "dims": (lx, ly, lz),
                      "cor_tipo": "inspecao"})
        pecas.append(_cabo(x, y, zm - lz / 2, x, y, zb - 10.0, RAIO_ELETRODUTO_MM, "protecao"))
        alvo = h or mais_perto_na_borda((x, y), r["anel"])
        pecas.append(_cabo(x, y, zt, alvo[0], alvo[1], zt, ra, "anel"))
        lado = CAIXA_INSPECAO_MM
        pecas.append({"forma": "caixa", "origem": (x - lado / 2, y - lado / 2, zb - lado), "dims": (lado, lado, lado),
                      "cor_tipo": "caixa"})
    anel = r["anel"]
    pecas += [_cabo(a[0], a[1], zt, b[0], b[1], zt, ra, "anel") for a, b in zip(anel, anel[1:] + anel[:1])]
    for x, y in r["hastes"]:
        pecas.append(_cabo(x, y, zt, x, y, zt - float(d["comprimento_haste"]), 8.0, "haste"))
    for x1, y1, x2, y2 in r["ligacao_bep"]:
        pecas.append(_cabo(x1, y1, zt, x2, y2, zt, ra, "anel"))
    return [p for p in pecas if p is not None]


def _circulo_com_rotulo(x, y, raio, rotulo, altura_texto):
    return [(x, y, raio)], [(x + raio * 1.2, y + raio * 0.4, rotulo, altura_texto, 0.0)]


def desenho_2d(r, altura_texto=150.0):
    """Desenho em planta: ``cobertura`` (captação, captores com o raio protegido, terminais aéreos e descidas)
    e ``terreno`` (anel, descidas, caixas de inspeção, hastes e ligação ao BEP), cada um com ``linhas``,
    ``tracejadas`` (anel e raios protegidos), ``circulos`` e ``textos`` [(x, y, texto, altura, ângulo)]."""
    cobertura = {"linhas": list(r["captacao"]), "tracejadas": [], "circulos": [], "textos": []}
    terreno = {"linhas": list(r["ligacao_bep"]), "tracejadas": [], "circulos": [], "textos": []}
    for i, (x, y) in enumerate(r["descidas"], start=1):
        for desenho in (cobertura, terreno):
            c, t = _circulo_com_rotulo(x, y, 150.0, f"D{i}", altura_texto)
            desenho["circulos"] += c + [(x, y, 75.0)]
            desenho["textos"] += t
        lado = CAIXA_INSPECAO_MM / 2
        terreno["linhas"] += [(x - lado, y - lado, x + lado, y - lado), (x + lado, y - lado, x + lado, y + lado),
                              (x + lado, y + lado, x - lado, y + lado), (x - lado, y + lado, x - lado, y - lado)]
    lado = CONEXAO_MM
    for x, y in r["conexoes"]:
        cobertura["linhas"] += [(x - lado, y - lado, x + lado, y - lado), (x + lado, y - lado, x + lado, y + lado),
                                (x + lado, y + lado, x - lado, y + lado), (x - lado, y + lado, x - lado, y - lado)]
    for x, y in r["minicaptores"]:
        cobertura["circulos"].append((x, y, 50.0))
    for x, y in r["captores"]:
        cobertura["circulos"] += [(x, y, 120.0)]
        cobertura["linhas"] += [(x - 170, y, x + 170, y), (x, y - 170, x, y + 170)]
        cobertura["tracejadas"].append(("circulo", x, y, r["raio_captor"]))
    anel = r["anel"]
    terreno["tracejadas"] += [("linha", a[0], a[1], b[0], b[1]) for a, b in zip(anel, anel[1:] + anel[:1])]
    for x, y in r["hastes"]:
        terreno["circulos"].append((x, y, 80.0))
        terreno["linhas"] += [(x - 110, y - 110, x + 110, y + 110), (x - 110, y + 110, x + 110, y - 110)]
    d, s = r["dados"], r["secoes"]
    xs, ys = [p[0] for p in r["contorno"]], [p[1] for p in r["contorno"]]
    nota = (f"SPDA NP {d['classe']} - {d['metodo'].lower()} - "
            f"{descricao_do_condutor(CAPTACAO, d['material'], s['captacao'])}; "
            f"{len(r['descidas'])} descidas")
    cobertura["textos"].append((min(xs), max(ys) + 3 * altura_texto, nota, altura_texto * 1.2, 0.0))
    terreno["textos"].append((min(xs), max(ys) + float(d["afastamento_anel"]) + 3 * altura_texto,
                              f"Anel de aterramento {termotecnica.nome_do_material(s['aterramento_material']).lower()} {s['aterramento']} mm² a "
                              f"{_br(float(d['profundidade_anel']) / 1000.0)} m; hastes de "
                              f"{_br(float(d['comprimento_haste']) / 1000.0, 1)} m", altura_texto * 1.2, 0.0))
    return {"cobertura": cobertura, "terreno": terreno}


def _item(item, especificacao, quantidade, unidade="un"):
    return {"item": item, "especificacao": especificacao, "quantidade": quantidade, "unidade": unidade, "grupo": GRUPO}


def _cabo_em_metros(item, material, secao, metros):
    """Linha do cabo em metros, com as perdas e o código, se a família tem a seção."""
    codigo = termotecnica.codigo_do_cabo(material, secao)
    return _item(f"{item} ({termotecnica.nome_do_material(material).lower()})", f"{_br(float(secao), 0)} mm², " + (
        f"{termotecnica.tel(codigo)}, " if codigo else "") + f"inclui {PERDA_CABO:.0%} de perdas",
        round(metros * (1 + PERDA_CABO), 1), "m")


def _fixacoes(metros, funcao):
    passo = FIXADOR_VERTICAL_MM if funcao == DESCIDA else FIXADOR_A_CADA_MM
    return math.ceil(metros * 1000.0 / passo - 1e-9)


def _pasta(pecas):
    """Pasta antióxido para as conexões entre alumínio e alumínio ou cobre."""
    conexoes = sum(n for codigo, n in pecas if codigo in ("722", "723")) + sum(
        n for codigo, n in pecas if codigo == "5321") / 2.0
    return [("5906", math.ceil(conexoes / termotecnica.CONEXOES_POR_PASTA))] if conexoes else []


def _itens_tel(pecas):
    nota = f"inclui {PERDA_CABO:.0%} de perdas"
    return termotecnica.itens(pecas, GRUPO, {c: nota for c in ("770", "771", "776")})


def materiais(r):
    """Materiais do SPDA no formato de ``core.quadro.componentes`` (grupo "SPDA"), com os códigos da
    Termotécnica: condutores, curvas, emendas, conexões, fixação, captores, medição, proteção e aterramento."""
    d, s = r["dados"], r["secoes"]
    material, modo, n = d["material"], d["fixacao"], len(r["descidas"])
    itens, pecas = [], []
    if eh_barra(CAPTACAO, material):
        trechos, curvas = trechos_e_curvas(r["contorno"], True)
        trechos += [math.dist((x1, y1), (x2, y2)) / 1000.0 for x1, y1, x2, y2 in r["captacao"][len(r["contorno"]):]]
        trechos += [r["descida_m"] / n] * n
        pecas += termotecnica.kit_da_barra(s["captacao"], modo, trechos, PERDA_CABO, curvas, n)
        itens.append(_cabo_em_metros("Cabo da transição ao anel", s["aterramento_material"], s["aterramento"],
                                     r["descida_cobre_m"]))
    else:
        itens += [_cabo_em_metros("Cabo de captação", material, s["captacao"], r["captacao_m"]),
                  _cabo_em_metros("Cabo de descida", material, s["descida"], r["descida_m"])]
    itens.append(_cabo_em_metros("Cabo do anel de aterramento", s["aterramento_material"], s["aterramento"],
                                 r["anel_m"] + r["bep_m"]))
    # cruzamentos, tês e a derivação de cada descida
    pecas.append((termotecnica.codigo_da_conexao(material), len(r["conexoes"]) + n))
    # abaixo da medição, o cabo desce dentro do eletroduto, preso pelas abraçadeiras dele
    fachada_m = n * (r["altura"] - r["transicao"] / 1000.0)
    pecas += termotecnica.fixacao(_fixacoes(r["captacao_m"], CAPTACAO), CAPTACAO, material, modo, s["captacao"])
    pecas += termotecnica.fixacao(_fixacoes(fachada_m, DESCIDA), DESCIDA, material, modo, s["descida"])
    if r["captores"]:
        pecas += termotecnica.kit_do_captor(d["altura_captor"], len(r["captores"]), material)
    pecas += termotecnica.kit_do_terminal(len(r["minicaptores"]), material, s["captacao"], modo)
    pecas += [(termotecnica.codigo_da_medicao(material), n), ("541", n)] + termotecnica.kit_da_protecao(n)
    pecas += [("552", n), ("551", n)]
    haste = termotecnica.codigo_da_haste(d["comprimento_haste"])
    if haste:
        pecas.append((haste, len(r["hastes"])))
    itens += _itens_tel(pecas + _pasta(pecas))
    if not haste:
        itens.append(_item("Haste de aterramento", f"aço cobreado, {_br(float(d['comprimento_haste']) / 1000.0, 1)} m",
                           len(r["hastes"])))
    itens.append(_item("Conexão do aterramento (solda exotérmica ou conector)", "descida, haste e anel",
                       n + len(r["hastes"]) + len(r["ligacao_bep"])))
    return [i for i in itens if i["quantidade"]]


# --- componentes desenhados à mão: condutores marcados e símbolos da planta ----------------------------

SECAO_EQUIPOTENCIALIZACAO = 16  # cobre, ligação ao BEP (NBR 5419-3)
# Tipo de linha na planta, como nos eletrodutos: na cobertura cheia, na fachada traço e ponto, enterrado tracejada
ESTILOS_CONDUTOR = {CAPTACAO: "Solid", DESCIDA: "Dashdot", ANEL: "Dashed", EQUIPOTENCIALIZACAO: "Dotted"}
PADROES_LEGENDA_CONDUTOR = {CAPTACAO: None, DESCIDA: ((0.16, 0.06), (0.02, 0.06)), ANEL: ((0.1, 0.06),),
                            EQUIPOTENCIALIZACAO: ((0.02, 0.06),)}
COR_CONDUTOR = (0.75, 0.45, 0.2)  # cobre
COR_ALUMINIO_PLANTA = (0.42, 0.45, 0.5)
LARGURA_CONDUTOR = 2.5
# Abaixo da linha: o anel fica enterrado (``PROFUNDIDADE_ANEL_MM``); os outros, na cota da própria linha.
ESPECIFICACAO_DO_SIMBOLO = {
    "captor_franklin": f"mastro de {_br(ALTURA_CAPTOR_MM / 1000.0)} m, captor Tel 010",
    "terminal_aereo": f"{ALTURA_MINICAPTOR_MM:g} mm, Tel 942 (barra chata) ou Tel 5124 (cabo)",
    "descida_spda": "condutor da cobertura ao anel",
    "conector_cruzamento": "cruzamento ou emenda da malha, Tel 723 (barra chata) ou Tel 725 (cabo)",
    "suporte_cabo": "presilha, isolador FIXATEL Tel 726 ou ADERIBASE Tel 757",
    "protecao_descida": f"PVC rígido, até {_br(PROTECAO_DESCIDA_MM / 1000.0, 1)} m do piso, Tel 5501",
    "conector_medicao": "desconectável, Tel 722 (barra chata de alumínio) ou Tel 560 (cabo de cobre)",
}


def secao_padrao(funcao, material="Cobre"):
    """Seção mínima [mm²] do condutor pela função e pelo material (``MATERIAIS``, NBR 5419-3 Tabelas 7 e 8)."""
    if funcao == EQUIPOTENCIALIZACAO:
        return SECAO_EQUIPOTENCIALIZACAO
    return MATERIAIS.get(material, MATERIAIS["Cobre"])[_CHAVE_DA_FUNCAO.get(funcao, "captacao")]


def material_do_condutor(funcao, material="Cobre"):
    """Material do cabo: o anel enterrado é de cobre nu (ou aço, no SPDA de aço); os outros, o escolhido."""
    if funcao == ANEL:
        return MATERIAIS.get(material, MATERIAIS["Cobre"])["aterramento_material"]
    if funcao == EQUIPOTENCIALIZACAO:
        return "Cobre"
    return material


def eh_barra(funcao, material):
    """O condutor de alumínio é em barra chata; o anel e a equipotencialização são sempre em cabo."""
    return funcao in (CAPTACAO, DESCIDA) and termotecnica.eh_aluminio(material)


def descricao_do_condutor(funcao, material, secao):
    """'barra chata de alumínio 7/8" x 1/8" (70 mm²)' ou 'cobre 35 mm²'."""
    if eh_barra(funcao, material):
        return f"barra chata de alumínio {termotecnica.barra(secao)['nome']}"
    return f"{termotecnica.nome_do_material(material_do_condutor(funcao, material)).lower()} {_br(float(secao), 0)} mm²"


def cor_do_condutor(funcao, material, planta=False):
    """Cor de cobre ou de alumínio (na ``planta``, um cinza mais escuro, que aparece no papel branco)."""
    if eh_barra(funcao, material):
        return COR_ALUMINIO_PLANTA if planta else CORES["captacao_aluminio"]
    return COR_CONDUTOR


def avisos_do_condutor(funcao, material, secao):
    """Aviso se a seção está abaixo da mínima da norma para a função e o material."""
    minima = secao_padrao(funcao, material)
    if float(secao) + 1e-9 < minima:
        return [f"{funcao} em {termotecnica.nome_do_material(material).lower()} de {secao} mm²: abaixo dos {minima} mm² mínimos da NBR 5419-3:2026"]
    if eh_barra(funcao, material) and float(secao) not in [float(b) for b in termotecnica.BARRAS]:
        return [f"Não há barra chata de alumínio de {secao} mm²: use " + " ou ".join(termotecnica.NOMES_DAS_BARRAS)
                + "; o quantitativo e o 3D usam a que atende"]
    return []


def cota_do_condutor(funcao, cota):
    """Cota do condutor no 3D [mm]: o anel desce ``PROFUNDIDADE_ANEL_MM`` abaixo da linha desenhada."""
    return cota - PROFUNDIDADE_ANEL_MM if funcao == ANEL else cota


def comprimento_da_descida(cota_cobertura, cota_terreno):
    """Cabo de uma descida desenhada como símbolo: da cobertura ao anel enterrado [m]."""
    return max(0.0, (cota_cobertura - cota_terreno + PROFUNDIDADE_ANEL_MM) / 1000.0)


def materiais_desenhados(condutores, simbolos, descidas_m=(), suportes_desenhados=False, material_descida="Cobre",
                         so_acessorios=False):
    """Materiais dos condutores marcados e dos símbolos de SPDA da planta (grupo ``GRUPO``).

    Args:
        condutores: [(função, material, seção [mm²], comprimento [m])] das linhas marcadas, com um quinto valor
            opcional {'trechos': [m], 'curvas': curvas de 90°, 'pontas': pontas ligadas a outro condutor,
            'fixacao': de ``termotecnica.FIXACOES``}.
        simbolos: {símbolo: quantidade} dos pontos de SPDA (``core.simbolos``, categoria SPDA).
        descidas_m: comprimento [m] de cada descida desenhada como símbolo (``comprimento_da_descida``), na
            seção mínima do ``material_descida``; no alumínio, barra chata até o conector e cobre dali ao anel.
        suportes_desenhados: há símbolos de suporte do cabo no pavimento; eles substituem os contados por metro.
        so_acessorios: dos símbolos, só as peças que os acompanham (o próprio símbolo já é contado com os pontos
            da planta).
    """
    metros, pecas, fixados = {}, [], {}
    modo_padrao = next((c[4].get("fixacao") for c in condutores if len(c) > 4 and c[4].get("fixacao")),
                       termotecnica.PARAFUSO)
    nomes = {CAPTACAO: "Cabo de captação", DESCIDA: "Cabo de descida", ANEL: "Cabo do anel de aterramento",
             EQUIPOTENCIALIZACAO: "Cabo de equipotencialização"}

    def cabo(nome, material, secao, comprimento):
        chave = (nome, material, float(secao))
        metros[chave] = metros.get(chave, 0.0) + float(comprimento)

    def fixar(funcao, material, modo, secao, comprimento):
        chave = (funcao, material, modo, float(secao))
        fixados[chave] = fixados.get(chave, 0.0) + float(comprimento)

    barras = {}
    for funcao, material, secao, comprimento, *resto in condutores:
        extra = resto[0] if resto else {}
        modo = extra.get("fixacao") or termotecnica.PARAFUSO
        if eh_barra(funcao, material):
            b = barras.setdefault((float(secao), modo), [[], 0, 0])
            b[0] += extra.get("trechos") or [float(comprimento)]
            b[1] += extra.get("curvas", 0)
        else:
            cabo(nomes.get(funcao, "Cabo do SPDA"), material_do_condutor(funcao, material), secao, comprimento)
        if funcao in (CAPTACAO, DESCIDA):
            fixar(funcao, material, modo, secao, comprimento)
            pecas.append((termotecnica.codigo_da_conexao(material), extra.get("pontas", 0)))
    secao = secao_padrao(DESCIDA, material_descida)
    if condutores and termotecnica.eh_aluminio(material_descida):
        secao = next((c[2] for c in condutores if eh_barra(c[0], c[1])), secao)
    for comprimento in descidas_m:
        eletroduto = min(ALTURA_TRANSICAO_MM + PROFUNDIDADE_ANEL_MM, comprimento * 500.0) / 1000.0
        if eh_barra(DESCIDA, material_descida):
            b = barras.setdefault((float(secao), modo_padrao), [[], 0, 0])
            b[0].append(comprimento - eletroduto)
            b[2] += 1
            cabo("Cabo da transição ao anel", "Cobre nu", secao_padrao(ANEL), eletroduto)
        else:
            cabo("Cabo de descida", material_descida, secao, comprimento)
        fixar(DESCIDA, material_descida, modo_padrao, secao, comprimento - eletroduto)
        pecas.append((termotecnica.codigo_da_conexao(material_descida), 1))
    for (secao_barra, modo), (trechos, planas, fachada) in barras.items():
        pecas += termotecnica.kit_da_barra(secao_barra, modo, trechos, PERDA_CABO, planas, fachada)
    if not suportes_desenhados:
        for (funcao, material, modo, secao_fixada), m in fixados.items():
            pecas += termotecnica.fixacao(_fixacoes(m, funcao), funcao, material, modo, secao_fixada)
    pecas += _pecas_dos_simbolos(simbolos, material_descida, modo_padrao, so_acessorios)
    itens = [_cabo_em_metros(nome, material, secao, m) for (nome, material, secao), m in sorted(metros.items()) if m > 0]
    itens += _itens_tel(pecas + _pasta(pecas))
    if simbolos.get("descida_spda") and not so_acessorios:
        itens.append(_item("Descida do SPDA", ESPECIFICACAO_DO_SIMBOLO["descida_spda"], simbolos["descida_spda"]))
    return [i for i in itens if i["quantidade"]]


def _pecas_dos_simbolos(simbolos, material, modo, so_acessorios):
    """Peças de cada símbolo de SPDA da planta; com ``so_acessorios``, sem a peça que o símbolo representa."""
    kits = {
        "captor_franklin": (lambda n: termotecnica.kit_do_captor(ALTURA_CAPTOR_MM, n, material), ("010",)),
        "terminal_aereo": (lambda n: termotecnica.kit_do_terminal(n, material, secao_padrao(CAPTACAO, material), modo),
                           ("942", "922", "5124")),
        "conector_medicao": (lambda n: [(termotecnica.codigo_da_medicao(material), n), ("541", n)],
                             ("722", "560", "565")),
        "protecao_descida": (termotecnica.kit_da_protecao, ("5501",)),
        "suporte_cabo": (lambda n: termotecnica.fixacao(n, CAPTACAO, material, modo, so_ferragem=so_acessorios), ()),
    }
    pecas = []
    for simbolo, (kit, proprias) in kits.items():
        n = simbolos.get(simbolo, 0)
        if n:
            pecas += [p for p in kit(n) if not (so_acessorios and p[0] in proprias)]
    return pecas


def itens_de_legenda(funcoes, tamanho, barra=False):
    """Linhas da legenda para os condutores do SPDA usados: [(chave, primitivas, descrição)]."""
    descricoes = {CAPTACAO: "Condutor de captação do SPDA: linha cheia",
                  DESCIDA: "Condutor de descida do SPDA: traço e ponto",
                  ANEL: "Anel de aterramento do SPDA (enterrado): tracejada",
                  EQUIPOTENCIALIZACAO: "Ligação equipotencial ao BEP: pontilhada"}
    if barra:
        for funcao in (CAPTACAO, DESCIDA):
            descricoes[funcao] = descricoes[funcao].replace("do SPDA:", "do SPDA em barra chata de alumínio:")
    itens = []
    for funcao in FUNCOES_CONDUTOR:
        if funcao not in funcoes:
            continue
        linhas = _linha_com_padrao(0.0, 1.6 * tamanho, 0.0, PADROES_LEGENDA_CONDUTOR[funcao])
        itens.append((f"spda_{_CHAVE_DA_FUNCAO.get(funcao, 'equipotencializacao')}",
                      [("linha", *linha) for linha in linhas], descricoes[funcao]))
    return itens


def _linha_com_padrao(x0, x1, y, padrao):
    """Segmentos de (x0, y) a (x1, y) com o padrão [(traço, vazio)] em frações do comprimento."""
    if not padrao:
        return [(x0, y, x1, y)]
    comprimento, linhas, x, i = x1 - x0, [], x0, 0
    while x < x1 - 1e-9:
        traco, vazio = padrao[i % len(padrao)]
        fim = min(x + traco * comprimento, x1)
        linhas.append((x, y, fim, y))
        x = fim + vazio * comprimento
        i += 1
    return linhas


# --- SPDA gerado transformado em elementos soltos (Explodir SPDA) ----------------------------------------

def pontos_de_cruzamento(captacao):
    """Pontos onde dois condutores de captação se cruzam por dentro (o ``cruzamentos`` da malha)."""
    pontos = []
    for i, (ax1, ay1, ax2, ay2) in enumerate(captacao):
        for bx1, by1, bx2, by2 in captacao[i + 1:]:
            dax, day, dbx, dby = ax2 - ax1, ay2 - ay1, bx2 - bx1, by2 - by1
            det = dax * dby - day * dbx
            if abs(det) < 1e-9:
                continue
            t = ((bx1 - ax1) * dby - (by1 - ay1) * dbx) / det
            u = ((bx1 - ax1) * day - (by1 - ay1) * dax) / det
            if 1e-6 < t < 1 - 1e-6 and 1e-6 < u < 1 - 1e-6:
                p = (round(ax1 + t * dax, 3), round(ay1 + t * day, 3))
                if all(math.dist(p, q) > 1.0 for q in pontos):
                    pontos.append(p)
    return pontos


def elementos_soltos(r):
    """O SPDA de ``dimensionar`` como elementos soltos, para editar um a um.

    Returns:
        {'simbolos': [(símbolo de ``core.simbolos``, x, y, 'cobertura' ou 'terreno')],
         'condutores': [(função de ``FUNCOES_CONDUTOR``, seção [mm²], pontos [(x, y)], fechado, onde)],
         'material': material do condutor}.
        Na cobertura: captores, terminais aéreos, conectores de cruzamento e descidas; o perímetro da
        captação fechado e as outras retas (e as ligações dos captores). No terreno: conector de medição
        e proteção em cada descida, haste e caixa de inspeção (sobre a haste), o anel fechado, a ligação
        de cada descida ao anel e a do anel ao BEP.
    """
    s, contorno, n = r["secoes"], r["contorno"], len(r["contorno"])
    simbolos = [("captor_franklin", x, y, "cobertura") for x, y in r["captores"]]
    simbolos += [("terminal_aereo", x, y, "cobertura") for x, y in r["minicaptores"]]
    simbolos += [("conector_cruzamento", x, y, "cobertura") for x, y in pontos_de_cruzamento(r["captacao"])]
    for x, y in r["descidas"]:
        simbolos += [("descida_spda", x, y, "cobertura"), ("conector_medicao", x, y, "terreno"),
                     ("protecao_descida", x, y, "terreno")]
    caixas = r["hastes"] or [mais_perto_na_borda(p, r["anel"]) for p in r["descidas"]]
    simbolos += [("haste_aterramento", x, y, "terreno") for x, y in r["hastes"]]
    simbolos += [("caixa_inspecao", x, y, "terreno") for x, y in caixas]
    condutores = [(CAPTACAO, s["captacao"], [tuple(p) for p in contorno], True, "cobertura")]
    condutores += [(CAPTACAO, s["captacao"], [(x1, y1), (x2, y2)], False, "cobertura")
                   for x1, y1, x2, y2 in r["captacao"][n:]]
    condutores.append((ANEL, s["aterramento"], [tuple(p) for p in r["anel"]], True, "terreno"))
    for descida, caixa in zip(r["descidas"], caixas):
        if math.dist(descida, caixa) > 1.0:
            condutores.append((ANEL, s["aterramento"], [tuple(descida), tuple(caixa)], False, "terreno"))
    condutores += [(EQUIPOTENCIALIZACAO, s["aterramento"], [(x1, y1), (x2, y2)], False, "terreno")
                   for x1, y1, x2, y2 in r["ligacao_bep"]]
    return {"simbolos": simbolos, "condutores": condutores, "material": r["dados"]["material"]}

"""Quadro de distribuição em 3D com os componentes montados nos trilhos DIN.

A partir dos dados do quadro (linha 3 da planilha) e dos circuitos (``core.quadro``), monta a lista dos
dispositivos na ordem de montagem (disjuntor geral, DPS, IDR, cada DR com os circuitos dele, os
disjuntores dos circuitos), distribui os módulos nas fileiras e devolve as peças em caixas (blocos):
caixa, placa de fundo, trilhos, dispositivos com a alavanca, barramento de fases (tipo pente ou espinha de
peixe), barramentos de neutro e terra com os isoladores e porta. A mesma montagem é a do detalhe em 2D
(``core.detalhe_quadro``).

Sistema local, em mm: x na largura (0 no centro), y na profundidade (porta em −P/2, virada para a vista de
frente do FreeCAD, e fundo em +P/2) e z na altura (0 no centro do quadro). O serviço põe o centro na altura de montagem do símbolo.
"""
import json
import math

from freecad.Circuits.core import quadro as regras

MODULO_MM = 18.0          # largura de um módulo DIN (17,5 a 18 mm)
PASSO_FILEIRA_MM = 125.0  # distância entre trilhos
MARGEM_LATERAL_MM = 55.0
MARGEM_TOPO_MM = 80.0     # chegada dos cabos
MARGEM_BASE_MM = 110.0    # barramentos de neutro e terra
PROFUNDIDADE_MM = 110.0
PAREDE_MM = 2.0
TRILHO_MM = (35.0, 7.5)   # largura (z) e altura (y) do trilho TS35
CORPO_MM = (90.0, 68.0)   # altura (z) e profundidade (y) do dispositivo
ALAVANCA_MM = (10.0, 14.0, 12.0)  # largura (x), saliência (y), altura (z)
FOLGA_PORTA_MM = 8.0
ALTURA_PENTE_MM = 9.0     # barramento tipo pente, por cima dos disjuntores
PASSO_BARRA_ESPINHA_MM = 20.0  # entre as barras verticais da espinha de peixe
FOLGA_BARRA_ESPINHA_MM = 12.0  # das barras de fora até os disjuntores
FOLGA_ESPINHA_MM = 24.0   # em cima e embaixo dos disjuntores da espinha

# Escolhas do usuário para o quadro, gravadas em JSON na planilha dele. A montagem vale também para o 3D; o
# resto é da apresentação do detalhe (``core.detalhe_quadro``). Zero ou vazio = automático.
CONFIG_PADRAO = {
    "modulos_por_fileira": 0, "fileiras": 0, "ordem": [], "quebras": [], "lados": {},
    "largura": 0, "altura": 0, "profundidade": 0,
    "instalacao": "Embutir", "porta": "Cega", "ip": "",
    "escala": 5, "corte": True, "vista_porta": True, "dados": True, "circuitos": True, "componentes": False,
    "com_notas": True, "notas": "", "cores": True, "folha": "",
}
INSTALACOES = ("Embutir", "Sobrepor")
PORTAS = ("Cega", "Com visor", "Sem porta")

CORES = {
    "caixa": (0.82, 0.83, 0.85), "fundo": (0.92, 0.92, 0.90), "trilho": (0.70, 0.71, 0.74),
    "geral": (0.97, 0.97, 0.97), "disjuntor": (0.97, 0.97, 0.97), "dr": (0.90, 0.94, 1.00),
    "idr": (0.90, 0.94, 1.00), "dps": (0.55, 0.60, 0.66), "alavanca": (0.12, 0.12, 0.12),
    "fases": (0.80, 0.45, 0.20), "neutro": (0.15, 0.35, 0.85), "terra": (0.15, 0.60, 0.20),
    "isolador": (0.85, 0.20, 0.15), "porta": (0.55, 0.60, 0.65),
}
NOMES = {"geral": "Disjuntor geral", "dps": "DPS", "idr": "Interruptor DR geral (IDR)", "dr": "Interruptor DR",
         "disjuntor": "Disjuntor"}


def _formatar(valor):
    return f"{valor:g}".replace(".", ",")


def rotulo_do_circuito(c):
    """C1, C2..., com ou sem o C na planilha."""
    texto = str(c.get("N_circuito", c.get("Circuito", ""))).strip()
    return texto if texto.upper().startswith("C") else f"C{texto}"


def dispositivos(quadro, circuitos):
    """Dispositivos na ordem de montagem.

    Returns:
        [{'id' (não muda enquanto o circuito existir: "geral", "dps:R", "idr", "dr:<grupo>", "dr:C7",
        "C7"), 'tipo', 'polos', 'especificacao', 'circuitos' (lista de rótulos C<n>), 'fases' ("RS"), 'corrente',
        'alimentacao' (id do DR de que o disjuntor sai; '' se sai do barramento), 'rotulo'}] e a quantidade
        de módulos de reserva.
    """
    fases = max(1, min(3, int(regras.numero(quadro.get("numero_fases"), 1))))
    tem_neutro = regras.verdadeiro(quadro.get("neutro", ""))
    lista = []
    geral = regras.numero(quadro.get("corrente_nominal_disjuntor"))
    if geral > 0:
        curva = str(quadro.get("curva_disjuntor", "")).strip()
        lista.append({"id": "geral", "corrente": geral, "tipo": "geral", "polos": fases, "circuitos": [],
                      "especificacao": f"{fases}P {_formatar(geral)} A {curva}".strip()})
    if regras.verdadeiro(quadro.get("DPS", "")):
        for i in range(fases + (1 if tem_neutro else 0)):
            condutor = "N" if i == fases else "RST"[i] if fases > 1 else "F"
            lista.append({"id": f"dps:{condutor}", "tipo": "dps", "polos": 1, "circuitos": [], "especificacao": f"DPS {condutor}"})
    idr = regras.idr_geral(quadro)
    if idr:
        lista.append({"id": "idr", "corrente": regras.numero(idr["corrente"]), "tipo": "idr", "polos": idr["polos"], "circuitos": [], "especificacao": idr["especificacao"]})

    rotulo = rotulo_do_circuito

    def fases_de(c):
        return "".join(f for f in "RST" if regras.verdadeiro(c.get(f"Fase_{f}", "")))

    def disjuntor(c, alimentacao=""):
        corrente = regras.numero(c.get("Disjuntor"))
        if corrente <= 0:
            return None
        polos = regras.fases_do_circuito(c)
        return {"id": rotulo(c), "tipo": "disjuntor", "polos": polos, "circuitos": [rotulo(c)], "corrente": corrente,
                "fases": fases_de(c), "alimentacao": alimentacao,
                "especificacao": f"{polos}P {_formatar(corrente)} A {str(c.get('Curva', '')).strip()}".strip()}

    grupos, feitos = {}, set()
    for c in circuitos:
        if regras.grupo_dr(c):
            grupos.setdefault(regras.grupo_dr(c), []).append(c)
    for c in circuitos:  # na ordem dos circuitos, cada DR antes dos disjuntores dele
        grupo = regras.grupo_dr(c)
        if grupo:
            if grupo in feitos:
                continue
            feitos.add(grupo)
            membros = grupos[grupo]
            dr = regras.dr_do_grupo(membros)
            lista.append({"id": f"dr:{grupo}", "corrente": regras.numero(dr["corrente"]), "tipo": "dr",
                          "polos": dr["polos"], "circuitos": [rotulo(m) for m in membros],
                          "especificacao": f"DR {grupo} {dr['especificacao']}"})
            lista += [d for d in (disjuntor(m, f"dr:{grupo}") for m in membros) if d]
            continue
        alimentacao = ""
        if regras.verdadeiro(c.get("DR", "")):
            alimentacao = f"dr:{rotulo(c)}"
            dr = regras.dr_do_circuito(c)
            lista.append({"id": alimentacao, "corrente": regras.numero(dr["corrente"]), "tipo": "dr",
                          "polos": dr["polos"], "circuitos": [rotulo(c)],
                          "especificacao": f"DR {dr['especificacao']}"})
        d = disjuntor(c, alimentacao)
        if d:
            lista.append(d)
    usados = {}
    for d in lista:
        usados[d["id"]] = usados.get(d["id"], 0) + 1
        if usados[d["id"]] > 1:  # dois circuitos com o mesmo número
            d["id"] += f"#{usados[d['id']]}"
        d["rotulo"] = " ".join(d["circuitos"] + [NOMES[d["tipo"]], d["especificacao"]]) if d["circuitos"] \
            else f"{NOMES[d['tipo']]} {d['especificacao']}"
    return lista, regras.espacos_de_reserva(circuitos)


def ordenar(lista, ordem):
    """A ``lista`` na ordem dos ``ids`` guardados. Quem não está na ordem (circuito novo) entra logo depois do
    dispositivo que vem antes dele na ordem natural; os ids que não existem mais são ignorados."""
    por_id = {d["id"]: d for d in lista}
    resultado = [por_id[i] for i in dict.fromkeys(ordem) if i in por_id]
    if not resultado:
        return list(lista)
    postos = {d["id"] for d in resultado}
    for n, d in enumerate(lista):
        if d["id"] in postos:
            continue
        anterior = next((k for k, r in enumerate(resultado) if n and r["id"] == lista[n - 1]["id"]), -1)
        resultado.insert(anterior + 1, d)
        postos.add(d["id"])
    return resultado


def fileiras(modulos):
    """(módulos por fileira, fileiras) da caixa comercial que cabe ``modulos``."""
    total = regras._comercial(max(1, modulos), regras.MODULOS_QUADRO, "Quadro") \
        if modulos <= regras.MODULOS_QUADRO[-1] else modulos
    por_fileira = 12 if total <= 48 else 18 if total <= 72 else 24
    return por_fileira, max(1, math.ceil(total / por_fileira))


def distribuir(lista, por_fileira, quebras=()):
    """Posição (fileira, módulo inicial) de cada dispositivo; quem não cabe no fim da fileira, ou está nas
    ``quebras`` (ids), vai à próxima."""
    fileira, modulo, posicoes = 0, 0, []
    for d in lista:
        if modulo > 0 and (modulo + d["polos"] > por_fileira or d.get("id") in quebras):
            fileira, modulo = fileira + 1, 0
        posicoes.append((fileira, modulo))
        modulo += d["polos"]
    return posicoes, fileira + 1


def distribuir_lados(lista, lados=None, letras="F"):
    """Espinha de peixe: (lado "E" ou "D", posição de cima para baixo) de cada disjuntor e as posições ocupadas.

    Como no barramento real, a posição dá a fase: a posição ``m`` dos dois lados sai da fase ``letras[m % n]``
    (R, S, T, R...). Cada disjuntor vai para a primeira posição livre em que as fases são as do circuito, no
    lado pedido em ``lados`` {id: lado} ou no que tiver a mais alta; sem fase definida, serve qualquer uma.

    Returns:
        ([(lado, posição)], {(lado, posição)} ocupadas).
    """
    lados = lados or {}
    n, ocupadas, posicoes = len(letras), set(), []
    for d in lista:
        fases = {f for f in d.get("fases", "") if f in letras}
        if len(fases) != min(d["polos"], n):
            fases = None
        pedido = lados.get(d.get("id"))
        m = 0
        while True:
            faixa = range(m, m + d["polos"])
            lado = next((s for s in ((pedido,) if pedido in ("E", "D") else ("E", "D"))
                         if not any((s, k) in ocupadas for k in faixa)), None)
            if lado and (fases is None or {letras[k % n] for k in faixa} == fases):
                break
            m += 1
        posicoes.append((lado, m))
        ocupadas |= {(lado, k) for k in faixa}
    return posicoes, ocupadas


def configuracao(dados=None):
    """A configuração do quadro (``CONFIG_PADRAO``) com os valores de ``dados`` que são válidos.

    Args:
        dados: dicionário ou o JSON dele (a propriedade gravada na planilha do quadro).
    """
    if isinstance(dados, str):
        try:
            dados = json.loads(dados) if dados.strip() else {}
        except ValueError:
            dados = {}
    resultado = {k: (type(v)(v) if isinstance(v, (list, dict)) else v) for k, v in CONFIG_PADRAO.items()}
    for chave, padrao in CONFIG_PADRAO.items():
        valor = (dados or {}).get(chave) if isinstance(dados, dict) else None
        if valor is None:
            continue
        if isinstance(padrao, bool):
            resultado[chave] = bool(valor)
        elif isinstance(padrao, (int, float)):
            resultado[chave] = max(0, regras.numero(valor))
        elif isinstance(valor, type(padrao)):
            resultado[chave] = valor
    for chave in ("modulos_por_fileira", "fileiras", "escala"):
        resultado[chave] = int(resultado[chave])
    return resultado


def pentes(dispositivos_, fases=3):
    """Barramentos tipo pente: um por sequência de dois ou mais disjuntores vizinhos na fileira que saem do mesmo
    lugar (do geral ou do mesmo DR). Devolve [{'x0', 'x1', 'z', 'dentes' [x], 'fileira', 'circuitos', 'polos'}]."""
    grupos, anterior = [], None
    for d in dispositivos_:
        if d["tipo"] != "disjuntor" or d["lado"]:
            anterior = None
            continue
        vizinho = (anterior is not None and anterior["fileira"] == d["fileira"]
                   and anterior["modulo"] + anterior["polos"] == d["modulo"]
                   and anterior["alimentacao"] == d["alimentacao"])
        if vizinho:
            grupos[-1].append(d)
        else:
            grupos.append([d])
        anterior = d
    resultado = []
    for grupo in grupos:
        if len(grupo) < 2:
            continue
        primeiro, ultimo = grupo[0], grupo[-1]
        resultado.append({
            "x0": primeiro["x"] + 2, "x1": ultimo["x"] + ultimo["largura"] - 2,
            "z": primeiro["z"] + primeiro["altura"] + 1.0, "fileira": primeiro["fileira"],
            "dentes": [d["x"] + MODULO_MM * (i + 0.5) for d in grupo for i in range(d["polos"])],
            "circuitos": [c for d in grupo for c in d["circuitos"]], "polos": sum(d["polos"] for d in grupo)})
    return resultado


def _bloco(x0, y0, z0, dx, dy, dz):
    return {"origem": (x0, y0, z0), "dims": (dx, dy, dz)}


def _blocos_do_dispositivo(d, y_corpo):
    """(blocos do corpo, bloco da alavanca ou None). Na fileira o corpo é alto; na espinha de peixe, deitado."""
    alto, fundo = CORPO_MM
    x, z, largura, altura = d["x"], d["z"], d["largura"], d["altura"]
    ax, ay, az = ALAVANCA_MM
    if d["lado"]:
        blocos = [_bloco(x, y_corpo, z, largura, fundo * 0.55, altura),
                  _bloco(x + alto * 0.25, y_corpo, z, alto * 0.5, fundo, altura)]
        comprimento = min(altura - 4, ax + (d["polos"] - 1) * MODULO_MM)
        return blocos, _bloco(x + (largura - az) / 2, y_corpo + fundo, z + (altura - comprimento) / 2, az, ay,
                              comprimento)
    blocos = [_bloco(x, y_corpo, z, largura, fundo * 0.55, altura),                    # base larga
              _bloco(x, y_corpo, z + alto * 0.25, largura, fundo, alto * 0.5)]         # frente
    if d["tipo"] in ("dr", "idr"):  # botão de teste
        blocos.append(_bloco(x + largura - 7, y_corpo + fundo, z + alto * 0.62, 5, 3, 5))
    if d["tipo"] == "dps":
        return blocos, None
    comprimento = min(largura - 4, ax + (d["polos"] - 1) * MODULO_MM)
    return blocos, _bloco(x + (largura - comprimento) / 2, y_corpo + fundo, z + (altura - az) / 2, comprimento, ay, az)


def montar(quadro, circuitos, config=None):
    """Montagem do quadro: a posição de cada dispositivo e as peças 3D.

    O barramento de fases é o de ``core.quadro.tipo_barramento``. **Pente**: tudo em fileiras DIN, com um pente
    por cima dos disjuntores vizinhos. **Espinha de peixe**: a fileira de entrada (geral, DPS e IDR) em cima, as
    barras verticais no centro com os disjuntores deitados dos dois lados e, embaixo, em fileiras, os DR com os
    disjuntores que saem deles (não podem sair da espinha, que fica antes do DR).

    Args:
        config: ``configuracao`` (ordem, quebras, lados, medidas pedidas), dicionário ou JSON.
    Returns:
        {'dimensoes': (largura, profundidade, altura), 'por_fileira', 'fileiras', 'modulos', 'modulos_ocupados',
         'reserva', 'tipo_barramento', 'dispositivos' (com 'x', 'z', 'largura', 'altura' do corpo visto de frente,
         'lado', 'fileira', 'modulo', 'posicao'), 'livres' (módulos sem dispositivo, com 'reserva' e 'rotulo'),
         'centros' [(nome da fileira, z)], 'barras', 'derivacoes', 'pentes', 'barra_neutro', 'barra_terra',
         'espinha' (z0, z1) ou None, 'config', 'avisos', 'pecas': [{'tipo', 'rotulo', 'especificacao',
         'circuitos', 'cor', 'blocos'}]}.
    """
    c = configuracao(config)
    avisos = []
    lista, reserva = dispositivos(quadro, circuitos)
    lista = [dict({"alimentacao": "", "fases": "", "corrente": 0.0}, **d) for d in ordenar(lista, c["ordem"])]
    ocupados = sum(d["polos"] for d in lista)
    fases = max(1, min(3, int(regras.numero(quadro.get("numero_fases"), 1))))
    letras = "RST"[:fases] if fases > 1 else "F"
    tipo = regras.tipo_barramento(quadro)
    laterais = [d for d in lista if d["tipo"] == "disjuntor" and not d["alimentacao"]] if tipo == regras.ESPINHA else []
    if tipo == regras.ESPINHA and not laterais:
        avisos.append("Espinha de peixe sem circuito que saia direto do barramento (todos têm DR próprio ou de "
                      "grupo): montado em fileiras, com pente")
        tipo = regras.PENTE
    quebras = set(c["quebras"])
    por_modulo = c["modulos_por_fileira"]
    if por_modulo and lista:
        por_modulo = max(por_modulo, max(d["polos"] for d in lista))
    # --- distribuição nas fileiras e nos lados ---
    if tipo == regras.PENTE:
        por_fileira, n_fileiras = fileiras(ocupados + reserva)
        if por_modulo:
            por_fileira, n_fileiras = por_modulo, max(1, math.ceil((ocupados + reserva) / por_modulo))
        posicoes, usadas = distribuir(lista, por_fileira, quebras)
        n_fileiras = max(n_fileiras, usadas, c["fileiras"])
        acima, em_cima, embaixo, abaixo, por_lado, lados = n_fileiras, list(zip(lista, posicoes)), [], 0, 0, []
    else:
        por_fileira = por_modulo or 12
        entrada = [d for d in lista if d["tipo"] in ("geral", "dps", "idr")]
        outros = [d for d in lista if d not in entrada and d not in laterais]
        posicoes, acima = distribuir(entrada, por_fileira, quebras) if entrada else ([], 0)
        em_cima = list(zip(entrada, posicoes))
        posicoes, abaixo = distribuir(outros, por_fileira, quebras) if outros else ([], 0)
        embaixo = [(d, (f + acima, m)) for d, (f, m) in zip(outros, posicoes)]
        lados, cheias = distribuir_lados(laterais, c["lados"], letras)
        por_lado = max(math.ceil((len(cheias) + reserva) / 2), 1 + max(k for _, k in cheias))
        por_lado = math.ceil(por_lado / fases) * fases
        n_fileiras = acima + abaixo
    # --- medidas da caixa ---
    alto = CORPO_MM[0]
    altura_espinha = por_lado * MODULO_MM + 2 * FOLGA_ESPINHA_MM if por_lado else 0.0
    vao_central = fases * PASSO_BARRA_ESPINHA_MM + 2 * FOLGA_BARRA_ESPINHA_MM
    largura = max(por_fileira * MODULO_MM if n_fileiras else 0.0, 2 * alto + vao_central if por_lado else 0.0) \
        + 2 * MARGEM_LATERAL_MM
    altura = n_fileiras * PASSO_FILEIRA_MM + altura_espinha + MARGEM_TOPO_MM + MARGEM_BASE_MM
    prof = PROFUNDIDADE_MM
    minimas = (largura, altura, prof)
    pedidas = [c["largura"], c["altura"], c["profundidade"]]
    for nome, pedida, minima in zip(("largura", "altura", "profundidade"), pedidas, minimas):
        if 0 < pedida < minima:
            avisos.append(f"A {nome} pedida para a caixa ({pedida:.0f} mm) é menor que a da montagem: "
                          f"usados {minima:.0f} mm")
    largura, altura, prof = (max(p, m) for p, m in zip(pedidas, minimas))
    x0, z_topo, y_fundo = -largura / 2, altura / 2, -prof / 2
    sobra = (altura - minimas[1]) / 2  # caixa maior que a montagem: o que sobra vai para cima e para baixo
    t = PAREDE_MM
    # --- posição de cada dispositivo ---
    z = z_topo - MARGEM_TOPO_MM - sobra
    centros, espinha = [], None
    for i in range(n_fileiras):
        if por_lado and i == acima:
            espinha = (z - altura_espinha, z)
            z -= altura_espinha
        centros.append((f"F{i + 1}", z - PASSO_FILEIRA_MM / 2))
        z -= PASSO_FILEIRA_MM
    if por_lado and espinha is None:
        espinha = (z - altura_espinha, z)
        z -= altura_espinha
    z_base = z - MARGEM_BASE_MM / 2
    x_inicio = -por_fileira * MODULO_MM / 2

    def na_fileira(d, fileira, modulo):
        nome, zc = centros[fileira]
        return dict(d, lado="", fileira=fileira, modulo=modulo, x=x_inicio + modulo * MODULO_MM + 0.3, z=zc - alto / 2,
                    largura=d["polos"] * MODULO_MM - 0.6, altura=alto, posicao=f"{nome} M{modulo + 1}")

    def na_espinha(d, lado, modulo):
        x = -vao_central / 2 - alto if lado == "E" else vao_central / 2
        topo = espinha[1] - FOLGA_ESPINHA_MM - modulo * MODULO_MM
        return dict(d, lado=lado, fileira=None, modulo=modulo, x=x, z=topo - d["polos"] * MODULO_MM + 0.3, largura=alto,
                    altura=d["polos"] * MODULO_MM - 0.6, posicao=f"{lado}{modulo + 1}")

    montados = [na_fileira(d, *p) for d, p in em_cima + embaixo]
    montados += [na_espinha(d, *p) for d, p in zip(laterais, lados)]
    ordem = {d["id"]: n for n, d in enumerate(lista)}
    montados.sort(key=lambda d: ordem[d["id"]])
    # --- módulos livres: primeiro os depois do último dispositivo de cada fileira ou lado ---
    ocupadas = {(d["lado"] or d["fileira"], d["modulo"] + i) for d in montados for i in range(d["polos"])}
    livres = []
    vazio = {"polos": 1, "tipo": "livre"}
    if por_lado:
        livres += [na_espinha(vazio, lado, m) for m in range(por_lado) for lado in "ED" if (lado, m) not in ocupadas]
    faixa = range(n_fileiras) if tipo == regras.PENTE else range(0)
    nas_fileiras = [(f, m) for f in range(n_fileiras) for m in range(por_fileira) if (f, m) not in ocupadas]
    ultima = max(((d["fileira"], d["modulo"]) for d in montados if not d["lado"]), default=(0, -1))
    nas_fileiras.sort(key=lambda p: (p[0] not in faixa, p <= ultima, p))
    livres += [na_fileira(vazio, f, m) for f, m in nas_fileiras]
    numeros = [rotulo_do_circuito(r) for r in circuitos if regras.eh_reserva(r) and regras.numero(r.get("Disjuntor")) <= 0]
    for n, livre in enumerate(livres):
        livre["reserva"] = n < reserva
        livre["rotulo"] = numeros[n] if n < min(len(numeros), reserva) else ""
    # --- barramentos ---
    lista_pentes = pentes(montados)
    barras, derivacoes = [], []
    if espinha:
        base, topo = espinha[0] + 6, espinha[1] - 6
        posicao_x = {f: (i - (fases - 1) / 2) * PASSO_BARRA_ESPINHA_MM for i, f in enumerate(letras)}
        barras = [{"fase": f, "x": x, "z0": base, "z1": topo} for f, x in posicao_x.items()]
        for d in montados:
            if not d["lado"]:
                continue
            for i in range(d["polos"]):
                f = letras[(d["modulo"] + i) % fases]  # a posição dá a fase
                ponta = d["x"] + alto - 10 if d["lado"] == "E" else d["x"] + 10
                derivacoes.append({"fase": f, "x0": min(posicao_x[f], ponta), "x1": max(posicao_x[f], ponta),
                                   "barra": posicao_x[f], "z": d["z"] + d["altura"] + 0.3 - MODULO_MM * (i + 0.5)})
    comprimento_barra = largura - 2 * MARGEM_LATERAL_MM + 30
    meia = comprimento_barra * 0.45 / 2
    barra_neutro = {"x0": -meia, "x1": meia, "z": z_base + 16} if regras.verdadeiro(quadro.get("neutro", "")) else None
    barra_terra = {"x0": -meia, "x1": meia, "z": z_base - 16} if regras.verdadeiro(quadro.get("terra", "")) else None

    # --- peças 3D ---
    pecas = []

    def peca(tipo_peca, rotulo, blocos, especificacao="", circuitos_=()):
        pecas.append({"tipo": tipo_peca, "rotulo": rotulo, "especificacao": especificacao,
                      "circuitos": list(circuitos_), "cor": CORES.get(tipo_peca, (0.7, 0.7, 0.7)), "blocos": blocos})

    modulos = por_fileira * n_fileiras + 2 * por_lado
    peca("caixa", "Caixa do quadro", [
        _bloco(x0, y_fundo, -altura / 2, largura, t, altura),                      # fundo
        _bloco(x0, y_fundo, -altura / 2, t, prof, altura),                         # lateral esquerda
        _bloco(-x0 - t, y_fundo, -altura / 2, t, prof, altura),                    # lateral direita
        _bloco(x0, y_fundo, z_topo - t, largura, prof, t),                         # topo
        _bloco(x0, y_fundo, -altura / 2, largura, prof, t),                        # base
    ], f"{modulos} módulos DIN, {largura:.0f} x {altura:.0f} x {prof:.0f} mm")
    y_placa = y_fundo + t
    peca("fundo", "Placa de montagem", [_bloco(x0 + 15, y_placa, -altura / 2 + 15, largura - 30, 2.0, altura - 30)])
    y_trilho = y_placa + 2.0 + 8.0  # espaçadores do trilho
    largura_trilho = por_fileira * MODULO_MM + 20.0
    trilhos = [_bloco(-largura_trilho / 2, y_trilho, zc - TRILHO_MM[0] / 2, largura_trilho, TRILHO_MM[1], TRILHO_MM[0])
               for _, zc in centros]
    if espinha:
        trilhos += [_bloco(lado * (vao_central + alto) / 2 - TRILHO_MM[0] / 2, y_trilho, espinha[0] + 6, TRILHO_MM[0],
                           TRILHO_MM[1], altura_espinha - 12) for lado in (-1, 1)]
    peca("trilho", "Trilhos DIN TS35", trilhos)
    y_corpo = y_trilho + TRILHO_MM[1]
    alavancas = []
    for d in montados:
        blocos, alavanca = _blocos_do_dispositivo(d, y_corpo)
        peca(d["tipo"], d["rotulo"], blocos, d["especificacao"], d["circuitos"])
        if alavanca:
            alavancas.append(alavanca)
    if alavancas:
        peca("alavanca", "Alavancas", alavancas)
    corrente = regras.corrente_do_barramento(quadro)
    corrente_texto = f", {corrente} A" if corrente else ""
    isoladores = []
    if espinha:
        blocos = [_bloco(b["x"] - 6, y_corpo + 8, b["z0"], 12, 5, b["z1"] - b["z0"]) for b in barras]
        blocos += [_bloco(d["x0"], y_corpo + 13, d["z"] - 4, d["x1"] - d["x0"], 3, 8) for d in derivacoes]
        isoladores += [_bloco(b["x"] - 8, y_placa + 2, z_, 16, y_corpo + 6 - y_placa, 16)
                       for b in barras for z_ in (b["z0"] + 2, b["z1"] - 18)]
        peca("fases", "Barramento tipo espinha de peixe", blocos,
             f"{fases} barra(s) com {len(derivacoes)} derivações{corrente_texto}",
             [r for d in montados if d["lado"] for r in d["circuitos"]])
    if lista_pentes:
        blocos = [_bloco(p["x0"], y_corpo + 22, p["z"], p["x1"] - p["x0"], 6, ALTURA_PENTE_MM) for p in lista_pentes]
        blocos += [_bloco(x - 2.5, y_corpo + 24, p["z"] - 8, 5, 2, 8) for p in lista_pentes for x in p["dentes"]]
        peca("fases", "Barramento tipo pente", blocos, f"{len(lista_pentes)} pente(s){corrente_texto}",
             [r for p in lista_pentes for r in p["circuitos"]])

    def barra(b):
        isoladores.extend(_bloco(sx - 9, y_placa + 2, b["z"] - 9, 18, 20, 18) for sx in (b["x0"] + 15, b["x1"] - 15))
        return _bloco(b["x0"], y_placa + 22, b["z"] - 10, b["x1"] - b["x0"], 5.0, 20.0)

    if barra_neutro:
        peca("neutro", "Barramento de neutro", [barra(barra_neutro)])
    if barra_terra:
        peca("terra", "Barramento de terra (PE)", [barra(barra_terra)])
    if isoladores:
        peca("isolador", "Isoladores", isoladores)
    peca("porta", "Porta", [_bloco(x0, -y_fundo, -altura / 2, largura, 2.0, altura)])
    for p in pecas:  # monta com a porta em +y e espelha: a frente fica em −y
        for b in p["blocos"]:
            (x, y, z), (dx, dy, dz) = b["origem"], b["dims"]
            b["origem"] = (x, -(y + dy), z)
    return {"dimensoes": (largura, prof, altura), "por_fileira": por_fileira, "fileiras": n_fileiras,
            "modulos": modulos, "modulos_ocupados": ocupados, "reserva": reserva, "tipo_barramento": tipo,
            "dispositivos": montados, "livres": livres, "centros": centros, "barras": barras,
            "derivacoes": derivacoes, "pentes": lista_pentes, "barra_neutro": barra_neutro, "barra_terra": barra_terra,
            "espinha": espinha, "config": c, "avisos": avisos, "pecas": pecas}

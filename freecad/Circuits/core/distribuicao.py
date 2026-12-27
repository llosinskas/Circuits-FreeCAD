"""Alimentadores dos quadros e queda de tensão total, da entrada ao último ponto (NBR 5410, 6.2.7).

Os quadros formam uma árvore pela ``origem`` de cada um. O alimentador de um quadro é o cabo de entrada
dele (``bitola``), do quadro de cima (ou do medidor) até ele. A queda de cada alimentador é calculada com a
corrente de demanda do quadro mais a dos quadros abaixo dele; somando os alimentadores do caminho e a queda
do pior circuito sai a queda total, comparada com o parâmetro ``queda_total`` do projeto.

O quadro de baixo que já é um circuito do quadro de cima não é somado de novo. A soma das correntes não tem
diversidade entre os quadros: a favor da segurança.

Unidades: correntes em A, comprimentos em m, seções em mm², tensões em V, quedas em %.
"""
import math
import re

from freecad.Circuits.core import disjuntor_geral, nbr5410
from freecad.Circuits.core import quadro as regras

FATOR_POTENCIA = 0.92  # nos cabos grossos a reatância pesa: vale a maior queda entre cos φ = 1 e este
COLUNAS = ["Quadro", "Alimentado por", "Corrente [A]", "Disjuntor geral [A]", "Comprimento [m]",
           "Origem do comprimento", "Cabo [mm²]", "Queda do alimentador [%]", "Queda até o quadro [%]",
           "Pior circuito", "Queda do circuito [%]", "Queda total [%]", "Situação", "Cabo que atende [mm²]"]
FONTES = {"digitado": "digitado", "rede": "eletrodutos", "circuito": "circuito do quadro de cima", "": ""}
ENTRADA = "entrada"
_PARECE_QUADRO = re.compile(r"^Q(D|F|GBT|TA|L)[\w.-]*$", re.IGNORECASE)


def _normal(texto):
    return str(texto or "").strip().casefold()


def _br(valor, casas=1):
    return f"{valor:.{casas}f}".replace(".", ",")


def _secao(valor):
    return f"{valor:g}".replace(".", ",")


# --- árvore -------------------------------------------------------------------------

def arvore(quadros, outras_origens=()):
    """Quadro de cima de cada quadro, pela ``origem``.

    Args:
        quadros: dicionários com ``id``, ``nome``, ``nomes`` (como ele pode ser citado) e ``origem``.
        outras_origens: nomes válidos que não são quadros com planilha (medição, QTA).
    Returns:
        ({id: id do quadro de cima, ou None na entrada}, avisos).
    """
    por_nome, avisos, pais = {}, [], {}
    for q in quadros:
        for nome in q["nomes"]:
            por_nome.setdefault(_normal(nome), q["id"])
    por_nome.pop("", None)
    outras = {_normal(nome) for nome in outras_origens}
    for q in quadros:
        origem = _normal(q["origem"])
        pais[q["id"]] = por_nome.get(origem)
        if origem and pais[q["id"]] is None and origem not in outras and _PARECE_QUADRO.match(origem):
            avisos.append(f"{q['nome']}: a origem \"{str(q['origem']).strip()}\" não é um quadro do projeto; "
                          "considerei que ele vem da entrada.")
    for q in quadros:
        vistos, atual = {q["id"]}, pais[q["id"]]
        while atual is not None:
            if atual == q["id"]:
                pais[q["id"]] = None
                avisos.append(f"{q['nome']}: a origem forma um ciclo (um quadro alimenta o outro); "
                              "considerei que ele vem da entrada.")
                break
            if atual in vistos:
                break
            vistos.add(atual)
            atual = pais[atual]
    return pais, avisos


def _de_cima_para_baixo(quadros, pais):
    """[(quadro, nível)], cada quadro seguido dos que ele alimenta."""
    ordem = []

    def descer(pai, nivel):
        for q in quadros:
            if pais[q["id"]] == pai:
                ordem.append((q, nivel))
                descer(q["id"], nivel + 1)

    descer(None, 0)
    return ordem


# --- queda --------------------------------------------------------------------------

def base_da_queda(dados, fases, parametros):
    """(fases da fórmula, tensão [V], fator) de ``nbr5410.queda_tensao`` para o alimentador do quadro.

    Com duas fases e neutro (sistema em estrela), o neutro leva a mesma corrente das fases e a queda em cada
    uma é R·I·(1 + cos 60°) = 1,5·R·I, 0,75 da ida e volta (2·R·I). Sem neutro, vale a tensão entre fases.
    """
    fn = disjuntor_geral.tensao_de_fase(dados, fases, parametros)
    if fases == 3:
        return 3, fn * math.sqrt(3), 1.0
    if fases == 2 and not regras.verdadeiro(dados.get("neutro", "")):
        return 1, fn * math.sqrt(3), 1.0
    return 1, fn, 0.75 if fases == 2 else 1.0


def queda(corrente, comprimento, secao, n_fases, tensao, parametros, fator=1.0):
    """Queda [%]: a maior entre cos φ = 1 e cos φ = ``FATOR_POTENCIA`` (com a reatância do cabo)."""
    material = (parametros or {}).get("material", "cobre")
    return fator * max(nbr5410.queda_tensao(corrente, comprimento, secao, tensao, n_fases, fator_potencia=fp,
                                            material=material) for fp in (1.0, FATOR_POTENCIA))


def queda_do_circuito(circuito, comprimento, parametros):
    """Queda [%] do circuito com o cabo da planilha (cos φ = 1, como no memorial); None sem os dados."""
    corrente, secao, tensao = (regras.numero(circuito.get(c)) for c in ("Corrente", "Cabo", "Tensao"))
    if min(corrente, secao, tensao) <= 0:
        return None
    if comprimento <= 0:
        gravada = regras.numero(circuito.get("Queda"))
        return gravada if gravada > 0 else None
    return nbr5410.queda_tensao(corrente, comprimento, secao, tensao, regras.fases_do_circuito(circuito),
                                material=(parametros or {}).get("material", "cobre"))


# --- cálculo ------------------------------------------------------------------------

def _circuito_do_filho(pai, filho):
    """O circuito do quadro de cima que alimenta o de baixo: pelo número ou pelo nome dele no destino."""
    numero = str(filho.get("circuito", "")).strip()
    for c in pai["circuitos"]:
        if numero and str(c.get("N_circuito", "")).strip() == numero:
            return c
    for c in pai["circuitos"]:
        destino = str(c.get("Destino", ""))
        if any(nome and re.search(rf"(?<![\w]){re.escape(str(nome).strip())}(?![\w])", destino, re.IGNORECASE)
               for nome in filho["nomes"]):
            return c
    return None


def _numero(circuito):
    return str(circuito.get("N_circuito", "")).strip()


def calcular(quadros, parametros, outras_origens=()):
    """Alimentador de cada quadro, queda acumulada, pior circuito e o cabo que atende.

    Args:
        quadros: dicionários com ``id``, ``nome``, ``nomes``, ``origem``, ``dados`` (linha 3 completa, de
            ``core.disjuntor_geral.completar``), ``circuitos`` (completos), ``circuito`` (número do circuito do
            quadro de cima, se informado no símbolo), ``comprimento`` digitado [m], ``rede`` (comprimento
            pelos eletrodutos [m], {id do quadro de cima, ou None na entrada: m} ou None) e ``comprimentos`` {número do circuito: m} pelos eletrodutos,
            ``geral_automatico`` e ``bitola_automatica`` (em branco na planilha: calculados com os quadros de baixo).
        parametros: de ``core.parametros.ler``.
    Returns:
        dict com ``alimentadores`` (de cima para baixo), ``avisos`` e ``limite`` (``queda_total``).
        ``queda`` é None sem comprimento ou sem cabo; ``ok`` é None quando falta algo no caminho.
    """
    p = parametros or {}
    limite, terminal = float(p.get("queda_total", 7.0)), float(p.get("queda_terminal", 4.0))
    pais, avisos = arvore(quadros, outras_origens)
    por_id = {q["id"]: q for q in quadros}
    ordem = _de_cima_para_baixo(quadros, pais)
    linhas = {}

    circuito_de = {}
    for q, _ in ordem:
        pai = pais[q["id"]]
        circuito_de[q["id"]] = _circuito_do_filho(por_id[pai], q) if pai is not None else None

    correntes, gerais = {}, {}
    for q, _ in reversed(ordem):  # de baixo para cima: cada um soma os que alimenta
        ativos = [c for c in q["circuitos"] if not regras.eh_reserva(c)]
        corrente = disjuntor_geral.corrente_de_projeto(q["dados"], ativos, p)
        ja_e_total = not ativos and regras.numero(q["dados"].get("potencia_demanda")) > 0
        if not ja_e_total:
            corrente += sum(correntes[f["id"]] for f in quadros
                            if pais[f["id"]] == q["id"] and circuito_de[f["id"]] is None)
        geral = regras.numero(q["dados"].get("corrente_nominal_disjuntor"))
        if q.get("geral_automatico"):  # em branco: também para os quadros de baixo e acima do geral deles
            de_baixo = max((gerais[f["id"]] for f in quadros
                            if pais[f["id"]] == q["id"] and circuito_de[f["id"]] is None), default=0)
            geral = max(geral, next((i for i in disjuntor_geral.CORRENTES if i >= corrente and i > de_baixo), geral)
                        if de_baixo else 0)
        gerais[q["id"]] = geral
        correntes[q["id"]] = corrente if corrente > 0 else geral
        if 0 < geral < corrente - 0.05:
            avisos.append(f"{q['nome']}: a corrente com os quadros que ele alimenta ({_br(corrente)} A) passa do "
                          f"disjuntor geral de {_br(geral, 0)} A.")

    for q, nivel in ordem:
        dados, pai = q["dados"], pais[q["id"]]
        fases = disjuntor_geral.fases_do_quadro(dados, q["circuitos"])
        do_pai = circuito_de[q["id"]]
        secao = regras.numero(dados.get("bitola"))
        if q.get("bitola_automatica"):
            secao = float(_cabo_do_disjuntor(gerais[q["id"]], fases, p) or 0)
        pela_rede = q["rede"].get(pai) if isinstance(q.get("rede"), dict) else q.get("rede")
        comprimento, fonte = next(((float(m), f) for m, f in (
            (q.get("comprimento") or 0, "digitado"), (pela_rede or 0, "rede"),
            (regras.numero((do_pai or {}).get("Comprimento")), "circuito")) if m > 0), (0.0, ""))
        if do_pai is not None:
            cabo = regras.numero(do_pai.get("Cabo"))
            if cabo > 0 and secao > 0 and cabo != secao:
                avisos.append(f"{q['nome']}: o circuito C{_numero(do_pai)} do {por_id[pai]['nome']} tem cabo de "
                              f"{_secao(cabo)} mm² e o cabo de entrada do quadro, {_secao(secao)} mm²; é o mesmo cabo, "
                              "deixe os dois iguais (usei o de entrada).")
        n, tensao, fator = base_da_queda(dados, fases, p)
        linha = {
            "id": q["id"], "nome": q["nome"], "pai": pai, "nivel": nivel,
            "origem": por_id[pai]["nome"] if pai is not None else (str(q["origem"]).strip() or ENTRADA),
            "corrente": correntes[q["id"]], "disjuntor": gerais[q["id"]],
            "disjuntor_da_planilha": regras.numero(dados.get("corrente_nominal_disjuntor")),
            "fases": fases, "neutro": regras.verdadeiro(dados.get("neutro", "")) or fases == 1,
            "terra": regras.verdadeiro(dados.get("terra", "")), "secao": secao, "comprimento": comprimento,
            "fonte": fonte, "por_circuito": _numero(do_pai) if do_pai is not None else "",
            "base": (n, tensao, fator), "limite": limite,
        }
        linha["queda"] = (queda(linha["corrente"], comprimento, secao, n, tensao, p, fator)
                          if comprimento > 0 and secao > 0 else None)
        if secao <= 0:
            avisos.append(f"{q['nome']}: sem cabo de entrada (preencha bitola ou o disjuntor geral).")
        _circuitos_terminais(linha, q, {_numero(c) for c in circuito_de.values()
                                        if c is not None and any(c is x for x in q["circuitos"])},
                             q["id"] in pais.values(), p, terminal, avisos)
        linhas[q["id"]] = linha

    for linha in linhas.values():
        caminho = _caminho(linha, linhas)
        linha["falta"] = [a["id"] for a in caminho if a["queda"] is None]
        linha["acumulada"] = sum(a["queda"] or 0.0 for a in caminho)
        linha["total"] = linha["acumulada"] + linha["pior"]["queda"]
        minima = _cabo_do_disjuntor(linha["disjuntor"], linha["fases"], p)
        linha["suporta"] = linha["secao"] <= 0 or minima is None or linha["secao"] >= minima
        atende = linha["total"] <= limite + 1e-9 and linha["pior"]["queda"] <= terminal + 1e-9 and linha["suporta"]
        linha["ok"] = False if not atende else (None if linha["falta"] else True)
        linha["sugerida"] = max(linha["secao"], minima or 0.0)
    _dimensionar(linhas, p, limite, terminal, avisos)
    return {"alimentadores": list(linhas.values()), "avisos": avisos, "limite": limite}


def _circuitos_terminais(linha, quadro, de_quadros, alimenta, parametros, terminal, avisos):
    """Preenche ``pior`` (a maior queda entre os circuitos) e ``sem_comprimento``.

    Args:
        de_quadros: números dos circuitos que alimentam outros quadros (não são terminais).
        alimenta: o quadro alimenta outros quadros.
    """
    pior, sem, ruins = None, [], []
    for c in quadro["circuitos"]:
        numero = _numero(c)
        if regras.eh_reserva(c) or numero in de_quadros:
            continue
        metros = float(quadro["comprimentos"].get(numero) or regras.numero(c.get("Comprimento")))
        valor = queda_do_circuito(c, metros, parametros)
        if valor is None:
            sem.append(numero)
            continue
        if valor > terminal + 1e-9:
            ruins.append(f"C{numero} ({_br(valor)} %)")
        if pior is None or valor > pior["queda"]:
            pior = {"numero": numero, "destino": str(c.get("Destino", "")).strip(), "queda": valor, "suposta": False}
    if pior is None and not sem and alimenta:  # só alimenta outros quadros: a queda dos circuitos é a deles
        pior = {"numero": "", "destino": "só quadros", "queda": 0.0, "suposta": False}
    linha["pior"] = pior or {"numero": "", "destino": "", "queda": terminal, "suposta": True}
    linha["sem_comprimento"] = sem
    if ruins:
        avisos.append(f"{quadro['nome']}: {', '.join(ruins)} acima de {_br(terminal, 0)} % só no circuito; aumente o cabo "
                      "do circuito, não o do alimentador.")


def _caminho(linha, linhas):
    """Alimentadores da entrada até o quadro."""
    caminho = [linha]
    while caminho[0]["pai"] is not None:
        caminho.insert(0, linhas[caminho[0]["pai"]])
    return caminho


def caminho(linha, resultado):
    """Alimentadores da entrada até o quadro, de cima para baixo."""
    return _caminho(linha, {a["id"]: a for a in resultado["alimentadores"]})


def _cabo_do_disjuntor(disjuntor, fases, parametros):
    """Menor seção que suporta o disjuntor geral, ou None sem disjuntor ou acima da tabela."""
    return disjuntor_geral._cabo_de_entrada(disjuntor, fases, parametros) if disjuntor > 0 else None


def _dimensionar(linhas, parametros, limite, terminal, avisos):
    """Aumenta as seções (``sugerida``) até todo quadro ficar no limite; ``total_sugerido`` é o resultado.

    A cada passo, no quadro que mais passa do limite, engrossa o alimentador do caminho com a maior queda. O
    circuito que sozinho passa do limite terminal conta só até ele: o conserto é no circuito.
    """
    def queda_com(a, secao):
        n, tensao, fator = a["base"]
        return queda(a["corrente"], a["comprimento"], secao, n, tensao, parametros, fator) \
            if a["comprimento"] > 0 and secao > 0 else 0.0

    def total(linha):
        return (sum(queda_com(a, a["sugerida"]) for a in _caminho(linha, linhas)) + min(linha["pior"]["queda"], terminal))

    impossiveis = set()
    while True:
        fora = [a for a in linhas.values() if a["id"] not in impossiveis and total(a) > limite + 1e-9]
        if not fora:
            break
        pior = max(fora, key=total)
        aumentaveis = [a for a in _caminho(pior, linhas)
                       if queda_com(a, a["sugerida"]) > 0 and a["sugerida"] < disjuntor_geral.SECOES_ENTRADA[-1]]
        if not aumentaveis:
            impossiveis.add(pior["id"])
            avisos.append(f"{pior['nome']}: nem com {_secao(disjuntor_geral.SECOES_ENTRADA[-1])} mm² a queda total fica em "
                          f"{_secao(limite)} %; aproxime o quadro da entrada ou use cabos em paralelo.")
            continue
        maior = max(aumentaveis, key=lambda a: queda_com(a, a["sugerida"]))
        maior["sugerida"] = float(next(s for s in disjuntor_geral.SECOES_ENTRADA if s > maior["sugerida"]))
    for linha in linhas.values():
        linha["sugerida"] = float(linha["sugerida"])
        linha["total_sugerido"] = total(linha)


# --- saídas -------------------------------------------------------------------------

def mudancas(resultado):
    """[(id, nome, seção atual, seção que atende)] dos alimentadores que precisam de cabo maior."""
    return [(a["id"], a["nome"], a["secao"], a["sugerida"]) for a in resultado["alimentadores"]
            if a["sugerida"] > a["secao"]]


def disjuntores_a_gravar(resultado):
    """{id: disjuntor geral [A]} dos quadros com o geral em branco em que os quadros de baixo pedem um maior."""
    return {a["id"]: a["disjuntor"] for a in resultado["alimentadores"] if a["disjuntor"] != a["disjuntor_da_planilha"]}


def situacao(linha, nomes=None):
    """Texto curto da verificação do quadro. ``nomes``: {id: nome}, para dizer onde falta o comprimento."""
    problemas = []
    if linha["total"] > linha["limite"] + 1e-9:
        problemas.append(f"Passa de {_secao(linha['limite'])} %")
    elif linha["ok"] is False and linha["suporta"]:
        problemas.append("Circuito acima do limite")
    if not linha["suporta"]:
        problemas.append("Cabo não suporta o disjuntor")
    if problemas:
        return "; ".join(problemas)
    if linha["falta"]:
        if linha["comprimento"] > 0 and linha["secao"] <= 0:
            return "Falta o cabo"
        outros = [(nomes or {}).get(i, i) for i in linha["falta"] if i != linha["id"]]
        return "Falta o comprimento" + ("" if linha["id"] in linha["falta"] else f" de {', '.join(outros)}")
    return "Atende, mas os quadros abaixo não" if linha["sugerida"] > linha["secao"] else "Atende"


def _pior_em_texto(linha):
    pior = linha["pior"]
    if pior["suposta"]:
        return "limite dos circuitos"
    return f"C{pior['numero']} {pior['destino']}".strip() if pior["numero"] else pior["destino"]


def tabela(resultado):
    """Linhas (textos) na ordem de ``COLUNAS``; o quadro de baixo vem recuado."""
    nomes = {a["id"]: a["nome"] for a in resultado["alimentadores"]}
    linhas = []
    for a in resultado["alimentadores"]:
        completo = not a["falta"]
        linhas.append([
            "   " * a["nivel"] + a["nome"], a["origem"], _br(a["corrente"]), _br(a["disjuntor"], 0) if a["disjuntor"] else "",
            _br(a["comprimento"]) if a["comprimento"] else "", FONTES[a["fonte"]], _secao(a["secao"]) if a["secao"] else "",
            _br(a["queda"], 2) if a["queda"] is not None else "", _br(a["acumulada"], 2) if completo else "",
            _pior_em_texto(a), _br(a["pior"]["queda"], 2) if a["pior"]["queda"] else "", _br(a["total"], 2) if completo else "",
            situacao(a, nomes), _secao(a["sugerida"]) if a["sugerida"] else ""])
    return linhas


def linhas_do_unifilar(linha):
    """Textos do alimentador embaixo da entrada do quadro; nada sem o comprimento do caminho todo."""
    if linha["falta"]:
        return []
    pior = linha["pior"]
    circuito = "limite" if pior["suposta"] else f"C{pior['numero']}"
    textos = [f"Alimentador: {_br(linha['comprimento']).removesuffix(',0')} m, queda {_br(linha['queda'], 2)} %"]
    if not pior["queda"]:
        return textos
    return textos + [f"Queda total: {_br(linha['acumulada'], 2)} + {_br(pior['queda'], 2)} ({circuito}) = "
                     f"{_br(linha['total'], 2)} %"]


def condutores(linha):
    """{(seção, função): metros} do alimentador, para o quantitativo; {} sem comprimento ou cabo."""
    if linha["comprimento"] <= 0 or linha["secao"] <= 0:
        return {}
    metros, secao = linha["comprimento"], float(linha["secao"])
    fios = {(secao, "fase"): metros * linha["fases"]}
    if linha["neutro"]:
        fios[(secao, "neutro")] = metros
    if linha["terra"]:
        fios[(float(nbr5410.secao_protecao(secao)), "terra")] = metros
    return fios


def relatorio(resultado):
    """Texto da janela do comando."""
    nomes = {a["id"]: a["nome"] for a in resultado["alimentadores"]}
    partes = []
    for a in resultado["alimentadores"]:
        recuo = "    " * a["nivel"]
        cabo = f"#{_secao(a['secao'])} mm²" if a["secao"] else "sem cabo"
        metros = f"{_br(a['comprimento'])} m ({FONTES[a['fonte']]})" if a["comprimento"] else "sem comprimento"
        texto = f"{recuo}{a['origem']} → {a['nome']}: {_br(a['corrente'])} A, {cabo}, {metros}"
        if not a["falta"]:
            texto += f"\n{recuo}    queda {_br(a['acumulada'], 2)} % até o quadro"
            if a["pior"]["queda"]:
                texto += f" + {_br(a['pior']['queda'], 2)} % ({_pior_em_texto(a)}) = {_br(a['total'], 2)} %"
        partes.append(f"{texto}\n{recuo}    {situacao(a, nomes)}")
    return "\n".join(partes)

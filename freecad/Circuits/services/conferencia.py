"""Conferência dos circuitos: desenha, por cima da planta, as linhas que ligam os elementos do mesmo circuito.

As linhas ficam num grupo à parte (propriedade ``conferencia_circuitos``, com o filtro usado), fora das
pastas dos pavimentos: não vão para as folhas, para os quantitativos nem para o IFC. As regras estão em
``core.conferencia``.
"""
import json
import statistics

import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import conferencia as regras
from freecad.Circuits.core.quadro import eh_reserva
from freecad.Circuits.core.simbolos import ampliacao
from freecad.Circuits.objects.switch import centro_do_simbolo
from freecad.Circuits.services import circuitos as servico_circuitos
from freecad.Circuits.services import identificacao, pavimentos, planilhas, rede

NOME_GRUPO = "Conferencia_circuitos"
MARCA = "conferencia_circuitos"  # no grupo: o filtro, em JSON
MARCA_LINHA = "conferencia_de"  # em cada linha e texto: [quadro, número] em JSON, ou [] nos sem circuito
RAIO_ANEL = 0.62  # raio do anel / tamanho do símbolo
ALTURA_TEXTO = 0.6  # altura do texto / tamanho do símbolo
LARGURA_LINHA = 3.0


# --- leitura da planta ------------------------------------------------------------------------------

def _potencia(obj):
    if getattr(obj, "tipo", "") == "tomada":  # tomada em Sketch
        return servico_circuitos._de_tomada_sketch(obj)["potencia_va"]
    return identificacao._potencia(obj)


def _visivel(obj):
    return bool(getattr(getattr(obj, "ViewObject", None), "Visibility", True))


def _ler(doc):
    """(elementos, quadros) da planta, nos formatos de ``core.conferencia``.

    Cada um traz também ``obj``, ``z`` e, nos quadros, ``planilha``.
    """
    elementos, quadros = [], []
    for caixa in rede.listar_caixas(doc):
        obj = doc.getObject(caixa["id"])
        if obj is None or caixa["tipo"] == "passagem":
            continue
        centro = centro_do_simbolo(obj)
        dados = {
            "id": obj.Name, "nome": obj.Label, "x": centro.x, "y": centro.y, "z": obj.Placement.Base.z, "obj": obj,
            "raio": identificacao._tamanho(obj) * RAIO_ANEL * ampliacao(getattr(obj, "Simbolo", "")), "pavimento": caixa["pavimento"], "tipo": caixa["tipo"],
            "circuito": caixa["circuito"], "quadro": caixa["quadro"], "comando": caixa["comando"], "potencia": None,
        }
        if caixa["tipo"] == "quadro":
            quadros.append(dict(dados, refs=caixa["refs"], planilha=caixa["planilha"]))
            dados.update(circuito=str(getattr(obj, "Circuito", "")).strip(), quadro=str(getattr(obj, "Quadro", "")).strip())
            if dados["circuito"]:  # quadro alimentado por um circuito de outro quadro
                elementos.append(dados)
            continue
        if caixa["tipo"] == "ponto":
            try:
                dados["potencia"] = _potencia(obj)
            except Exception as erro:
                App.Console.PrintWarning(f"Potência de {obj.Label} não lida: {erro}\n")
        elementos.append(dados)
    siglas = [str(q["obj"].Descricao).strip() for q in quadros]
    for quadro, sigla in zip(quadros, siglas):
        if sigla and siglas.count(sigla) == 1:  # repetida (dois quadros ainda com "QD"), vale o nome na árvore
            quadro["nome"] = sigla
    return elementos, quadros


def _circuitos_da_planilha(doc, quadros):
    """{nome do quadro: números dos circuitos da planilha dele, sem as reservas}."""
    listados = {}
    for quadro in quadros:
        planilha = quadro["planilha"] or next(
            (p for p in planilhas.listar_quadros(doc) if p.Label in quadro["refs"] or p.Name in quadro["refs"]), None)
        if planilha is None:
            continue
        try:
            listados[quadro["nome"]] = [c["N_circuito"] for c in planilhas.ler_circuitos(planilha) if not eh_reserva(c)]
        except Exception as erro:
            App.Console.PrintWarning(f"Circuitos de {planilha.Label} não lidos: {erro}\n")
    return listados


def _pavimentos_escondidos(doc, itens):
    """Nomes dos pavimentos desligados na árvore, ou com todos os símbolos escondidos."""
    por_pavimento = {}
    for item in itens:
        pav = pavimentos.pavimento_do_objeto(doc, item["obj"])
        por_pavimento.setdefault(item["pavimento"], []).append(
            _visivel(item["obj"]) and (pav is None or _visivel(pav)))
    escondidos = [nome for nome, visiveis in por_pavimento.items() if not any(visiveis)]
    return [] if len(escondidos) == len(por_pavimento) else escondidos


# --- seleção -------------------------------------------------------------------------------------------

def filtro_da_selecao(doc, selecao):
    """O que a seleção pede para conferir, ou None se ela não diz nada (conferir tudo).

    Um elemento pede o circuito dele; um quadro, todos os circuitos dele; uma linha da conferência, o circuito
    dela; um pavimento, tudo o que está nele.

    Returns:
        {'chaves': [[quadro, número]], 'pavimentos': [nomes]}.
    """
    nomes = {obj.Name for obj in selecao}
    circuitos, _, _ = regras.agrupar(*_ler(doc))
    chaves = [list(c["chave"]) for c in circuitos
              if (c["origem"] and c["origem"]["id"] in nomes) or any(m["id"] in nomes for m in c["membros"])]
    for obj in selecao:
        marca = json.loads(getattr(obj, MARCA_LINHA, "") or "[]")
        if marca and marca not in chaves:
            chaves.append(marca)
    andares = [obj.Label for obj in selecao if pavimentos.eh_pavimento(obj)]
    return {"chaves": chaves, "pavimentos": andares} if chaves or andares else None


# --- desenho ----------------------------------------------------------------------------------------------

def _grupo(doc):
    return next((obj for obj in doc.Objects if isinstance(getattr(obj, MARCA, None), str)), None)


def existe(doc):
    """Se as linhas de conferência estão desenhadas."""
    return _grupo(doc) is not None


def _apagar_linhas(doc):
    for obj in [o for o in doc.Objects if hasattr(o, MARCA_LINHA)]:
        doc.removeObject(obj.Name)


def remover(doc):
    """Apaga as linhas de conferência. Devolve False se não havia nenhuma."""
    grupo = _grupo(doc)
    _apagar_linhas(doc)
    if grupo is None:
        return False
    doc.removeObject(grupo.Name)
    doc.recompute()
    return True


def _por_cima(obj):
    """Desenha o objeto por cima das paredes na vista 3D (até o arquivo ser fechado)."""
    try:
        from pivy import coin

        profundidade = coin.SoDepthBuffer()
        profundidade.function = coin.SoDepthBuffer.ALWAYS
        obj.ViewObject.RootNode.insertChild(profundidade, 0)
    except Exception:
        pass  # sem isso, as linhas só ficam atrás das paredes


def _criar(doc, grupo, item, prefixo, z, altura_texto):
    """Um objeto com os arcos e os anéis do item (``prefixo``: o quadro), e um texto por rótulo, na cor do circuito."""
    marca = json.dumps(list(item["chave"] or ()))
    nome = f"C{item['chave'][1]}" if item["chave"] else "Sem circuito"
    if prefixo:
        nome = f"{prefixo} {nome}"
    if item["pavimento"]:
        nome = f"{nome} - {item['pavimento']}"
    formas = [Part.Arc(*(App.Vector(x, y, z) for x, y in arco)).toShape() for arco in item["arcos"]]
    formas += [Part.makeCircle(raio, App.Vector(x, y, z)) for x, y, raio in item["aneis"]]
    linhas = doc.addObject("Part::Feature", "Conferencia")
    linhas.Shape = Part.makeCompound(formas)
    linhas.Label = nome
    objetos = [linhas]
    for x, y, texto in item["textos"]:
        objetos.append(Draft.make_text(
            [texto], placement=App.Placement(App.Vector(x, y - altura_texto / 2, z), App.Rotation()), height=altura_texto))
    for obj in objetos:
        obj.addProperty("App::PropertyString", MARCA_LINHA, "Conferência", "Circuito ligado por esta linha")
        setattr(obj, MARCA_LINHA, marca)
        obj.setEditorMode(MARCA_LINHA, 2)
        grupo.addObject(obj)
        vista = getattr(obj, "ViewObject", None)
        if vista is None:
            continue
        for propriedade, valor in (("LineColor", item["cor"]), ("PointColor", item["cor"]), ("TextColor", item["cor"]),
                                   ("LineWidth", LARGURA_LINHA), ("PointSize", 1.0), ("DrawStyle", item["traco"]),
                                   ("Justification", "Center"), ("FontSize", altura_texto)):
            if hasattr(vista, propriedade):
                setattr(vista, propriedade, valor)
        _por_cima(obj)


def conferir(doc, filtro=None):
    """Liga com linhas os elementos de cada circuito, substituindo a conferência anterior.

    Args:
        filtro: de ``filtro_da_selecao``; None, todos os circuitos de todos os pavimentos visíveis.
    Returns:
        {'elementos': quantidade na planta, 'desenhou': se há alguma linha ou círculo, 'quantidade': circuitos
        desenhados, 'circuitos': os nomes deles em texto, por quadro, 'escondidos': pavimentos que não foram desenhados por estarem escondidos, 'pendencias': frases
        (com um pavimento só, as dos elementos dele; com circuitos escolhidos, nenhuma)}.
    """
    elementos, quadros = _ler(doc)
    circuitos, sem_circuito, sem_quadro = regras.agrupar(elementos, quadros)
    filtro = filtro or {"chaves": [], "pavimentos": []}
    chaves = {tuple(c) for c in filtro["chaves"]} or None
    andares, escondidos = set(filtro["pavimentos"]) or None, []
    if andares is None:
        escondidos = _pavimentos_escondidos(doc, elementos) if elementos else []
        andares = {e["pavimento"] for e in elementos} - set(escondidos)
    tamanho = statistics.median([e["raio"] / RAIO_ANEL / ampliacao(getattr(e["obj"], "Simbolo", "")) for e in elementos] or [0.0])
    itens = regras.tracar(circuitos, sem_circuito, chaves, andares, tamanho * ALTURA_TEXTO)

    com_quadro = len({c["quadro"] for c in circuitos}) > 1
    desenhados = list(dict.fromkeys(i["chave"] for i in itens if i["chave"]))
    por_quadro = {}
    for quadro, numero in desenhados:
        por_quadro.setdefault(quadro, []).append(f"C{numero}")
    resultado = {
        "elementos": len(elementos), "desenhou": bool(itens), "quantidade": len(desenhados), "escondidos": escondidos,
        "circuitos": "; ".join((f"{quadro}: " if com_quadro and quadro else "") + ", ".join(numeros)
                               for quadro, numeros in por_quadro.items()),
        "pendencias": [],
    }
    grupo = _grupo(doc)
    _apagar_linhas(doc)
    if not itens:
        if grupo is not None:
            doc.removeObject(grupo.Name)
        doc.recompute()
        return resultado
    if grupo is None:
        grupo = doc.addObject("App::DocumentObjectGroup", NOME_GRUPO)
        grupo.Label = "Conferência dos circuitos"
        grupo.addProperty("App::PropertyString", MARCA, "Conferência", "Circuitos e pavimentos mostrados")
        grupo.setEditorMode(MARCA, 2)
    setattr(grupo, MARCA, json.dumps(filtro))

    for item in itens:
        prefixo = item["chave"][0] if com_quadro and item["chave"] else ""
        _criar(doc, grupo, item, prefixo, max(m["z"] for m in item["membros"]), tamanho * ALTURA_TEXTO)
    if chaves is None and not filtro["pavimentos"]:
        resultado["pendencias"] = regras.pendencias(
            circuitos, sem_circuito, sem_quadro, len(quadros), _circuitos_da_planilha(doc, quadros))
    elif chaves is None:  # só um pavimento: o resto (planilha, quadros) é do projeto inteiro
        resultado["pendencias"] = regras.pendencias([], [e for e in sem_circuito if e["pavimento"] in andares], [], 0, {})
    doc.recompute()
    return resultado


def atualizar(doc):
    """Refaz as linhas, com o mesmo filtro, só se elas estão desenhadas (depois de mudar um circuito)."""
    grupo = _grupo(doc)
    if grupo is not None:
        conferir(doc, json.loads(getattr(grupo, MARCA) or "null"))

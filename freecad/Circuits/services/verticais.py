"""Subidas e descidas na planta e detalhes das verticais (``core.verticais``).

- ``desenhar_simbolos``: um objeto por pavimento e tipo (eletroduto ou
  eletrocalha) com os símbolos, e um texto por vertical, todos com a
  propriedade ``simbolo_vertical``, nas pastas Eletrodutos e Bandejas e leitos
  do pavimento. Recriados a cada uso.
- ``desenhar_detalhes``: grupo ``Detalhes_verticais`` com um detalhe em
  elevação por tipo de vertical (V1, V2...), recriado na posição em que estava.
- Prumadas: pontas soltas de eletroduto e terminais de eletrocalha no mesmo
  ponto em planta, em pavimentos diferentes (``prumadas``); ``gerar_3d_prumadas``
  faz o 3D delas, com a propriedade ``prumada_3d``.
"""
import math

import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import verticais as regras
from freecad.Circuits.services import bandejas, eletrodutos_planta, legenda, parametros, pavimentos, rede
from freecad.Circuits.services.estilo import nova_peca_3d
from freecad.Circuits.services.redesenho import Redesenho, marcar, recalcular, sem_selecionar

GRUPO_DETALHES = "Detalhes_verticais"
TAMANHO_SIMBOLO = 300.0
AFASTAMENTO_DA_LEGENDA = 8000.0  # os detalhes começam à direita da legenda
ESPACO_ENTRE_DETALHES = 500.0
_PASTA_DO_TIPO = {"eletroduto": "eletrodutos", "eletrocalha": "bandejas"}


def _cotas(doc):
    """{nome do pavimento: cota do piso [mm]}."""
    return {pav.Label: pavimentos.elevacao(pav) for pav in pavimentos.listar(doc)}


def _nas_subidas(doc):
    """{pavimento: [(x, y)]} das subidas verticais (``services.subidas``), ou {} se não der para ler."""
    try:
        from freecad.Circuits.services import subidas
        return subidas.pontos_por_pavimento(doc)
    except Exception:
        return {}


def _perto(p, pontos):
    return any(abs(p["x"] - x) <= regras.TOLERANCIA_PRUMADA_MM and abs(p["y"] - y) <= regras.TOLERANCIA_PRUMADA_MM
               for x, y in pontos)


def _pontas(doc):
    """Pontas soltas de eletrodutos e terminais de eletrocalhas, em todos os pavimentos, menos as que chegam
    a uma subida vertical (a subida já é a ligação entre os pavimentos)."""
    nas_subidas = _nas_subidas(doc)
    return [p for p in _todas_as_pontas(doc) if not _perto(p, nas_subidas.get(p["pavimento"], []))]


def _todas_as_pontas(doc):
    pontas = []
    for pav, resultado in eletrodutos_planta.analisar(doc).items():
        pontas += [dict(p, tipo="eletroduto", pavimento=pav) for p in resultado.get("pontas_soltas", [])]
    for pav, resultado in bandejas.analisar(doc).items():
        for c in resultado.get("conexoes", []):
            if c["peca"] == regras.bandejas.TERMINAL:
                pontas.append({"tipo": "eletrocalha", "x": c["x"], "y": c["y"], "pavimento": pav, "altura": c["altura"],
                               "largura": float(c["largura"]), "aba": float(c["aba"]), "tipo_bandeja": c["tipo"],
                               "angulo": c["angulo"], "nome": f"{regras.bandejas.nome_do_tipo(c['tipo'])}"})
    return pontas


def prumadas(doc):
    """Itens das prumadas entre pavimentos (``core.verticais.ligacoes_entre_pavimentos``)."""
    return regras.ligacoes_entre_pavimentos(_pontas(doc), _cotas(doc))


def pontas_de_prumada(doc, tipo=None):
    """{pavimento: [(x, y)]} das pontas que viraram prumada ou chegam a uma subida vertical (para não contar
    terminal nem avisar)."""
    resultado = {}
    for item in prumadas(doc):
        if item["nivel"] in (regras.TETO, regras.PISO) and tipo in (None, item["tipo"]):
            resultado.setdefault(item["pavimento"], []).append((item["x"], item["y"]))
    for pav, pontos in _nas_subidas(doc).items():  # as que chegam a uma subida vertical
        resultado.setdefault(pav, []).extend(pontos)
    return resultado


def avisos_de_pontas_soltas(doc):
    """Avisos das pontas de eletroduto sem caixa que também não são prumada."""
    em_prumada = pontas_de_prumada(doc, "eletroduto")
    avisos = []
    for pav, resultado in eletrodutos_planta.analisar(doc).items():
        for p in resultado.get("pontas_soltas", []):
            if _perto(p, em_prumada.get(pav, [])):
                continue
            avisos.append(f"Eletroduto {p['nome']}: ponta solta em ({p['x'] / 1000:.2f}; {p['y'] / 1000:.2f}) m"
                          f"{' no ' + pav if pav else ''}, sem caixa e sem prumada.")
    return avisos


def gerar_3d_prumadas(doc):
    """Recria o 3D de cada prumada: tubo do eletroduto ou eletrocalha vertical, atravessando a laje.

    Returns:
        Quantidade de prumadas modeladas.
    """
    _remover_marcados(doc, "prumada_3d")
    cotas = _cotas(doc)
    feitas = 0
    for item in prumadas(doc):
        if item["nivel"] != regras.TETO:
            continue
        piso = cotas.get(item["pavimento"], 0.0)
        if item["tipo"] == "eletroduto":
            raio = regras.DIAMETROS_EXTERNOS.get(item["diametro"], regras.DIAMETRO_PADRAO) / 2
            forma = Part.makeCylinder(raio, item["ate"] - item["de"], App.Vector(item["x"], item["y"], piso + item["de"]))
        else:
            blocos = regras.blocos_da_vertical(item["largura"], item["aba"], item["de"], item["ate"])
            forma = Part.makeCompound(bandejas._solido(blocos, item["x"], item["y"], piso, item["angulo"]))
        objeto = nova_peca_3d(doc, f"Prumada_{feitas}")
        objeto.Shape = forma
        objeto.Label = f"Prumada {regras.texto(item)}"
        objeto.addProperty("App::PropertyString", "prumada_3d", "Verticais", "Prumada entre pavimentos")
        objeto.prumada_3d = f"{item['pavimento']} → {item['destino']}"
        pav = pavimentos.por_nome(doc, item["pavimento"]) if item["pavimento"] else None
        if pav is not None:
            pavimentos.pasta(doc, pav, _PASTA_DO_TIPO[item["tipo"]]).addObject(objeto)
        feitas += 1
    doc.recompute()
    return feitas


def coletar(doc, com_caixas=None):
    """Itens verticais do documento (``core.verticais``): no pavimento e prumadas entre pavimentos.

    Args:
        com_caixas: inclui as descidas e subidas até as caixas; None segue o
            parâmetro do projeto ``simbolos_descida_caixas``.
    """
    if com_caixas is None:
        com_caixas = parametros.ler(doc)["simbolos_descida_caixas"] == "S"
    fiacao = rede.analisar(doc)
    itens = regras.itens_de_eletroduto(fiacao["verticais"] if com_caixas else [], fiacao.get("transicoes", []))
    for pav, resultado in bandejas.analisar(doc).items():
        itens += regras.itens_de_eletrocalha([dict(v, pavimento=pav) for v in resultado["verticais"]])
    return itens + prumadas(doc)


def _pavimento(doc, nome):
    return pavimentos.por_nome(doc, nome) if nome else None


def _piso(doc, nome):
    pav = _pavimento(doc, nome)
    return pavimentos.elevacao(pav) if pav is not None else 0.0


def _remover_marcados(doc, propriedade):
    for obj in [o for o in doc.Objects if hasattr(o, propriedade)]:
        doc.removeObject(obj.Name)


def _marcar(obj, valor):
    obj.addProperty("App::PropertyString", "simbolo_vertical", "Verticais", "Símbolo de subida ou descida")
    obj.simbolo_vertical = valor


def desenhar_simbolos(doc, tamanho=TAMANHO_SIMBOLO):
    """Refaz (só o que mudou) os símbolos de subida e descida na planta, no piso de cada pavimento.

    Returns:
        Quantidade de verticais com símbolo.
    """
    itens = coletar(doc)
    anteriores = Redesenho(doc, [o for o in doc.Objects if hasattr(o, "simbolo_vertical")])
    with sem_selecionar():
        _desenhar_itens(doc, anteriores, itens, tamanho)
    anteriores.apagar_o_resto()
    recalcular(doc)
    return len(itens)


def _desenhar_itens(doc, anteriores, itens, tamanho):
    """Um texto por vertical e um objeto com os símbolos por pavimento e tipo."""
    arestas, desenhos = {}, {}
    for item in itens:
        z = _piso(doc, item["pavimento"])
        x0, y0 = item["x"], item["y"]
        desenho = regras.simbolo(item, tamanho)
        grupo = arestas.setdefault((item["pavimento"], item["tipo"]), [])
        grupo += [Part.makeLine(App.Vector(x0 + x1, y0 + y1, z), App.Vector(x0 + x2, y0 + y2, z))
                  for x1, y1, x2, y2 in desenho["linhas"]]
        grupo += [Part.makeCircle(r, App.Vector(x0 + cx, y0 + cy, z)) for cx, cy, r in desenho["circulos"]]
        desenhos.setdefault((item["pavimento"], item["tipo"]), []).append(
            (x0, y0, z, desenho["linhas"], desenho["circulos"]))
        tx, ty = desenho["texto"]
        assinatura = ("texto", item["pavimento"], item["tipo"], item["local"], x0 + tx, y0 + ty, z, regras.texto(item),
                      tamanho)
        if anteriores.igual(*assinatura):
            continue
        rotulo = Draft.make_text([regras.texto(item)], placement=App.Placement(App.Vector(x0 + tx, y0 + ty, z),
                                                                              App.Rotation()),
                                 height=tamanho * 0.3)
        _marcar(rotulo, item["local"])
        _guardar(doc, item["pavimento"], item["tipo"], rotulo)
        marcar(rotulo, *assinatura)
    for indice, ((pav, tipo), lista) in enumerate(sorted(arestas.items())):
        assinatura = ("simbolos", pav, tipo, desenhos[pav, tipo])
        if anteriores.igual(*assinatura):
            continue
        objeto = doc.addObject("Part::Feature", f"Simbolos_verticais_{indice}")
        objeto.Shape = Part.makeCompound(lista)
        objeto.Label = f"Subidas e descidas {pav or 'sem pavimento'} ({tipo})"
        _marcar(objeto, pav)
        _guardar(doc, pav, tipo, objeto)
        marcar(objeto, *assinatura)


def _guardar(doc, pav_nome, tipo, objeto):
    pav = _pavimento(doc, pav_nome)
    if pav is not None:
        pavimentos.pasta(doc, pav, _PASTA_DO_TIPO[tipo]).addObject(objeto)


def desenhar_detalhes(doc):
    """Recria o grupo com um detalhe em elevação por tipo de vertical.

    Os detalhes ficam lado a lado, à direita da legenda, ou onde o grupo estava.

    Returns:
        Quantidade de detalhes.
    """
    itens = coletar(doc, com_caixas=True)
    anterior = doc.getObject(GRUPO_DETALHES)
    posicao = legenda._canto_livre(doc) + App.Vector(AFASTAMENTO_DA_LEGENDA, 0, 0)
    if anterior is not None:
        if anterior.Group:
            posicao = anterior.Group[0].Placement.Base  # mantém onde o usuário deixou
        anterior.removeObjectsFromDocument()
        doc.removeObject(GRUPO_DETALHES)
    if not itens:
        doc.recompute()
        return 0

    grupo = doc.addObject("App::DocumentObjectGroup", GRUPO_DETALHES)
    grupo.Label = "Detalhes das verticais"
    grupo.addObject(Draft.make_text(["DETALHES DAS VERTICAIS"], placement=App.Placement(posicao, App.Rotation()),
                                    height=150.0))
    detalhes = regras.detalhes(itens)
    for indice, detalhe in enumerate(detalhes):
        pe_direito = bandejas.pe_direito(doc, detalhe["pavimento"])
        g = regras.geometria_detalhe(detalhe, pe_direito)
        origem = posicao + App.Vector(regras.LARGURA_DETALHE / 2 + indice * (regras.LARGURA_DETALHE +
                                                                            ESPACO_ENTRE_DETALHES),
                                      -(pe_direito + 800.0), 0)
        desenho = doc.addObject("Part::Feature", f"Detalhe_{detalhe['id']}")
        arestas = [Part.makeLine(origem + App.Vector(x1, y1, 0), origem + App.Vector(x2, y2, 0))
                   for x1, y1, x2, y2 in g["linhas"]]
        for cx, cy, raio, inicio, varredura in g["arcos"]:
            circulo = Part.Circle(origem + App.Vector(cx, cy, 0), App.Vector(0, 0, 1), raio)
            arestas.append(Part.ArcOfCircle(circulo, math.radians(inicio), math.radians(inicio + varredura)).toShape())
        desenho.Shape = Part.makeCompound(arestas)
        desenho.Label = f"Detalhe {detalhe['id']}"
        grupo.addObject(desenho)
        for x, y, conteudo, altura in g["textos"]:
            grupo.addObject(Draft.make_text([conteudo], placement=App.Placement(origem + App.Vector(x, y, 0),
                                                                                App.Rotation()), height=altura))
    doc.recompute()
    return len(detalhes)

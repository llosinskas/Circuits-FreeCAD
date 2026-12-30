"""Os desenhos da fiação dos eletrodutos na planta e o lugar que o usuário deu a cada um.

Cada desenho (``core.fiacao_eletroduto``) é um objeto só, com as marcas, os textos em traços e a chamada, e
guarda em ``DesenhoFiacao`` (JSON) o que mostra: assim ele é refeito sozinho no lugar novo, sem analisar a rede
de novo, e a fiação refeita continua onde o usuário a pôs. O texto da eletrocalha também guarda o lugar.
"""
import json
import math

import Draft
import FreeCAD as App

from freecad.Circuits.core import fiacao_eletroduto as regras
from freecad.Circuits.objects.ponto import angulo_na_planta, forma_das_primitivas
from freecad.Circuits.services import pavimentos
from freecad.Circuits.services.estilo import COR_SKETCH, pintar_linha
from freecad.Circuits.services.redesenho import marcar
from freecad.Circuits.services.transacao import transacao

MARCA_FIOS = "fios_trecho"
DESENHO = "DesenhoFiacao"  # propriedade escondida, gravada nos projetos: não renomeie
FOLGA_MM, FOLGA_GRAUS = 0.5, 0.1  # menos que isso não é mudança de lugar


# --- o que o objeto guarda ------------------------------------------------------------------------------

def eh_ajustavel(obj):
    return hasattr(obj, DESENHO)


def dados(obj):
    """O que o desenho mostra, ou None (objeto de versão anterior)."""
    try:
        return json.loads(getattr(obj, DESENHO, "") or "null")
    except (TypeError, ValueError):
        return None


def _posicao(x, y, z, angulo=0.0):
    return App.Placement(App.Vector(x, y, z), App.Rotation(App.Vector(0, 0, 1), angulo))


def _guardar(obj, info):
    if not hasattr(obj, DESENHO):
        obj.addProperty("App::PropertyString", DESENHO, "Rede",
                        "O que este desenho mostra e o lugar dele (uso da bancada)")
        try:
            obj.setEditorMode(DESENHO, 2)
        except Exception:
            pass
    setattr(obj, DESENHO, json.dumps(info, ensure_ascii=False))
    marcar(obj, "fiacao", info, obj.Placement.Base.z)


def _marcar_e_guardar(doc, obj, info, pav):
    obj.addProperty("App::PropertyString", MARCA_FIOS, "Rede", "Eletroduto ou eletrocalha desta fiação")
    setattr(obj, MARCA_FIOS, info["dono"])
    obj.Label = info["rotulo"]
    if pav is not None:
        pavimentos.pasta(doc, pav, "fiacao").addObject(obj)
    _guardar(obj, info)


def _ancora(info):
    """Ponto de onde se mede o lugar escolhido: o meio do trecho ou o lugar automático do texto."""
    if "texto" in info:
        return info["automatica"][:2]
    return [(a + b) / 2.0 for a, b in zip(info["de"], info["ate"])]


def mudou_de_lugar(obj):
    """O usuário moveu ou girou o desenho desde que a bancada o fez?"""
    info = dados(obj)
    if info is None:
        return False
    x, y, angulo = info["posicao"]
    base = obj.Placement.Base
    giro = (angulo_na_planta(obj) - angulo + 180.0) % 360.0 - 180.0
    return math.hypot(base.x - x, base.y - y) > FOLGA_MM or abs(giro) > FOLGA_GRAUS


def lugar(obj):
    """[dx, dy, ângulo] a partir da âncora, o lugar escolhido pelo usuário, ou None (automático)."""
    info = dados(obj)
    if info is None or not mudou_de_lugar(obj):
        return info["lugar"] if info else None
    ax, ay = _ancora(info)
    base, angulo = obj.Placement.Base, angulo_na_planta(obj)
    if "texto" not in info and not info["chamada"] and abs(angulo - info["posicao"][2]) <= FOLGA_GRAUS:
        angulo = 0.0  # tirada de cima do eletroduto sem girar: na chamada, ela fica na horizontal
    return [round(base.x - ax, 3), round(base.y - ay, 3), round(angulo, 3)]


def ajustes(doc):
    """Os lugares escolhidos pelo usuário, como ``core.fiacao_eletroduto.lugares`` os lê."""
    saida = []
    for obj in doc.Objects:
        escolhido = lugar(obj) if eh_ajustavel(obj) else None
        if escolhido is None:
            continue
        info = dados(obj)
        ponta = info.get("automatica", [0, 0])[:2]  # o texto da eletrocalha não tem trecho: vale o ponto dele
        saida.append({"dono": info["dono"], "pavimento": info["pavimento"], "de": info.get("de", ponta),
                      "ate": info.get("ate", ponta), "lista": info.get("lista", info.get("texto")), "lugar": escolhido})
    return saida


# --- desenhar --------------------------------------------------------------------------------------------

def _pintar(obj):
    pintar_linha(obj, COR_SKETCH)
    try:  # sem os vértices, que pareceriam marcas a mais
        obj.ViewObject.LineWidth = 1  # de longe, os textos em traços grossos viram um borrão
        obj.ViewObject.PointSize = 1
        obj.ViewObject.PointColor = COR_SKETCH
    except Exception:
        pass


def _por(obj, item, z, chamada=True):
    """A forma em volta do meio das marcas: o objeto anda e gira por ele."""
    obj.Shape = forma_das_primitivas(regras.primitivas(item, chamada))
    obj.Placement = _posicao(*item["posicao"][:2], z, item["posicao"][2])


def desenhar_fiacao(doc, anteriores, item, pav, z, nome):
    """As marcas, os textos e a chamada de um eletroduto num objeto só; o de antes fica, se é igual."""
    info = {"dono": item["dono"], "pavimento": item["pavimento"], "pasta": getattr(pav, "Name", ""),
            "rotulo": " ".join(["Fiação", *item["circuitos"], nome]), "lista": item["lista"], "de": list(item["de"]),
            "ate": list(item["ate"]), "altura": item["altura"], "posicao": list(item["posicao"]),
            "lugar": item["lugar"], "chamada": item["chamada"]}
    if anteriores.igual("fiacao", info, z):
        return
    obj = doc.addObject("Part::Feature", "Fiacao_eletroduto")
    _por(obj, item, z)
    obj.addProperty("App::PropertyString", "Condutores", "Rede", "Condutores que passam no trecho (F, N, R, T)")
    obj.Condutores = item["condutores"]
    _pintar(obj)
    _marcar_e_guardar(doc, obj, info, pav)


def _posicao_do_texto(automatica, escolhido):
    """O lugar escolhido do texto da eletrocalha, a partir do automático."""
    if escolhido is None:
        return list(automatica)
    return [automatica[0] + escolhido[0], automatica[1] + escolhido[1], regras.angulo_legivel(escolhido[2])]


def escrever_eletrocalha(doc, anteriores, item, escolhido, pav, z, altura, nome):
    """O texto com os circuitos de uma eletrocalha, no lugar automático ou no do usuário."""
    automatica = [item["x"], item["y"], item["angulo"]]
    info = {"dono": item["dono"], "pavimento": item["pavimento"], "pasta": getattr(pav, "Name", ""),
            "rotulo": f"Fios {nome}", "texto": item["texto"], "automatica": automatica, "altura": altura,
            "posicao": _posicao_do_texto(automatica, escolhido), "lugar": escolhido}
    if anteriores.igual("fiacao", info, z):
        return
    x, y, angulo = info["posicao"]
    texto = Draft.make_text([item["texto"]], placement=_posicao(x, y, z, angulo), height=altura)
    _marcar_e_guardar(doc, texto, info, pav)


# --- ajustar ---------------------------------------------------------------------------------------------

def area(obj):
    """Cantos do que o desenho ocupa na planta, sem a chamada."""
    info, base, angulo = dados(obj), obj.Placement.Base, angulo_na_planta(obj)
    if "texto" in info:
        return regras.caixa_do_texto(base.x, base.y, angulo, [info["texto"]], info["altura"])
    return regras.area_em(info["lista"], (base.x, base.y, angulo), info["altura"])


def no_ponto(doc, x, y, tolerancia=0.0):
    """O desenho visível sob o ponto (ou o mais perto, até a ``tolerancia`` [mm]); entre dois, o mais alto."""
    achados = []
    for i, obj in enumerate(doc.Objects):
        if eh_ajustavel(obj) and dados(obj) and aparece(obj):
            distancia = regras.distancia_ate(area(obj), (x, y))
            if distancia <= tolerancia:
                achados.append((distancia, -obj.Placement.Base.z, i, obj))
    return min(achados)[-1] if achados else None


def aparece(obj):
    """Visível, com as pastas e os níveis em que está."""
    vistos = set()
    while obj is not None and obj.Name not in vistos:
        vistos.add(obj.Name)
        if not getattr(getattr(obj, "ViewObject", None), "Visibility", True):
            return False
        obj = next((pai for pai in getattr(obj, "InList", []) if obj in getattr(pai, "Group", [])), None)
    return True


def redesenhar(obj, escolhido):
    """Refaz o desenho no lugar escolhido ([dx, dy, ângulo]), com a chamada nova. Não recalcula o documento."""
    info, z = dados(obj), obj.Placement.Base.z
    if "texto" in info:
        info["posicao"] = _posicao_do_texto(info["automatica"], escolhido)
        obj.Placement = _posicao(*info["posicao"][:2], z, info["posicao"][2])
    else:
        item = regras.montar(info["lista"], info["de"], info["ate"], info["altura"], escolhido)
        _por(obj, item, z)
        info.update(posicao=list(item["posicao"]), chamada=item["chamada"])
    info["lugar"] = escolhido
    _guardar(obj, info)
    try:
        obj.purgeTouched()  # a forma já está pronta: recalcular o nível do BIM a cada ajuste seria lento
    except AttributeError:
        pass


def na_mao(obj):
    """Prepara o desenho para seguir o cursor: na horizontal e sem a chamada, que é refeita ao soltar."""
    info, base = dados(obj), obj.Placement.Base
    if "texto" in info:
        return
    item = regras.montar(info["lista"], info["de"], info["ate"], info["altura"], [0.0, 0.0, 0.0])
    obj.Shape = forma_das_primitivas(regras.primitivas(item, chamada=False))
    obj.Placement = _posicao(base.x, base.y, base.z)


def por_no_lugar(obj, x, y, angulo):
    """Leva o desenho ao ponto da planta [mm], com o ângulo dado."""
    ax, ay = _ancora(dados(obj))
    redesenhar(obj, [round(x - ax, 3), round(y - ay, 3), round(angulo, 3)])


def soltar(obj):
    """Esquece o lugar escolhido: a próxima vez que a fiação for refeita, vale o automático."""
    info, base = dados(obj), obj.Placement.Base
    info.update(lugar=None, posicao=[base.x, base.y, angulo_na_planta(obj)])
    _guardar(obj, info)


def acompanhar(doc, nomes):
    """Refaz a chamada dos desenhos que o usuário moveu ou girou. Devolve quantos."""
    desenhos = [obj for obj in map(doc.getObject, nomes) if obj is not None and eh_ajustavel(obj)]
    movidos = [obj for obj in desenhos if mudou_de_lugar(obj)]
    if movidos:
        with transacao(doc, "Atualizar fiação"):
            for obj in movidos:
                redesenhar(obj, lugar(obj))
    return len(movidos)

"""Esconde e mostra de uma vez todos os objetos 3D da bancada (botão Esconder 3D).

Ficam de fora os símbolos e linhas da planta e a arquitetura (paredes, pilares, níveis do BIM). Quem o botão
escondeu ganha a marca ``Escondido3D`` na vista (não no objeto, para não o alterar nem entrar no Desfazer): o
clique seguinte mostra só esses, e não o que o usuário já tinha escondido. O corte na folha continua usando os
marcados, e as atualizações automáticas mantêm escondido o que refazem (``manter``).
"""
import contextlib

import Part

MARCA = "Escondido3D"
MARCAS = ("descida_3d", "saida_3d", "prumada_3d", "conexoes_3d_de", "suportes_de", "condutor_spda_3d",
          "prumada_busway_de", "peca_quadro")
TIPOS = ("ColunaMedicao", "Prumada", "SubidaVertical", "SPDA")
CAIXA_ANTIGA = (15.0, 10.0)  # mm da caixa da tomada TUG em Sketch até o símbolo dela (services.tomadas)


def _dentro(grupos):
    """Nomes de tudo o que está nos grupos, aberto recursivamente."""
    nomes, fila = set(), list(grupos)
    while fila:
        for filho in getattr(fila.pop(), "Group", None) or []:
            if filho.Name not in nomes:
                nomes.add(filho.Name)
                fila.append(filho)
    return nomes


def _tem_solido(obj):
    if obj.TypeId.startswith("Mesh::"):
        return True
    try:
        forma = Part.getShape(obj) if obj.TypeId == "App::Link" else obj.Shape
        return not forma.isNull() and bool(forma.Solids)
    except Exception:
        return False


def _caixa_antiga(obj):
    return obj.TypeId == "Part::Box" and obj.Name.startswith("tomada")


def _da_biblioteca(doc):
    return _dentro(o for o in doc.Objects if hasattr(o, "componente_biblioteca"))


def listar(doc):
    """Objetos 3D da bancada no documento: os gerados, os paramétricos e o corpo dos componentes da biblioteca."""
    das_pastas = _dentro(o for o in doc.Objects if hasattr(o, "pasta_3d")) | _da_biblioteca(doc)
    resultado = []
    for obj in doc.Objects:
        if getattr(obj, "ViewObject", None) is None or hasattr(obj, "Group") or obj.TypeId.startswith("TechDraw::"):
            continue
        if (obj.Name in das_pastas or obj.Name.endswith("_3D") or any(hasattr(obj, m) for m in MARCAS)
                or getattr(getattr(obj, "Proxy", None), "Type", "") in TIPOS or _caixa_antiga(obj)) and _tem_solido(obj):
            resultado.append(obj)
    return resultado


def escondido_pelo_botao(obj):
    vista = getattr(obj, "ViewObject", None)
    return bool(getattr(vista, MARCA, False)) and not vista.Visibility


def _marcar(obj, valor):
    vista = obj.ViewObject
    if not hasattr(vista, MARCA):
        if not valor:
            return
        vista.addProperty("App::PropertyBool", MARCA, "Circuits", "Escondido pelo botão Esconder 3D")
        vista.setEditorMode(MARCA, 2)
    setattr(vista, MARCA, valor)


def _esconder(doc, objetos):
    for obj in objetos:
        _marcar(obj, True)
        obj.ViewObject.Visibility = False
    # a caixa das tomadas TUG antigas tinha escondido o símbolo, que volta à planta
    caixas = [o.Placement.Base for o in objetos if _caixa_antiga(o)]
    for obj in doc.Objects if caixas else []:
        if getattr(obj, "tipo", "") == "tomada":
            base = obj.Placement.Base
            if any(abs(c.x + CAIXA_ANTIGA[0] - base.x) < 1 and abs(c.y + CAIXA_ANTIGA[1] - base.y) < 1 for c in caixas):
                obj.ViewObject.Visibility = True


def _mostrar(objetos):
    for obj in objetos:
        obj.ViewObject.Visibility = True
        _marcar(obj, False)
    return len(objetos)


def _a_vista(doc, objetos):
    """Os que aparecem mesmo: visíveis e fora de um App::Part escondido."""
    fechados = _dentro(o for o in doc.Objects if o.TypeId == "App::Part" and not o.ViewObject.Visibility)
    return [o for o in objetos if o.ViewObject.Visibility and o.Name not in fechados]


def mostrar(doc):
    """Mostra os que o botão escondeu. Devolve quantos."""
    return _mostrar([o for o in listar(doc) if escondido_pelo_botao(o)])


def alternar(doc):
    """Esconde todos os 3D, se algum aparece; senão, mostra os que o botão escondeu ou, sem nenhum, todos os
    gerados (dos componentes da biblioteca não: o arquivo pode ter sólidos de construção escondidos).

    Returns:
        ("escondidos" ou "mostrados", quantos), ou ("", 0) sem nada a fazer.
    """
    objetos = listar(doc)
    if _a_vista(doc, objetos):
        visiveis = [o for o in objetos if o.ViewObject.Visibility]
        _esconder(doc, visiveis)
        return "escondidos", len(visiveis)
    biblioteca = _da_biblioteca(doc)
    alvos = [o for o in objetos if escondido_pelo_botao(o)] or \
            [o for o in objetos + [o for o in doc.Objects if hasattr(o, "quadro_3d_de")]
             if not o.ViewObject.Visibility and o.Name not in biblioteca]
    return ("mostrados", _mostrar(alvos)) if alvos else ("", 0)


@contextlib.contextmanager
def manter(doc):
    """Bloco de uma atualização automática: com os 3D escondidos pelo botão, os refeitos nele também ficam."""
    objetos = listar(doc)
    escondidos = any(escondido_pelo_botao(o) for o in objetos)
    visiveis = {o.Name for o in objetos if o.ViewObject.Visibility}
    yield
    if escondidos:
        _esconder(doc, [o for o in listar(doc) if o.ViewObject.Visibility and o.Name not in visiveis])

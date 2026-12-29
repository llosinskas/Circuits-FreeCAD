"""Mover e girar os objetos selecionados pela Vista GPU, num passo do Desfazer."""
import FreeCAD as App

from freecad.Circuits.core.caixa_combinada import principais
from freecad.Circuits.services.transacao import transacao


def moveis(objetos):
    """Os que têm posição própria: sem os presos a uma face e sem quem já vai junto com a peça que o contém."""
    objetos = principais(objetos)  # a tomada da caixa combinada vai com o interruptor
    nomes = {obj.Name for obj in objetos}
    saida = []
    for obj in objetos:
        if not hasattr(obj, "Placement") or getattr(obj, "AttachmentSupport", None) or getattr(obj, "Support", None):
            continue
        if "ReadOnly" in obj.getEditorMode("Placement"):
            continue
        pai = obj.getParentGeoFeatureGroup()
        while pai is not None and pai.Name not in nomes:
            pai = pai.getParentGeoFeatureGroup()
        if pai is None:
            saida.append(obj)
    return saida


def caminho(obj, elemento=""):
    """(objeto de fora, "Peca.Objeto.Face1") para a seleção do FreeCAD, como a vista normal informa.

    Args:
        elemento: Face1, Edge1, Vertex1 ou "" para o objeto inteiro.
    """
    pai = obj.getParentGeoFeatureGroup()
    while pai is not None:
        elemento, obj = f"{obj.Name}.{elemento}", pai
        pai = obj.getParentGeoFeatureGroup()
    return obj, elemento


def base_global(obj):
    return obj.getGlobalPlacement().Base if hasattr(obj, "getGlobalPlacement") else obj.Placement.Base


def mover(doc, objetos, dx, dy, graus=0.0):
    """Desloca em planta [mm] e gira cada um em volta do próprio ponto de inserção; a cota não muda.

    Returns:
        Quantidade de objetos movidos.
    """
    objetos = moveis(objetos)
    giro = App.Rotation(App.Vector(0, 0, 1), graus)
    with transacao(doc, "Mover"):
        for obj in objetos:
            atual = obj.getGlobalPlacement() if hasattr(obj, "getGlobalPlacement") else obj.Placement
            fora = atual.multiply(obj.Placement.inverse())  # posição da peça que contém o objeto
            novo = App.Placement(atual.Base + App.Vector(dx, dy, 0), giro.multiply(atual.Rotation))
            obj.Placement = fora.inverse().multiply(novo)
        doc.recompute()
    return len(objetos)

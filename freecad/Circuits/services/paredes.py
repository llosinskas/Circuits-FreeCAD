"""Paredes da bancada BIM desenhadas num Sketch: as cotas e restrições do Sketch comandam as paredes."""
import Arch

from freecad.Circuits.services import estilo, pavimentos

MARCA = "sketch_paredes"  # propriedade do Sketch criado por Paredes por sketch
TIPO_SKETCH = "Sketcher::SketchObject"
ALINHAMENTOS = {"Center": "No eixo da parede", "Left": "À esquerda da linha", "Right": "À direita da linha"}
ESPESSURA_MM = 150.0
DA_BANCADA = ("tipo", "fiacao_de", "grupo_dr")  # Sketches de símbolos e diagramas: não são paredes


def eh_sketch(obj):
    return getattr(obj, "TypeId", "") == TIPO_SKETCH and not any(hasattr(obj, nome) for nome in DA_BANCADA)


def paredes_do_sketch(sketch):
    """Paredes que têm o Sketch como base."""
    return [o for o in sketch.Document.Objects
            if getattr(o, "Base", None) == sketch and hasattr(o, "Width") and hasattr(o, "Align")]


def sketch_da_selecao(selecao):
    """O Sketch selecionado, ou o da parede selecionada; None se não houver."""
    for obj in selecao:
        base = getattr(obj, "Base", None) if hasattr(obj, "Align") else None
        for candidato in (obj, base):
            if candidato is not None and eh_sketch(candidato):
                return candidato
    return None


def criar_sketch(doc, pavimento):
    """Sketch vazio, em planta, na cota do piso do pavimento."""
    import FreeCAD as App
    sketch = doc.addObject(TIPO_SKETCH, "Sketch_paredes")
    sketch.Label = f"Sketch das paredes - {pavimento.Label}"
    sketch.addProperty("App::PropertyString", MARCA, "Circuits", "Pavimento das paredes deste Sketch")
    setattr(sketch, MARCA, pavimento.Name)
    sketch.Placement = App.Placement(App.Vector(0, 0, pavimentos.elevacao(pavimento)), App.Rotation())
    estilo.pintar_sketch(sketch)
    return sketch


def tem_linhas(sketch):
    """Se há alguma linha que não seja de construção (as de construção não viram parede)."""
    return any(not sketch.getConstruction(i) for i in range(sketch.GeometryCount))


def criar_paredes(doc, sketch, pavimento, espessura, altura, alinhamento="Center"):
    """Parede do BIM sobre o Sketch, no pavimento. ValueError se as linhas não derem uma parede."""
    if not tem_linhas(sketch):
        raise ValueError("O Sketch não tem linhas (as de construção não viram parede).")
    doc.recompute()
    parede = Arch.makeWall(sketch, width=float(espessura), height=float(altura), align=alinhamento,
                           name=f"Paredes - {pavimento.Label}")
    pavimento.addObject(parede)
    doc.recompute()
    if parede.Shape.isNull() or not parede.Shape.Solids:
        raise ValueError("As linhas do Sketch não formaram paredes: use linhas, arcos ou círculos.")
    return parede

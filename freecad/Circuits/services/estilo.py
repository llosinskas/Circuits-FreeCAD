"""Aparência dos desenhos da bancada."""
COR_SKETCH = (0.0, 0.0, 0.0)  # preto: o branco padrão do FreeCAD some sobre o fundo claro
TIPO_SKETCH = "Sketcher::SketchObject"
ANGULO_MALHA = 28.65  # graus: o padrão do FreeCAD 1.1; o 1.0 usa 6,4, com 5 vezes mais triângulos nos tubos


def nova_peca_3d(doc, nome):
    """Cria o objeto de um sólido da bancada com a malha da vista leve (``ANGULO_MALHA``).

    O ângulo é gravado antes da forma, para o FreeCAD não calcular a malha fina à toa: no 1.0, é o
    que mais pesava na geração do 3D e ao girar a vista.
    """
    peca = doc.addObject("Part::Feature", nome)
    vista = getattr(peca, "ViewObject", None)
    try:
        angulo = vista.AngularDeflection
        if float(getattr(angulo, "Value", angulo)) < ANGULO_MALHA:
            vista.AngularDeflection = ANGULO_MALHA
    except (AttributeError, TypeError, ValueError):  # sem janela, ou sem a propriedade
        pass
    return peca


def pintar_sketch(sketch, novo=True):
    """Pinta de preto as linhas e os pontos de um Sketch, de forma que a cor fique gravada no arquivo.

    Args:
        novo: Sketch que a bancada acabou de criar: desliga também o preenchimento dos contornos fechados
            (``MakeInternals``, ligado por padrão a partir do FreeCAD 26.3). Nos outros, fica como está:
            um sólido do usuário pode usar as faces internas.

    Returns:
        False se o Sketch não tem vista (FreeCAD sem janela); True nos demais casos.
    """
    if novo and getattr(sketch, "MakeInternals", False):
        sketch.MakeInternals = False
    vista = getattr(sketch, "ViewObject", None)
    if vista is None:
        return False
    if hasattr(vista, "AutoColor"):
        # FreeCAD 1.0: com AutoColor (padrão), a cor volta à das preferências (branco) ao abrir o arquivo
        vista.AutoColor = False
    for nome in ("LineColor", "PointColor"):
        if hasattr(vista, nome):
            setattr(vista, nome, COR_SKETCH)
    return True


def pintar_linha(obj, cor):
    """Pinta a linha de um objeto (Draft Wire, por exemplo). Devolve False sem vista."""
    vista = getattr(obj, "ViewObject", None)
    if vista is None or not hasattr(vista, "LineColor"):
        return False
    vista.LineColor = cor
    return True


def pintar_todos(doc):
    """Pinta de preto todos os Sketches do documento. Devolve quantos foram pintados."""
    return sum(1 for obj in doc.Objects if getattr(obj, "TypeId", "") == TIPO_SKETCH and pintar_sketch(obj, novo=False))

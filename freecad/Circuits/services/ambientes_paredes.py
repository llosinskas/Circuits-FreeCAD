"""Ambientes pelas paredes, como o Room do Revit (``core.ambientes_paredes``).

As regiões de um pavimento saem da planta das paredes: a projeção de cada parede da
bancada BIM **sem os vãos** (a base da extrusão, ``Proxy.getExtrusionData``; portas e
janelas não abrem o ambiente), dos pilares e vigas-parede (``Structure``) e das linhas
separadoras de ambiente (``SeparadorAmbiente``, como a Room Separation Line). Um
retângulo maior que tudo, menos essa planta, deixa a parte de fora (que toca o
retângulo) e as regiões fechadas, que viram os ambientes.

Só entram os elementos que atravessam a cota de corte do pavimento (piso +
``ALTURA_CORTE_MM``). Uma parede sem a base da extrusão (por exemplo, feita de um
sólido) entra pelo corte horizontal da forma, e aí os vãos contam.

Cada ambiente é a polilinha de ``services.ambientes.criar_ambiente`` (``ambiente_de`` =
``paredes:<pavimento>``) com uma etiqueta (texto com nome e área, propriedade
``etiqueta_ambiente``). Criar de novo numa região que já tem ambiente atualiza o
contorno, a área e a etiqueta, mantendo o nome, o tipo e os pontos ligados a ele.
"""
import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import ambientes as regras_ambientes
from freecad.Circuits.core import ambientes_paredes as regras
from freecad.Circuits.services import ambientes, pavimentos

ALTURA_CORTE_MM = 1000.0  # acima do piso: o plano em que as paredes são vistas
FOLGA_MM = 1000.0  # o retângulo de fora vai além da planta das paredes
MARCA_ETIQUETA = "etiqueta_ambiente"
MARCA_SEPARADOR = "SeparadorAmbiente"
PREFIXO = "paredes:"


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def eh_parede(obj):
    return _tipo(obj) == "Wall" or str(getattr(obj, "IfcType", "")) == "Wall"


NAO_DELIMITAM = ("Slab", "Footing", "Beam", "Roof", "Covering", "Stair", "Ramp", "Plate")


def eh_pilar(obj):
    """Estrutura vertical que corta o ambiente (pilar, parede estrutural); lajes, vigas e sapatas não."""
    if _tipo(obj) != "Structure" or str(getattr(obj, "IfcType", "")) in NAO_DELIMITAM:
        return False
    forma = getattr(obj, "Shape", None)
    if forma is None or forma.isNull():
        return False
    caixa = forma.BoundBox
    return caixa.ZLength >= max(caixa.XLength, caixa.YLength) or str(getattr(obj, "IfcType", "")) == "Column"


def eh_separador(obj):
    return bool(getattr(obj, MARCA_SEPARADOR, False)) and hasattr(obj, "Points")


def _no_corte(obj, z):
    forma = getattr(obj, "Shape", None)
    if forma is None or forma.isNull():
        return False
    caixa = forma.BoundBox
    return caixa.ZMin - 1.0 <= z <= caixa.ZMax + 1.0


def _no_plano(face):
    """A face horizontal levada para z = 0."""
    copia = face.copy()
    copia.translate(App.Vector(0, 0, -copia.BoundBox.ZMin))
    return copia


def _projecao_sem_vaos(obj):
    """Faces da base da extrusão do elemento, no lugar dele (sem os vãos), ou [] se não houver."""
    proxy = getattr(obj, "Proxy", None)
    if proxy is None or not hasattr(proxy, "getExtrusionData"):
        return []
    try:
        dados = proxy.getExtrusionData(obj)
    except Exception:
        return []
    if not dados:
        return []
    base, extrusao, colocacao = dados[0], dados[1], dados[2]
    if abs(getattr(extrusao, "z", 0.0)) < 1e-6:  # não é vertical: não serve para a planta
        return []
    partes = base if isinstance(base, (list, tuple)) else [base]
    try:
        global_ = obj.getGlobalPlacement()
    except Exception:
        global_ = obj.Placement
    # a base vem no sistema do objeto (pilar, parede sem linha de base) ou já no lugar (parede sobre
    # uma linha, com o Placement do objeto na origem): vale a composição que cai dentro da forma real
    for composicao in (global_.multiply(colocacao), colocacao):
        faces = []
        for parte in partes:
            copia = parte.copy()
            copia.Placement = composicao.multiply(copia.Placement)
            faces += [f for f in copia.Faces if f.BoundBox.ZLength < 1e-3]
        if faces and all(_dentro_em_planta(f.BoundBox, obj.Shape.BoundBox) for f in faces):
            return [_no_plano(f) for f in faces]
    return []


def _dentro_em_planta(caixa, limite, folga=1.0):
    return (caixa.XMin >= limite.XMin - folga and caixa.XMax <= limite.XMax + folga
            and caixa.YMin >= limite.YMin - folga and caixa.YMax <= limite.YMax + folga)


def _corte_horizontal(obj, z):
    """Faces do corte da forma do elemento na cota z (com os vãos que a forma tiver)."""
    try:
        fios = obj.Shape.slice(App.Vector(0, 0, 1), z)
    except Exception:
        return []
    faces = []
    for fio in fios:
        if fio.isClosed():
            try:
                faces.append(_no_plano(Part.Face(fio)))
            except Exception:
                continue
    return faces


def _faixa(a, b, largura=regras.LARGURA_SEPARADOR_MM):
    """Retângulo fino ao longo do segmento a-b (a linha separadora), em z = 0."""
    import math
    comprimento = math.dist(a, b)
    if comprimento < 1e-6:
        return None
    nx, ny = -(b[1] - a[1]) / comprimento * largura / 2.0, (b[0] - a[0]) / comprimento * largura / 2.0
    cantos = [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]
    return Part.Face(Part.makePolygon([App.Vector(x, y, 0) for x, y in cantos + cantos[:1]]))


def _faces_do_separador(obj):
    pontos = [obj.Placement.multVec(p) for p in obj.Points]
    if getattr(obj, "Closed", False) and pontos:
        pontos.append(pontos[0])
    faixas = [_faixa((a.x, a.y), (b.x, b.y)) for a, b in zip(pontos, pontos[1:])]
    return [f for f in faixas if f is not None]


def delimitadores(doc, pavimento):
    """Objetos que fecham os ambientes no pavimento: paredes, pilares e separadores na cota de corte."""
    z = (pavimentos.elevacao(pavimento) if pavimento is not None else 0.0) + ALTURA_CORTE_MM
    saida = []
    for obj in doc.Objects:
        if eh_separador(obj):
            pav = pavimentos.pavimento_do_objeto(doc, obj)
            if pavimento is None or pav is None or pav == pavimento:
                saida.append(obj)
        elif (eh_parede(obj) or eh_pilar(obj)) and _no_corte(obj, z):
            saida.append(obj)
    return saida


def planta_das_paredes(doc, pavimento):
    """Faces em z = 0 da planta dos delimitadores do pavimento (sem os vãos das paredes)."""
    z = (pavimentos.elevacao(pavimento) if pavimento is not None else 0.0) + ALTURA_CORTE_MM
    faces = []
    for obj in delimitadores(doc, pavimento):
        if eh_separador(obj):
            faces += _faces_do_separador(obj)
            continue
        faces += _projecao_sem_vaos(obj) or _corte_horizontal(obj, z)
    return faces


def _pontos_do_fio(fio):
    try:
        pontos = [(p.x, p.y) for p in fio.discretize(Deflection=5.0)]
    except Exception:
        pontos = [(v.Point.x, v.Point.y) for v in fio.OrderedVertexes]
    return regras_ambientes._limpo(pontos)


def regioes(doc, pavimento):
    """Regiões fechadas pelas paredes do pavimento: [{'pontos', 'furos', 'area' [m²]}], sem as frestas."""
    faces = planta_das_paredes(doc, pavimento)
    if not faces:
        return []
    uniao = faces[0].multiFuse(faces[1:]) if len(faces) > 1 else faces[0]
    caixa = uniao.BoundBox
    fora = Part.makePlane(caixa.XLength + 2 * FOLGA_MM, caixa.YLength + 2 * FOLGA_MM,
                          App.Vector(caixa.XMin - FOLGA_MM, caixa.YMin - FOLGA_MM, 0))
    pecas = fora.cut(uniao)
    limite = fora.BoundBox
    saida = []
    for face in pecas.Faces:
        c = face.BoundBox
        if (c.XMin <= limite.XMin + 1.0 or c.YMin <= limite.YMin + 1.0 or c.XMax >= limite.XMax - 1.0
                or c.YMax >= limite.YMax - 1.0):
            continue  # o lado de fora do edifício
        externo = face.OuterWire
        furos = [_pontos_do_fio(w) for w in face.Wires if not w.isSame(externo)]
        saida.append({"pontos": _pontos_do_fio(externo), "furos": [f for f in furos if len(f) >= 3],
                      "area": face.Area / 1e6})
    return regras.filtrar(saida)


# --- ambientes e etiquetas ----------------------------------------------------------------

def ambientes_do_pavimento(doc, pavimento):
    return [a for a in ambientes.listar_ambientes(doc)
            if pavimento is None or pavimentos.pavimento_do_objeto(doc, a) == pavimento]


def ambientes_na_regiao(doc, pavimento, regiao):
    """Ambientes do pavimento cujo ponto interno cai na região."""
    saida = []
    for amb in ambientes_do_pavimento(doc, pavimento):
        pontos = ambientes.pontos_do_ambiente(amb)
        if len(pontos) >= 3 and regras.contem(regiao, regras.ponto_interno(pontos, regiao.get("furos", ()))):
            saida.append(amb)
    return saida


def com_ambiente(doc, pavimento, lista):
    """Índices das regiões que já têm um ambiente."""
    return [i for i, r in enumerate(lista) if ambientes_na_regiao(doc, pavimento, r)]


class VariosAmbientes(ValueError):
    """A região tem mais de um ambiente: uma parede ou um separador deixou de separá-los."""


def _etiqueta(doc, ambiente):
    return next((o for o in doc.Objects if getattr(o, MARCA_ETIQUETA, "") == ambiente.Name), None)


def desenhar_etiqueta(doc, ambiente, pavimento=None, furos=()):
    """Recria a etiqueta (nome e área) no ponto interno do ambiente (fora dos pilares, ``furos``), na pasta
    Ambientes do pavimento."""
    anterior = _etiqueta(doc, ambiente)
    if anterior is not None:
        doc.removeObject(anterior.Name)
    pontos = ambientes.pontos_do_ambiente(ambiente)
    if len(pontos) < 3:
        return None
    pavimento = pavimento or pavimentos.pavimento_do_objeto(doc, ambiente)
    z = pavimentos.elevacao(pavimento) if pavimento is not None else 0.0
    x, y = regras.ponto_interno(pontos, furos)
    texto = Draft.make_text(regras.etiqueta(ambiente.NomeAmbiente, float(ambiente.AreaAmbiente)),
                            placement=App.Placement(App.Vector(x, y, z), App.Rotation()),
                            height=regras.ALTURA_ETIQUETA_MM)
    texto.addProperty("App::PropertyString", MARCA_ETIQUETA, "Ambiente", "Etiqueta do ambiente (nome e área)")
    setattr(texto, MARCA_ETIQUETA, ambiente.Name)
    texto.Label = f"Etiqueta {ambiente.NomeAmbiente}"
    try:
        texto.ViewObject.Justification = "Center"
    except Exception:
        pass
    if pavimento is not None:
        pavimentos.pasta(doc, pavimento, "ambientes").addObject(texto)
    return texto


def _atualizar_contorno(doc, ambiente, regiao, pavimento):
    z = pavimentos.elevacao(pavimento) if pavimento is not None else 0.0
    ambiente.Placement = App.Placement()
    ambiente.Points = [App.Vector(x, y, z) for x, y in regiao["pontos"]]
    ambiente.AreaAmbiente = round(regras.area_da_regiao(regiao), 2)
    ambiente.PerimetroAmbiente = round(regras_ambientes.perimetro_m(regiao["pontos"]), 2)


def criar(doc, regiao, pavimento, nome=None):
    """Ambiente na região: novo, ou o que já estava nela com o contorno, a área e a etiqueta atualizados.

    Returns:
        (polilinha do ambiente, True se foi criado agora).
    """
    dentro = ambientes_na_regiao(doc, pavimento, regiao)
    if len(dentro) > 1:
        raise VariosAmbientes(regras.aviso_varios([a.NomeAmbiente for a in dentro]))
    existente = dentro[0] if dentro else None
    if existente is not None:
        if nome:
            existente.NomeAmbiente = nome
            existente.Label = f"Ambiente {nome}"
            existente.TipoAmbiente = regras_ambientes.tipo_pelo_nome(nome)
        _atualizar_contorno(doc, existente, regiao, pavimento)
        doc.recompute()
        desenhar_etiqueta(doc, existente, pavimento, regiao.get("furos", ()))
        return existente, False
    nomes = [a.NomeAmbiente for a in ambientes.listar_ambientes(doc)]
    nome = regras.proximo_nome(nome or regras.NOME_PADRAO, nomes)
    chave = f"{PREFIXO}{pavimento.Name if pavimento is not None else ''}:{nome}"
    polilinha = ambientes.criar_ambiente(doc, None, regiao["pontos"], nome, pavimento, chave=chave)
    polilinha.AreaAmbiente = round(regras.area_da_regiao(regiao), 2)  # área líquida, sem os pilares
    doc.recompute()
    desenhar_etiqueta(doc, polilinha, pavimento, regiao.get("furos", ()))
    return polilinha, True


def criar_no_ponto(doc, pavimento, x, y, nome=None, lista=None):
    """Ambiente na região sob (x, y). Devolve (polilinha, criado) ou (None, False) fora das regiões."""
    lista = regioes(doc, pavimento) if lista is None else lista
    indice = regras.regiao_no_ponto(lista, (x, y))
    if indice is None:
        return None, False
    return criar(doc, lista[indice], pavimento, nome)


def todos(doc, pavimento, lista=None):
    """Ambiente em toda região fechada do pavimento (como o Place Rooms Automatically do Revit).

    As regiões que já têm ambiente são atualizadas (contorno, área e etiqueta).

    A região com mais de um ambiente fica como está, com aviso (``core.ambientes_paredes.aviso_varios``).

    Returns:
        {'criados': [polilinhas], 'atualizados': [polilinhas], 'avisos': [textos]}.
    """
    lista = regioes(doc, pavimento) if lista is None else lista
    criados, atualizados, avisos = [], [], []
    for regiao in lista:
        try:
            amb, novo = criar(doc, regiao, pavimento)
        except VariosAmbientes as erro:
            avisos.append(str(erro))
            continue
        (criados if novo else atualizados).append(amb)
    return {"criados": criados, "atualizados": atualizados, "avisos": avisos}


def marcar_separadores(doc, linhas):
    """Marca as linhas como separadoras de ambiente (``SeparadorAmbiente``), tracejadas. Devolve as marcadas."""
    marcadas = []
    for obj in linhas:
        if not hasattr(obj, "Points"):
            continue
        if not hasattr(obj, MARCA_SEPARADOR):
            obj.addProperty("App::PropertyBool", MARCA_SEPARADOR, "Ambiente",
                            "Separa ambientes sem parede (sala e cozinha integradas), como a Room Separation Line")
        setattr(obj, MARCA_SEPARADOR, True)
        try:
            obj.ViewObject.DrawStyle = "Dashed"
            obj.ViewObject.LineColor = (0.2, 0.5, 0.2)
        except Exception:
            pass
        marcadas.append(obj)
    return marcadas

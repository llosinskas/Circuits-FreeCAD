"""Vista GPU (protótipo): lê do documento o que a vista 3D já calculou (malhas, linhas e cores)."""
import FreeCAD as App
import numpy as np
from pivy import coin

from freecad.Circuits.core import cena_gpu as regras

PROPRIEDADES = {"Shape", "Placement", "Visibility", "Text", "Group", "LinkedObject", "LinkPlacement", "Mesh"}  # do objeto
APARENCIA = ("ShapeColor", "LineColor", "Transparency", "DiffuseColor", "LineWidth", "DrawStyle", "DisplayMode",
             "FontSize", "FontName", "LineSpacing", "TextColor", "Justification", "Visibility")  # da vista


def _no(raiz, tipo):
    """Primeiro nó do tipo na cena do objeto, ou None."""
    busca = coin.SoSearchAction()
    busca.setType(coin.SoType.fromName(tipo))
    busca.setInterest(coin.SoSearchAction.FIRST)
    busca.setSearchingAll(True)
    busca.apply(raiz)
    caminho = busca.getPath()
    return caminho.getTail() if caminho else None


def _campo(no, nome, tipo, largura=None):
    if no is None:
        return regras.ler_campo("", tipo, largura)
    campo = no.getField(nome)
    if not campo.getNum():
        return regras.ler_campo("", tipo, largura)
    return regras.ler_campo(str(campo.get()), tipo, largura)


def _mm(valor):
    return float(getattr(valor, "Value", valor))


def visivel(obj):
    """Visível, e dentro de peças e níveis também visíveis."""
    while obj is not None:
        vista = getattr(obj, "ViewObject", None)
        if vista is None or not getattr(vista, "Visibility", False):
            return False
        obj = obj.getParentGeoFeatureGroup()
    return True


def _posicao_global(obj):
    try:
        return obj.getGlobalPlacement()
    except Exception:
        return obj.Placement


def _matriz(posicao):
    return np.array(posicao.toMatrix().A, float).reshape(4, 4)


def aparencia(obj):
    """Valores da vista que mudam o desenho, para saber quem mudou de cor, de linha ou de letra."""
    return tuple(str(getattr(obj.ViewObject, nome, None)) for nome in APARENCIA)


MAXIMO_NO_LINK = 2000  # objetos dentro de um link, contra ligações em círculo
TOLERANCIA_MM = 0.5


def _grupo(obj):
    """O que, num grupo ou nível, vale para tudo o que está dentro."""
    return str(getattr(obj, "Placement", "")), bool(getattr(obj.ViewObject, "Visibility", True))


def eh_texto(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "") == "Text" and hasattr(obj, "Text")


def eh_forma(obj):
    # no 1.0, os eixos e planos de origem das peças têm forma e se dizem visíveis, mesmo escondidos pela origem
    return (hasattr(obj, "Shape") and not hasattr(obj, "Group") and not obj.isDerivedFrom("App::Link")
            and not obj.isDerivedFrom("App::OriginFeature"))


def pecas_do_link(link, ident):
    """As peças do componente da biblioteca: os sólidos do objeto ligado, na posição do link."""
    base = App.Placement()
    grupo = link.getParentGeoFeatureGroup()
    if grupo is not None:
        base = _posicao_global(grupo)
    saida, vistos = [], 0
    direto = eh_forma(link.getLinkedObject(True))

    def descer(obj, matriz):
        nonlocal vistos
        vistos += 1
        if vistos > MAXIMO_NO_LINK:
            return
        if obj.isDerivedFrom("App::Link"):
            alvo, matriz = obj.getLinkedObject(True, matriz, True)
            if alvo is None or alvo == obj:
                return
            if hasattr(alvo, "Group"):
                filhos(alvo, matriz)  # a matriz já tem a posição do alvo
            else:
                somar(alvo, matriz)
        elif hasattr(obj, "Group"):
            if obj.isDerivedFrom("App::GeoFeature"):
                matriz = matriz * obj.Placement.toMatrix()
            filhos(obj, matriz)
        else:
            if hasattr(obj, "Placement"):
                matriz = matriz * obj.Placement.toMatrix()
            somar(obj, matriz)

    def filhos(obj, matriz):
        ponta = getattr(obj, "Tip", None)  # num Body só a última operação aparece
        for filho in [ponta] if ponta is not None else obj.Group:
            if filho is ponta or getattr(filho, "Visibility", True):
                descer(filho, matriz)

    def somar(obj, matriz):
        if hasattr(obj, "Shape") and getattr(obj, "ViewObject", None) is not None:
            lida = peca(obj, ident, np.array(matriz.A, float).reshape(4, 4))
            if lida is not None:
                if not direto:  # peça dentro do componente: o FreeCAD diria o objeto do arquivo, não o link
                    lida["arestas"] = lida["vertices"] = None
                saida.append(lida)

    descer(link, base.toMatrix())
    return saida


def peca_da_malha(obj, ident):
    """Um ``Mesh::Feature``, com uma cor só e as faces planas."""
    pontos, faces = obj.Mesh.Topology
    if not faces:
        return None
    m = _matriz(_posicao_global(obj)) @ np.linalg.inv(_matriz(obj.Mesh.Placement))
    cantos = np.array([(p.x, p.y, p.z) for p in pontos], float)[np.array(faces).ravel()] @ m[:3, :3].T + m[:3, 3]
    lados = cantos.reshape(-1, 3, 3)
    normais = np.repeat(np.cross(lados[:, 1] - lados[:, 0], lados[:, 2] - lados[:, 0]), 3, axis=0)
    vista = obj.ViewObject
    return {"ident": ident, "pontos": cantos.astype("f4"), "normais": normais.astype("f4"),
            "triangulos": np.arange(len(cantos)).reshape(-1, 3), "segmentos": np.zeros((0, 2), "i4"),
            "cores": [(*tuple(vista.ShapeColor)[:3], 1.0 - float(vista.Transparency) / 100.0)], "partes": [],
            "cor_linha": (0, 0, 0), "largura": 1.0}


def _tesselar(obj):
    """(pontos, normais, triângulos, segmentos, triângulos por face, aresta de cada segmento, início dos vértices) de um
    objeto que a vista ainda não desenhou."""
    pontos, normais, tri, seg, partes, arestas = [], [], [], [], [], []
    forma = obj.Shape.copy()
    forma.Placement = App.Placement()
    for face in forma.Faces:
        cantos, faces = face.tessellate(TOLERANCIA_MM)
        inicio = len(pontos)
        pontos += [tuple(p) for p in cantos]
        for p in cantos:
            try:
                normais.append(tuple(face.normalAt(*face.Surface.parameter(p))))
            except Exception:
                normais.append((0.0, 0.0, 0.0))
        tri += [tuple(inicio + i for i in f) for f in faces]
        partes.append(len(faces))
    for n, aresta in enumerate(forma.Edges):
        try:
            linha = aresta.discretize(Deflection=TOLERANCIA_MM)
        except Exception:
            continue
        inicio = len(pontos)
        pontos += [tuple(p) for p in linha]
        normais += [(0.0, 0.0, 0.0)] * len(linha)
        seg += [(inicio + i, inicio + i + 1) for i in range(len(linha) - 1)]
        arestas += [n] * (len(linha) - 1)
    vertices = len(pontos)
    pontos += [tuple(v.Point) for v in forma.Vertexes]
    normais += [(0.0, 0.0, 0.0)] * (len(pontos) - vertices)
    return (np.array(pontos, "f4").reshape(-1, 3), np.array(normais, "f4").reshape(-1, 3),
            np.array(tri, "i4").reshape(-1, 3), np.array(seg, "i4").reshape(-1, 2), partes,
            np.array(arestas, "i4"), vertices)


def peca(obj, ident, matriz=None):
    """As malhas e as linhas de um objeto com forma; None se não há o que desenhar.

    Args:
        matriz: posição a usar (4 x 4); sem ela, a posição global do objeto.
    """
    raiz = obj.ViewObject.RootNode
    pontos = _campo(_no(raiz, "SoCoordinate3"), "point", "f4", 3)
    pronta = None
    if not len(pontos) and matriz is not None and not obj.Shape.isNull():
        pronta = _tesselar(obj)  # objeto escondido no arquivo da biblioteca: a vista dele não foi calculada
        pontos = pronta[0]
    if not len(pontos):
        return None
    vista = obj.ViewObject
    modo = getattr(vista, "DisplayMode", "")
    faces, arestas = _no(raiz, "SoBrepFaceSet"), _no(raiz, "SoBrepEdgeSet")
    tri = regras.triangulos(_campo(faces, "coordIndex", "i4"))
    indices = _campo(arestas, "coordIndex", "i4")
    seg, da_aresta = regras.segmentos(indices), regras.arestas_dos_segmentos(indices)
    dos_vertices = _no(raiz, "SoBrepPointSet")
    vertices = dos_vertices.startIndex.getValue() if dos_vertices is not None else len(pontos)
    if pronta:
        tri, seg, da_aresta, vertices = pronta[2], pronta[3], pronta[5], pronta[6]
    if modo == "Wireframe":
        tri = tri[:0]
    elif modo == "Shaded" and len(tri):
        seg, da_aresta, vertices = seg[:0], da_aresta[:0], len(pontos)
    normais = pronta[1] if pronta else _campo(_no(raiz, "SoNormal"), "vector", "f4", 3)
    todas = np.zeros_like(pontos)
    n = min(len(normais), len(pontos))
    todas[:n] = normais[:n]
    m = _matriz(_posicao_global(obj)) if matriz is None else matriz
    alfa = 1.0 - float(getattr(vista, "Transparency", 0)) / 100.0
    cor = (*tuple(getattr(vista, "ShapeColor", (0.8, 0.8, 0.8)))[:3], alfa)
    cores, partes = [cor], (pronta[4] if pronta else _campo(faces, "partIndex", "i4").tolist()) if len(tri) else []
    if len(partes) > 1:
        por_face = [tuple(c) for c in getattr(vista, "DiffuseColor", ())]
        if len(por_face) == len(partes):
            opaco_e_um = tuple(int(v) for v in App.Version()[:2]) >= (1, 1)  # no 1.0, o 4º número é a transparência
            cores = [(*c[:3], (c[3] if opaco_e_um else 1.0 - c[3]) if len(c) > 3 else 1.0) for c in por_face]
    return {"ident": ident, "pontos": (pontos @ m[:3, :3].T + m[:3, 3]).astype("f4"),
            "normais": (todas @ m[:3, :3].T).astype("f4"), "triangulos": tri, "segmentos": seg, "cores": cores,
            "partes": partes, "arestas": da_aresta, "vertices": vertices, "cor_linha": tuple(getattr(vista, "LineColor", (0, 0, 0)))[:3],
            "largura": float(getattr(vista, "LineWidth", 1.0)), "tracejado": str(getattr(vista, "DrawStyle", ""))}


def texto(obj, ident):
    """Dados de um texto do Draft: linhas, posição (matriz), altura e entrelinha [mm], cor e alinhamento."""
    vista = obj.ViewObject
    altura = _mm(vista.FontSize)
    return {"ident": ident, "linhas": [str(t) for t in obj.Text], "matriz": _matriz(_posicao_global(obj)),
            "altura": altura, "passo": altura * float(getattr(vista, "LineSpacing", 1.0) or 1.0),
            "cor": tuple(getattr(vista, "TextColor", (0, 0, 0)))[:3], "alinhamento": str(vista.Justification),
            "fonte": str(getattr(vista, "FontName", ""))}


def pecas_do_objeto(obj, ident):
    """As peças de um objeto com forma, link ou malha; lista vazia nos outros."""
    if eh_forma(obj):
        lida = peca(obj, ident)
    elif obj.isDerivedFrom("App::Link"):
        return pecas_do_link(obj, ident)
    elif obj.isDerivedFrom("Mesh::Feature"):
        lida = peca_da_malha(obj, ident)
    else:
        return []
    return [lida] if lida is not None else []


def rastreadores(raiz, ignorar=()):
    """O que as ferramentas desenham na vista 3D enquanto esperam o mouse: um ``SoSwitch`` ligado, direto na raiz.

    Args:
        ignorar: nós que não interessam (a grade do Draft).

    Returns:
        (desenhos de linhas para ``core.manipulacao_gpu.bloco``, posições dos marcadores)
    """
    desenhos, marcas = [], []

    def descer(no, estado):
        def eh(tipo):
            return no.isOfType(coin.SoType.fromName(tipo))

        if eh("SoSwitch"):
            escolhido = no.whichChild.getValue()
            if escolhido == -1:
                return
            for filho in [no.getChild(escolhido)] if 0 <= escolhido < no.getNumChildren() else _filhos(no):
                descer(filho, estado)
        elif eh("SoGroup"):
            proprio = dict(estado) if eh("SoSeparator") else estado
            for filho in _filhos(no):
                descer(filho, proprio)
        elif eh("SoTransformation"):
            conta = coin.SoGetMatrixAction(coin.SbViewportRegion(100, 100))
            conta.apply(no)
            estado["matriz"] = np.array(conta.getMatrix().getValue(), float).reshape(4, 4) @ estado["matriz"]
        elif eh("SoBaseColor") and no.rgb.getNum():
            estado["cor"] = no.rgb[0].getValue()
        elif eh("SoDrawStyle"):
            estado["largura"] = no.lineWidth.getValue() or 1.0
        elif eh("SoCoordinate3"):
            pontos = _campo(no, "point", "f4", 3)
            estado["pontos"] = pontos @ estado["matriz"][:3, :3] + estado["matriz"][3, :3]
        elif eh("SoMarkerSet"):
            marcas.extend(tuple(float(v) for v in p) for p in estado["pontos"])
        elif eh("SoLineSet") or eh("SoIndexedLineSet"):
            linhas = _linhas_do_no(no, eh("SoIndexedLineSet"), estado["pontos"])
            if linhas:
                desenhos.append({"linhas": linhas, "cor": estado["cor"], "largura": estado["largura"]})

    for no in _filhos(raiz):
        if no.isOfType(coin.SoSwitch.getClassTypeId()) and not any(no == outro for outro in ignorar):
            descer(no, {"matriz": np.eye(4), "cor": (0.0, 0.0, 0.0), "largura": 1.0, "pontos": np.zeros((0, 3))})
    return desenhos, marcas


def _filhos(no):
    return [no.getChild(i) for i in range(no.getNumChildren())]


def _linhas_do_no(no, com_indices, pontos):
    if com_indices:
        pares = regras.segmentos(_campo(no, "coordIndex", "i4"))
        return [(pontos[a], pontos[b]) for a, b in pares if max(a, b) < len(pontos)]
    saida, inicio = [], 0
    for quantos in _campo(no, "numVertices", "i4").tolist() or [len(pontos)]:
        fim = len(pontos) if quantos < 0 else min(inicio + quantos, len(pontos))
        saida += [(pontos[i], pontos[i + 1]) for i in range(inicio, fim - 1)]
        inicio = fim
    return saida


class Leitor:
    """Guarda o que já foi lido de cada objeto: numa mudança, só o objeto mudado é lido de novo."""

    def __init__(self, doc):
        self.doc = doc
        self.numeros, self.nomes = {}, [None]  # nome -> número; número -> nome (0 = nada)
        self.pecas, self.textos, self.aparencias = {}, {}, {}
        self.grupos = {}
        self.falhas = []

    def numero(self, nome):
        if nome not in self.numeros:
            self.numeros[nome] = len(self.nomes)
            self.nomes.append(nome)
        return self.numeros[nome]

    def ler(self, nomes=None):
        """Lê o documento inteiro, ou só os objetos dados."""
        if nomes is None:
            self.pecas, self.textos, self.aparencias, self.falhas = {}, {}, {}, []
            objetos = self.doc.Objects
            self.grupos = {o.Name: _grupo(o) for o in objetos if hasattr(o, "Group") and o.ViewObject is not None}
        else:
            for nome in nomes:
                self.pecas.pop(nome, None)
                self.textos.pop(nome, None)
                self.aparencias.pop(nome, None)
            objetos = [o for o in map(self.doc.getObject, nomes) if o is not None]
        for obj in objetos:
            try:
                if eh_texto(obj) or eh_forma(obj) or obj.isDerivedFrom("App::Link") or obj.isDerivedFrom("Mesh::Feature"):
                    self.aparencias[obj.Name] = aparencia(obj)
                if not visivel(obj):
                    continue
                if eh_texto(obj):
                    self.textos[obj.Name] = texto(obj, self.numero(obj.Name))
                else:
                    lidas = pecas_do_objeto(obj, self.numero(obj.Name))
                    if lidas:
                        self.pecas[obj.Name] = lidas
            except Exception as erro:  # um objeto estranho não derruba a vista
                self.falhas.append(f"{obj.Label}: {erro}")

    def todas(self):
        """As peças de todos os objetos, para ``core.cena_gpu.montar``."""
        return [peca_ for lista in self.pecas.values() for peca_ in lista]

    def grupo_mudou(self, nomes):
        """Algum destes é um grupo que mudou de posição ou de visibilidade desde a última leitura."""
        for nome in nomes:
            obj = self.doc.getObject(nome)
            if obj is not None and hasattr(obj, "Group") and self.grupos.get(nome) not in (None, _grupo(obj)):
                return True
        return False

    def mudaram_de_aparencia(self):
        """Nomes dos objetos já lidos que estão com outra cor, linha, letra ou visibilidade."""
        saida = set()
        for nome, antes in self.aparencias.items():
            obj = self.doc.getObject(nome)
            if obj is not None and aparencia(obj) != antes:
                saida.add(nome)
        return saida

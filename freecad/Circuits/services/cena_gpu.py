"""Vista GPU (protótipo): lê do documento o que a vista 3D já calculou (malhas, linhas e cores)."""
import FreeCAD as App
import numpy as np
from pivy import coin

from freecad.Circuits.core import cena_gpu as regras

PROPRIEDADES = {"Shape", "Placement", "Visibility", "Text", "Group"}  # do objeto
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


def _grupo(obj):
    """O que, num grupo ou nível, vale para tudo o que está dentro."""
    return str(getattr(obj, "Placement", "")), bool(getattr(obj.ViewObject, "Visibility", True))


def eh_texto(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "") == "Text" and hasattr(obj, "Text")


def eh_forma(obj):
    return hasattr(obj, "Shape") and not hasattr(obj, "Group") and not obj.isDerivedFrom("App::Link")


def peca(obj, ident):
    """As malhas e as linhas de um objeto com forma, na posição global; None se não há o que desenhar."""
    raiz = obj.ViewObject.RootNode
    pontos = _campo(_no(raiz, "SoCoordinate3"), "point", "f4", 3)
    if not len(pontos):
        return None
    vista = obj.ViewObject
    modo = getattr(vista, "DisplayMode", "")
    faces, arestas = _no(raiz, "SoBrepFaceSet"), _no(raiz, "SoBrepEdgeSet")
    tri = regras.triangulos(_campo(faces, "coordIndex", "i4"))
    seg = regras.segmentos(_campo(arestas, "coordIndex", "i4"))
    if modo == "Wireframe":
        tri = tri[:0]
    elif modo == "Shaded" and len(tri):
        seg = seg[:0]
    normais = _campo(_no(raiz, "SoNormal"), "vector", "f4", 3)
    todas = np.zeros_like(pontos)
    n = min(len(normais), len(pontos))
    todas[:n] = normais[:n]
    m = _matriz(_posicao_global(obj))
    alfa = 1.0 - float(getattr(vista, "Transparency", 0)) / 100.0
    cor = (*tuple(getattr(vista, "ShapeColor", (0.8, 0.8, 0.8)))[:3], alfa)
    cores, partes = [cor], _campo(faces, "partIndex", "i4").tolist() if len(tri) else []
    if len(partes) > 1:
        por_face = [tuple(c) for c in getattr(vista, "DiffuseColor", ())]
        if len(por_face) == len(partes):
            opaco_e_um = tuple(int(v) for v in App.Version()[:2]) >= (1, 1)  # no 1.0, o 4º número é a transparência
            cores = [(*c[:3], (c[3] if opaco_e_um else 1.0 - c[3]) if len(c) > 3 else 1.0) for c in por_face]
    return {"ident": ident, "pontos": (pontos @ m[:3, :3].T + m[:3, 3]).astype("f4"),
            "normais": (todas @ m[:3, :3].T).astype("f4"), "triangulos": tri, "segmentos": seg, "cores": cores,
            "partes": partes, "cor_linha": tuple(getattr(vista, "LineColor", (0, 0, 0)))[:3],
            "largura": float(getattr(vista, "LineWidth", 1.0)), "tracejado": str(getattr(vista, "DrawStyle", ""))}


def texto(obj, ident):
    """Dados de um texto do Draft: linhas, posição (matriz), altura e entrelinha [mm], cor e alinhamento."""
    vista = obj.ViewObject
    altura = _mm(vista.FontSize)
    return {"ident": ident, "linhas": [str(t) for t in obj.Text], "matriz": _matriz(_posicao_global(obj)),
            "altura": altura, "passo": altura * float(getattr(vista, "LineSpacing", 1.0) or 1.0),
            "cor": tuple(getattr(vista, "TextColor", (0, 0, 0)))[:3], "alinhamento": str(vista.Justification),
            "fonte": str(getattr(vista, "FontName", ""))}


class Leitor:
    """Guarda o que já foi lido de cada objeto: numa mudança, só o objeto mudado é lido de novo."""

    def __init__(self, doc):
        self.doc = doc
        self.numeros, self.nomes = {}, [None]  # nome -> número; número -> nome (0 = nada)
        self.pecas, self.textos, self.aparencias = {}, {}, {}
        self.grupos = {}
        self.falhas, self.fora = [], 0  # fora: visíveis que o protótipo não desenha (links, imagens...)

    def numero(self, nome):
        if nome not in self.numeros:
            self.numeros[nome] = len(self.nomes)
            self.nomes.append(nome)
        return self.numeros[nome]

    def ler(self, nomes=None):
        """Lê o documento inteiro, ou só os objetos dados."""
        if nomes is None:
            self.pecas, self.textos, self.aparencias, self.falhas, self.fora = {}, {}, {}, [], 0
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
                if eh_texto(obj) or eh_forma(obj):
                    self.aparencias[obj.Name] = aparencia(obj)
                if not visivel(obj):
                    continue
                if eh_texto(obj):
                    self.textos[obj.Name] = texto(obj, self.numero(obj.Name))
                elif eh_forma(obj):
                    lida = peca(obj, self.numero(obj.Name))
                    if lida is not None:
                        self.pecas[obj.Name] = lida
                elif nomes is None and (obj.isDerivedFrom("App::Link") or obj.isDerivedFrom("Mesh::Feature")):
                    self.fora += 1
            except Exception as erro:  # um objeto estranho não derruba a vista
                self.falhas.append(f"{obj.Label}: {erro}")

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

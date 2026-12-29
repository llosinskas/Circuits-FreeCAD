"""Snap do Draft mais rápido em plantas grandes.

A cada movimento do mouse, o ``snapToExtensions`` (Extensão e Paralela) e o ``snapToIntersection``
(Interseção) do Draft percorrem em Python **todas** as arestas dos últimos 8 objetos por onde o
cursor passou: com uma planta DWG ou DXF entre eles, a linha travava a cada movimento. Este módulo
envolve as duas funções: durante a chamada, os objetos que elas pedem ao documento vêm com só as
arestas que podem valer perto do cursor (``core.snap``), e quem decide continua sendo o Draft.

Nos objetos de até ``LIMITE_ARESTAS`` o resultado é o mesmo. Nos maiores, Extensão e Paralela valem
só para a linha por onde o cursor passou por último (com milhares de linhas, sempre há um
prolongamento perto do cursor), e Interseção, para as linhas que passam perto dele.

Qualquer erro na escolha das arestas devolve o objeto inteiro, como sem este módulo.
"""
import sys

import FreeCAD as App
import numpy as np
import Part

from freecad.Circuits.core import snap as regras

LIMITE_ARESTAS = 200  # acima disto (planta importada), só as linhas perto do cursor
FOLGA = 3.0  # na interseção, vezes o raio: a distância na tela inclinada não é a do desenho
_GUARDADOS = 24  # objetos com as arestas guardadas (o Draft usa os últimos 8)

_instalado = None
_formas = {}  # (documento, objeto) -> _Lidas
_passou = {}  # (documento, objeto) -> índice da aresta por onde o cursor passou por último


class _Lidas:
    """As arestas de uma forma, lidas uma vez: a lista, as retas (n, 6) e o índice de cada uma."""

    def __init__(self, obj, forma):
        self.forma, self.arestas = forma, list(forma.Edges)
        self.grande = len(self.arestas) > LIMITE_ARESTAS
        self.curvas = []
        if self.grande:
            self.linhas, self.indices = _segmentos_da_vista(obj)
            return
        linhas, indices = [], []
        for i, aresta in enumerate(self.arestas):
            pontas = _pontas(aresta)
            if pontas is None:
                self.curvas.append(i)
            else:
                linhas.append(pontas)
                indices.append(i)
        self.linhas, self.indices = np.array(linhas, float).reshape(-1, 6), np.array(indices, int)


def _pontas(aresta):
    """As duas pontas de uma aresta reta, numa lista de 6 números; None se é curva."""
    try:
        if not isinstance(aresta.Curve, (Part.Line, Part.LineSegment)):
            return None
        a, b = aresta.Vertexes[0].Point, aresta.Vertexes[-1].Point
        return [a.x, a.y, a.z, b.x, b.y, b.z]
    except Exception:
        return None


def _segmentos_da_vista(obj):
    """Segmentos (n, 6) que a vista 3D já calculou e o índice da aresta de cada um: não lê a geometria."""
    from freecad.Circuits.services import cena_gpu  # só aqui: precisa do pivy

    peca = cena_gpu.peca(obj, 1)
    if peca is None or not len(peca["segmentos"]):
        return np.zeros((0, 6)), np.zeros(0, int)
    pontos, segmentos = np.asarray(peca["pontos"], float), np.asarray(peca["segmentos"])
    return np.hstack([pontos[segmentos[:, 0]], pontos[segmentos[:, 1]]]), np.asarray(peca["arestas"], int)


def _ler(obj):
    chave, forma = (App.ActiveDocument.Name, obj.Name), obj.Shape
    lidas = _formas.pop(chave, None)
    if lidas is None or not lidas.forma.isSame(forma):
        lidas = _Lidas(obj, forma)
    _formas[chave] = lidas  # no fim: o mais antigo é o primeiro a sair
    while len(_formas) > _GUARDADOS:
        _formas.pop(next(iter(_formas)))
    return lidas


class _Arestas(list):
    """As arestas escolhidas; pelo índice, a da forma inteira (o Draft usa o número da subforma)."""

    def __init__(self, escolhidas, todas):
        super().__init__(escolhidas)
        self._todas = todas

    def __getitem__(self, indice):
        return self._todas[indice]


class _Forma:
    def __init__(self, forma, arestas):
        self._forma, self.Edges = forma, arestas

    def __getattr__(self, nome):
        return getattr(self._forma, nome)


class _Objeto:
    """O objeto do documento, com a forma só com as arestas escolhidas por ``escolher``."""

    def __init__(self, obj, escolher):
        lidas = _ler(obj)
        self._obj, self._escolher = obj, escolher
        self.Shape = _Forma(lidas.forma, _Arestas([lidas.arestas[i] for i in escolher(obj, lidas)], lidas.arestas))

    def __getattr__(self, nome):
        valor = getattr(self._obj, nome)
        # na parede, o Draft usa também as arestas da linha de base
        return _leve(valor, self._escolher) if nome == "Base" else valor


def _leve(obj, escolher):
    try:
        if obj is None or not obj.isDerivedFrom("Part::Feature"):
            return obj
        return _Objeto(obj, escolher)
    except Exception as erro:
        App.Console.PrintLog(f"Circuits: snap com o objeto inteiro: {erro}\n")
        return obj


class _Documento:
    def __init__(self, doc, escolher):
        self._doc, self._escolher = doc, escolher

    def getObject(self, nome):
        return _leve(self._doc.getObject(nome), self._escolher)

    def __getattr__(self, nome):
        return getattr(self._doc, nome)


class _FreeCAD:
    def __init__(self, app, escolher):
        self._app, self.ActiveDocument = app, _Documento(app.ActiveDocument, escolher)

    def __getattr__(self, nome):
        return getattr(self._app, nome)


def _chamar(modulo, funcao, escolher, *args):
    """Chama a função do Draft com o ``App`` do módulo dela dando os objetos leves."""
    app = modulo.App
    modulo.App = _FreeCAD(app, escolher)
    try:
        return funcao(*args)
    finally:
        modulo.App = app


def _xyz(p):
    return p.x, p.y, p.z


def _so_a_que_passou(obj, lidas):
    indice = _passou.get((App.ActiveDocument.Name, obj.Name))
    return [indice] if indice is not None and indice < len(lidas.arestas) else []


def _no_plano(snapper, linhas):
    """As linhas projetadas no plano de trabalho, com a mesma conta do ``toWP`` do snapper."""
    origem = np.array(_xyz(snapper.toWP(App.Vector(0, 0, 0))))
    eixos = np.array([_xyz(snapper.toWP(App.Vector(*e))) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]) - origem
    return (linhas.reshape(-1, 3) @ eixos + origem).reshape(-1, 6)


def _anotar_aresta(snapper):
    """Guarda a aresta sob o cursor: a que se prolonga nos desenhos grandes."""
    from freecad.Circuits.UI import snap_conexao

    info = snapper.snapInfo or {}
    componente = str(info.get("Component", ""))
    if componente.startswith("Edge"):
        obj = snap_conexao._objeto_sob_o_cursor(snapper)
        if obj is not None:
            _passou[(App.ActiveDocument.Name, obj.Name)] = int(componente[4:]) - 1


def instalar(snapper):
    """Envolve as funções do snapper do Draft (uma vez por sessão). Devolve True se instalou."""
    global _instalado
    modulo = sys.modules.get(type(snapper).__module__)
    nomes = ("snapToObject", "snapToExtensions", "snapToIntersection")
    if _instalado is snapper or not hasattr(modulo, "App") or not all(hasattr(snapper, n) for n in nomes):
        return False
    prender, estender, cruzar = (getattr(snapper, nome) for nome in nomes)

    def snap_to_object(lastpoint, active, constrain, eline, point):
        try:
            _anotar_aresta(snapper)
        except Exception as erro:
            App.Console.PrintLog(f"Circuits: aresta sob o cursor: {erro}\n")
        return prender(lastpoint, active, constrain, eline, point)

    def snap_to_extensions(point, last, constrain, eline):
        def escolher(obj, lidas):
            if lidas.grande:
                return _so_a_que_passou(obj, lidas)
            serve = regras.retas_perto(lidas.linhas, _xyz(point), snapper.radius)
            if last and snapper.isEnabled("Parallel"):
                serve |= regras.paralelas_perto(lidas.linhas, _xyz(last), _xyz(point), snapper.radius)
            return lidas.indices[serve]

        return _chamar(modulo, estender, escolher, point, last, constrain, eline)

    def snap_to_intersection(shape):
        info = snapper.snapInfo or {}
        cursor = App.Vector(info.get("x", 0), info.get("y", 0), info.get("z", 0))
        raio = snapper.radius * FOLGA
        plano = _xyz(snapper.toWP(cursor)) if snapper.isEnabled("WorkingPlane") else None

        def escolher(_obj, lidas):
            perto = regras.segmentos_perto if lidas.grande else regras.retas_perto
            serve = perto(lidas.linhas, _xyz(cursor), raio)
            if plano is not None:  # interseção aparente: as linhas de outra altura, projetadas
                serve |= perto(_no_plano(snapper, lidas.linhas), plano, raio)
            return [*np.unique(lidas.indices[serve]), *lidas.curvas]

        return _chamar(modulo, cruzar, escolher, shape)

    snapper.snapToObject = snap_to_object
    snapper.snapToExtensions, snapper.snapToIntersection = snap_to_extensions, snap_to_intersection
    _instalado = snapper
    return True

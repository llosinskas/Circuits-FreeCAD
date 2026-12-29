"""Subida vertical paramétrica entre pavimentos: eletroduto, eletrocalha ou busway.

``Part::FeaturePython`` no ponto da subida, no piso do pavimento mais baixo que ela toca. As
entradas (tipo, pavimentos de origem e de destino, alturas de saída e de chegada, medidas)
refazem no ``execute`` o ``core.subidas.trecho`` e o 3D (``pecas_3d``). As cotas dos pavimentos
ficam na propriedade ``Pavimentos`` (``nome|cota``), atualizada pelo serviço
(``services.subidas``), que também desenha os símbolos em planta.
"""
import FreeCAD as App
import Part

from freecad.Circuits.core import subidas as regras
from freecad.Circuits.objects.coluna_medicao import quarto_e_opacidade

ENTRADAS = ("Tipo", "PavimentoOrigem", "PavimentoDestino", "AlturaSaida", "AlturaChegada", "DiametroEletroduto",
            "TipoEletroduto", "MaterialEletroduto", "Quantidade", "TipoEletrocalha", "LarguraEletrocalha",
            "AbaEletrocalha", "Corrente")


def _solido(peca):
    if peca["forma"] == "caixa":
        (x, y, z), (dx, dy, dz) = peca["origem"], peca["dims"]
        return Part.makeBox(dx, dy, dz, App.Vector(x, y, z))
    x, y, z = peca["origem"]
    return Part.makeCylinder(peca["raio"], peca["comprimento"], App.Vector(x, y, z), App.Vector(*peca["eixo"]))


def _texto(valor):
    return str(getattr(valor, "Value", valor))


class SubidaVertical:
    """Eletroduto, eletrocalha ou busway de um pavimento a outro."""

    Type = "SubidaVertical"

    def __init__(self, obj):
        obj.Proxy = self
        self._add_properties(obj)

    @staticmethod
    def _add_properties(obj):
        def propriedade(tipo, nome, grupo, dica, valor=None, somente_leitura=False):
            if hasattr(obj, nome):
                return
            obj.addProperty(tipo, nome, grupo, dica)
            if valor is not None:
                setattr(obj, nome, valor)
            if somente_leitura:
                obj.setEditorMode(nome, 1)

        def lista(nome, grupo, dica, opcoes, valor):
            if hasattr(obj, nome):  # projeto antigo: ganha as opções novas e mantém a escolha
                atual = _texto(getattr(obj, nome))
                if atual in opcoes and list(obj.getEnumerationsOfProperty(nome)) != list(opcoes):
                    setattr(obj, nome, list(opcoes))
                    setattr(obj, nome, atual)
                return
            obj.addProperty("App::PropertyEnumeration", nome, grupo, dica)
            setattr(obj, nome, list(opcoes))
            setattr(obj, nome, valor)

        p = regras.PADROES
        g = "Subida"
        lista("Tipo", g, "Eletroduto, eletrocalha ou busway", regras.TIPOS, p["Tipo"])
        propriedade("App::PropertyString", "PavimentoOrigem", g, "Pavimento de onde a subida sai")
        propriedade("App::PropertyString", "PavimentoDestino", g, "Pavimento aonde a subida chega")
        propriedade("App::PropertyFloat", "AlturaSaida", g, "Altura da saída, do piso da origem [mm]", p["AlturaSaida"])
        propriedade("App::PropertyFloat", "AlturaChegada", g, "Altura da chegada, do piso do destino [mm]",
                    p["AlturaChegada"])
        propriedade("App::PropertyStringList", "Pavimentos", g, "Pavimentos do projeto (nome|cota do piso [mm]), "
                    "atualizados pela bancada")
        e = "Eletroduto"
        lista("DiametroEletroduto", e, "Diâmetro nominal [pol]", regras.DIAMETROS, p["DiametroEletroduto"])
        lista("TipoEletroduto", e, "Rígido ou flexível", regras.TIPOS_ELETRODUTO, p["TipoEletroduto"])
        lista("MaterialEletroduto", e, "PVC normal ou reforçado, PEAD, aço galvanizado ou alumínio", regras.MATERIAIS, p["MaterialEletroduto"])
        propriedade("App::PropertyInteger", "Quantidade", e, "Eletrodutos lado a lado", p["Quantidade"])
        c = "Eletrocalha"
        lista("TipoEletrocalha", c, "Eletrocalha perfurada, lisa ou leito", regras.TIPOS_ELETROCALHA,
              p["TipoEletrocalha"])
        propriedade("App::PropertyFloat", "LarguraEletrocalha", c, "Largura [mm]", p["LarguraEletrocalha"])
        propriedade("App::PropertyFloat", "AbaEletrocalha", c, "Altura da aba [mm]", p["AbaEletrocalha"])
        lista("Corrente", "Busway", "Corrente nominal do busway [A]", regras.CORRENTES, p["Corrente"])
        r = "Resultado"
        propriedade("App::PropertyFloat", "Comprimento", r, "Comprimento da subida [mm]", 0.0, True)
        propriedade("App::PropertyInteger", "Lajes", r, "Lajes atravessadas", 0, True)
        propriedade("App::PropertyStringList", "Resumo", r, "Descrição da subida em cada pavimento", None, True)
        propriedade("App::PropertyStringList", "TiposDasPecas", r, "Tipo de cada sólido, para as cores")
        obj.setEditorMode("TiposDasPecas", 2)

    @staticmethod
    def dados(obj):
        """Entradas do objeto, com as chaves de ``core.subidas.PADROES``."""
        dados = {nome: getattr(obj, nome) for nome in ENTRADAS if hasattr(obj, nome)}
        for nome in ("Tipo", "DiametroEletroduto", "TipoEletroduto", "MaterialEletroduto", "TipoEletrocalha",
                     "Corrente", "PavimentoOrigem", "PavimentoDestino"):
            dados[nome] = _texto(dados.get(nome, ""))
        for nome in ("AlturaSaida", "AlturaChegada", "LarguraEletrocalha", "AbaEletrocalha"):
            dados[nome] = float(_texto(dados.get(nome, 0.0)))
        dados["Quantidade"] = int(dados.get("Quantidade", 1))
        return dados

    def trecho(self, obj):
        return regras.trecho(regras.pavimentos_do_texto(obj.Pavimentos), _texto(obj.PavimentoOrigem),
                             _texto(obj.PavimentoDestino), float(obj.AlturaSaida), float(obj.AlturaChegada))

    def execute(self, obj):
        posicao = obj.Placement
        try:
            t = self.trecho(obj)
        except ValueError as erro:
            obj.Resumo = [str(erro)]
            obj.Comprimento, obj.Lajes, obj.TiposDasPecas = 0.0, 0, []
            obj.Shape = Part.Shape()
            obj.Placement = posicao
            return
        dados = self.dados(obj)
        pecas = regras.pecas_3d(dados, t)
        obj.Comprimento = float(t["comprimento"])
        obj.Lajes = len(t["lajes"])
        obj.Resumo = regras.resumo(dados, t)
        obj.TiposDasPecas = [peca["cor_tipo"] for peca in pecas]
        obj.Shape = Part.makeCompound([_solido(peca) for peca in pecas]) if pecas else Part.Shape()
        obj.Placement = posicao

    def onDocumentRestored(self, obj):
        self._add_properties(obj)
        pintar(obj)

    def dumps(self):
        return {"Type": self.Type}

    def loads(self, state):
        if state:
            self.Type = state.get("Type", "SubidaVertical")


def cores_das_faces(forma, tipos, opacidade=None):
    """Cor de cada face pelo tipo do sólido (``core.subidas.CORES``), opaca no FreeCAD 1.0 e no 1.1."""
    if opacidade is None:
        opacidade = quarto_e_opacidade()
    cores = []
    for solido, tipo in zip(forma.Solids, tipos):
        r, g, b = regras.CORES.get(tipo, (0.7, 0.7, 0.7))
        cores += [(r, g, b, 1.0 if opacidade else 0.0)] * len(solido.Faces)
    return cores


def pintar(fp):
    vobj = getattr(fp, "ViewObject", None)
    if vobj is None:
        return
    try:
        cores = cores_das_faces(fp.Shape, list(fp.TiposDasPecas))
        if cores and len(cores) == len(fp.Shape.Faces):
            vobj.DiffuseColor = cores
    except Exception as erro:
        App.Console.PrintWarning(f"Subida vertical: cores não aplicadas ({erro}).\n")


class ViewProviderSubidaVertical:
    """Pinta a subida, as junções do busway e as barreiras corta-fogo."""

    def __init__(self, vobj):
        vobj.Proxy = self

    def getIcon(self):
        import os
        from freecad.Circuits import ICON_PATH
        return os.path.join(ICON_PATH, "subida_vertical.svg")

    def attach(self, vobj):
        self.ViewObject = vobj
        self.Object = vobj.Object

    def updateData(self, fp, prop):
        if prop in ("Shape", "TiposDasPecas"):
            pintar(fp)

    def onChanged(self, vp, prop):
        pass

    def getDefaultDisplayMode(self):
        return "Shaded"

    def dumps(self):
        return None

    def loads(self, state):
        return None


def create_subida(doc=None, **valores):
    """Cria a subida no documento com os valores dados (nomes das propriedades)."""
    doc = doc or App.activeDocument()
    obj = doc.addObject("Part::FeaturePython", "Subida")
    SubidaVertical(obj)
    try:
        ViewProviderSubidaVertical(obj.ViewObject)
        obj.ViewObject.DisplayMode = "Shaded"
    except Exception:
        pass
    for chave, valor in valores.items():
        if hasattr(obj, chave):
            setattr(obj, chave, valor)
    doc.recompute()
    return obj

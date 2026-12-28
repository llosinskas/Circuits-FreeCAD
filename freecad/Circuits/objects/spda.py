"""SPDA externo paramétrico (NBR 5419-3:2026): captação, descidas, anel de aterramento, hastes e caixas.

``Part::FeaturePython`` com o contorno da cobertura e as escolhas do projeto (classe, método de
captação, material, cotas, hastes, resistividade, densidade de descargas). O ``execute`` refaz o
``core.spda.dimensionar`` e o 3D (``pecas_3d``), em coordenadas absolutas; os desenhos em planta
são do serviço (``services.spda``).
"""
import FreeCAD as App
import Part

from freecad.Circuits.core import spda as regras
from freecad.Circuits.core import termotecnica
from freecad.Circuits.objects.coluna_medicao import quarto_e_opacidade

SEPARADOR = "|"
ENTRADAS = regras.PROPRIEDADES


def pontos_em_texto(pontos):
    return [f"{float(x):g}{SEPARADOR}{float(y):g}" for x, y in pontos]


def pontos_do_texto(linhas):
    pontos = []
    for linha in linhas or []:
        partes = str(linha).split(SEPARADOR)
        if len(partes) == 2:
            try:
                pontos.append((float(partes[0]), float(partes[1])))
            except ValueError:
                continue
    return pontos


def _texto(valor):
    return str(getattr(valor, "Value", valor))


def _solido(peca):
    if peca["forma"] == "caixa":
        (x, y, z), (dx, dy, dz) = peca["origem"], peca["dims"]
        return Part.makeBox(dx, dy, dz, App.Vector(x, y, z))
    x, y, z = peca["origem"]
    if peca["forma"] == "barra":  # barra chata: a seção (largura x espessura) ao longo do eixo
        eixo, normal = App.Vector(*peca["eixo"]), App.Vector(*peca["normal"])
        lado = eixo.cross(normal)
        lado.normalize()
        meio, alto = lado * (peca["largura"] / 2.0), normal * peca["espessura"]
        canto = App.Vector(x, y, z) - meio
        fio = Part.makePolygon([canto, canto + meio * 2, canto + meio * 2 + alto, canto + alto, canto])
        return Part.Face(fio).extrude(eixo * peca["comprimento"])
    return Part.makeCylinder(peca["raio"], peca["comprimento"], App.Vector(x, y, z), App.Vector(*peca["eixo"]))


class SPDA:
    """SPDA externo da edificação, refeito a cada mudança das entradas."""

    Type = "SPDA"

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
            if hasattr(obj, nome):
                if list(obj.getEnumerationsOfProperty(nome)) == list(opcoes):
                    return
                valor = str(getattr(obj, nome))  # projeto antigo: as opções novas, com a mesma escolha
            else:
                obj.addProperty("App::PropertyEnumeration", nome, grupo, dica)
            setattr(obj, nome, list(opcoes))
            setattr(obj, nome, valor)

        p = regras.PADROES
        g = "SPDA"
        lista("Classe", g, "Nível de proteção (NP), a antiga classe do SPDA", regras.CLASSES, p["classe"])
        lista("Metodo", g, "Método de captação", regras.METODOS, p["metodo"])
        lista("MaterialCondutor", g, "Material da captação e das descidas (o nome não é Material, que o nível do BIM lê como material dele)", list(regras.MATERIAIS), p["material"])
        lista("BarraChata", g, "Barra chata da captação e das descidas, no SPDA de alumínio",
              termotecnica.NOMES_DAS_BARRAS, p["barra"])
        lista("FixacaoCondutor", g, "Fixação dos condutores: parafuso e bucha, isolador ou suporte colado",
              termotecnica.FIXACOES, p["fixacao"])
        propriedade("App::PropertyStringList", "Contorno", g, "Contorno da cobertura (x|y [mm])")
        propriedade("App::PropertyFloat", "CotaCobertura", g, "Cota absoluta da cobertura, onde fica a captação [mm]", 0.0)
        propriedade("App::PropertyFloat", "CotaBase", g, "Cota absoluta do terreno [mm]", 0.0)
        c = "Captação"
        propriedade("App::PropertyFloat", "AlturaCaptor", c, "Altura do mastro do captor acima da cobertura [mm]",
                    p["altura_captor"])
        propriedade("App::PropertyBool", "Minicaptores", c, "Terminais aéreos nos cantos e na borda", p["minicaptores"])
        propriedade("App::PropertyFloat", "EspacamentoMinicaptores", c, "Espaçamento dos terminais aéreos [mm]",
                    p["espacamento_minicaptores"])
        a = "Aterramento"
        propriedade("App::PropertyBool", "Hastes", a, "Uma haste em cada descida", p["hastes"])
        propriedade("App::PropertyFloat", "ComprimentoHaste", a, "Comprimento das hastes [mm]", p["comprimento_haste"])
        propriedade("App::PropertyFloat", "AfastamentoAnel", a, "Distância do anel à fachada [mm]", p["afastamento_anel"])
        propriedade("App::PropertyFloat", "ProfundidadeAnel", a, "Profundidade do anel [mm]", p["profundidade_anel"])
        propriedade("App::PropertyFloat", "Resistividade", a, "Resistividade do solo [Ω·m]", p["resistividade"])
        propriedade("App::PropertyString", "BEP", a, "Posição do BEP no terreno (x|y [mm]), vazio se não houver")
        r = "Risco"
        propriedade("App::PropertyFloat", "Ng", r, "Densidade de descargas atmosféricas [raios/km²/ano]: a do município, NBR 5419-2:2026, anexo F", p["ng"])
        lista("Localizacao", r, "Localização da estrutura (fator Cd)", list(regras.LOCALIZACAO), p["local"])
        s = "Resultado"
        propriedade("App::PropertyInteger", "Descidas", s, "Quantidade de descidas", 0, True)
        propriedade("App::PropertyFloat", "Nd", s, "Frequência de descargas na estrutura [por ano]", 0.0, True)
        propriedade("App::PropertyStringList", "Resumo", s, "Resumo do projeto", None, True)
        propriedade("App::PropertyStringList", "TiposDasPecas", s, "Tipo de cada sólido, para as cores")
        obj.setEditorMode("TiposDasPecas", 2)

    @staticmethod
    def dados(obj):
        """Entradas do objeto com as chaves de ``core.spda.PADROES``."""
        dados = {}
        for nome, chave in ENTRADAS.items():
            valor = getattr(obj, nome, regras.PADROES[chave])
            dados[chave] = valor if isinstance(valor, bool) else (
                _texto(valor) if isinstance(regras.PADROES[chave], str) else float(_texto(valor)))
        return dados

    def resultado(self, obj):
        bep = pontos_do_texto([obj.BEP]) if getattr(obj, "BEP", "") else []
        return regras.dimensionar(pontos_do_texto(obj.Contorno), float(obj.CotaCobertura), float(obj.CotaBase),
                                  self.dados(obj), bep[0] if bep else None)

    def execute(self, obj):
        try:
            r = self.resultado(obj)
        except ValueError as erro:
            obj.Resumo, obj.Descidas, obj.Nd, obj.TiposDasPecas = [str(erro)], 0, 0.0, []
            obj.Shape = Part.Shape()
            return
        pecas = regras.pecas_3d(r)
        obj.Descidas, obj.Nd, obj.Resumo = len(r["descidas"]), float(r["nd"]), regras.resumo(r)
        obj.TiposDasPecas = [peca["cor_tipo"] for peca in pecas]
        posicao = obj.Placement
        obj.Shape = Part.makeCompound([_solido(peca) for peca in pecas]) if pecas else Part.Shape()
        obj.Placement = posicao

    def onDocumentRestored(self, obj):
        self._add_properties(obj)
        pintar(obj)

    def dumps(self):
        return {"Type": self.Type}

    def loads(self, state):
        if state:
            self.Type = state.get("Type", "SPDA")


def cores_das_faces(forma, tipos, opacidade=None):
    """Cor de cada face pelo tipo do sólido (``core.spda.CORES``), opaca no FreeCAD 1.0 e no 1.1."""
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
        App.Console.PrintWarning(f"SPDA: cores não aplicadas ({erro}).\n")


class ViewProviderSPDA:
    """Pinta os cabos de cobre, as barras de alumínio, os captores, as hastes e as caixas de inspeção."""

    def __init__(self, vobj):
        vobj.Proxy = self

    def getIcon(self):
        import os
        from freecad.Circuits import ICON_PATH
        return os.path.join(ICON_PATH, "spda.svg")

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


def create_spda(doc=None, **valores):
    """Cria o SPDA no documento com os valores dados (nomes das propriedades)."""
    doc = doc or App.activeDocument()
    obj = doc.addObject("Part::FeaturePython", "SPDA")
    SPDA(obj)
    try:
        ViewProviderSPDA(obj.ViewObject)
        obj.ViewObject.DisplayMode = "Shaded"
    except Exception:
        pass
    for chave, valor in valores.items():
        if hasattr(obj, chave):
            setattr(obj, chave, valor)
    obj.Label = f"SPDA NP {obj.Classe}"
    doc.recompute()
    return obj

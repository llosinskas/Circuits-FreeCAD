"""
Objeto FeaturePython para Interruptor (Switch).
Desenha o símbolo 2D na planta (círculo cortado pelo número de seções + linha na borda; RaioSimbolo x Escala),
fixado pela ponta da linha, na parede,
e armazena propriedades para geração posterior da caixa 3D.
"""

import math

import FreeCAD as App
import Part

from freecad.Circuits.core import caixa_combinada
from freecad.Circuits.core.caixa_combinada import caixa_de, quantas_tomadas, tomadas_da_caixa, tomadas_do_ponto
from freecad.Circuits.core.simbolos import (COR_INTERRUPTOR, FIXACOES, LUZES, MAXIMO_SECOES, SINAIS, ampliacao,
                                             centro_da_luz, geometria_interruptor, sigla_interruptor)
from freecad.Circuits.core.simbolos import textos_do_sinal as lugares_do_sinal
from freecad.Circuits.objects.ponto import acompanhar_cota, cor_e_a_padrao, pintar, tamanho_do_ponto

try:
    import FreeCADGui as Gui
    GUI_AVAILABLE = True
except ImportError:
    GUI_AVAILABLE = False


def pintar_interruptor(obj, ao_abrir=False):
    """Pinta o interruptor de verde; ao abrir um arquivo, só se ele ainda está no preto padrão."""
    vista = getattr(obj, "ViewObject", None)
    if vista is None or not getattr(obj, "CorAutomatica", False) or (ao_abrir and not cor_e_a_padrao(vista)):
        return
    pintar(vista, COR_INTERRUPTOR)


def secoes_do(obj):
    """Número de interruptores na caixa; 1 nos objetos de versões antigas."""
    return max(1, int(getattr(obj, "Secoes", 1) or 1))


def distancia_da_parede(obj):
    """Quanto as tomadas da mesma caixa, desenhadas atrás do interruptor, o afastam da parede [mm]."""
    return max((caixa_combinada.comprimento_das_tomadas(tamanho_do_ponto(t), tomadas_do_ponto(t))
                for t in tomadas_da_caixa(obj)), default=0.0)


def ajustar_largura(obj):
    """Caixa 4x2 ou 4x4 pelo número de módulos; a largura que o usuário escolheu fica."""
    certa = caixa_combinada.largura_da_caixa(secoes_do(obj), quantas_tomadas(obj))
    if float(obj.CaixaLargura) in (60.0, 100.0) and float(obj.CaixaLargura) != certa:
        obj.CaixaLargura = certa


def fixado_pela_linha(obj):
    return str(getattr(obj, "Fixacao", "")) == "Linha"


def _angulo(obj):
    """Rotação do símbolo na planta [graus]."""
    eixo = obj.Placement.Rotation.multVec(App.Vector(1, 0, 0))
    return math.degrees(math.atan2(eixo.y, eixo.x))


def centro_do_simbolo(obj):
    """Centro do desenho, na planta: o do círculo no interruptor fixado pela linha e na arandela,
    o dos ``SINAIS`` (campainha, cigarra e botão); senão, o ponto de inserção."""
    simbolo = str(getattr(obj, "Simbolo", ""))
    if simbolo in LUZES:
        x, y = centro_da_luz(simbolo, tamanho_do_ponto(obj) * ampliacao(simbolo))
        return obj.Placement.multVec(App.Vector(x, y, 0)) if x or y else obj.Placement.Base
    if simbolo in SINAIS:
        return obj.Placement.multVec(App.Vector(SINAIS[simbolo]["centro"] * tamanho_do_ponto(obj), 0, 0))
    if not fixado_pela_linha(obj):
        return obj.Placement.Base
    escala = float(getattr(obj, "Escala", 1.0) or 1.0)
    escala = escala if escala > 0 else 1.0
    distancia = (float(obj.RaioSimbolo) + float(obj.LinhaComprimento)) * escala
    return obj.Placement.multVec(App.Vector(distancia + distancia_da_parede(obj), 0, 0))


def textos_do_sinal(obj, altura_fio=0.0, fios=0):
    """((ponto, alinhamento) do texto, ponto do começo da fiação) da campainha, da cigarra e do botão; None nos outros."""
    simbolo = str(getattr(obj, "Simbolo", ""))
    if simbolo not in SINAIS:
        return None
    direcao, base = obj.Placement.Rotation.multVec(App.Vector(1, 0, 0)), obj.Placement.Base
    (x, y, alinhamento), (fx, fy) = lugares_do_sinal(simbolo, direcao.x, direcao.y, tamanho_do_ponto(obj), altura_fio, fios)
    return (base + App.Vector(x, y, 0), alinhamento), base + App.Vector(fx, fy, 0)


def lado_do_ambiente(obj):
    """1 se o interruptor fixado pela linha está virado para cima na planta (parede embaixo dele), -1 se para baixo, 0 nos outros casos. Diz de que lado do símbolo os textos não caem na parede."""
    if not fixado_pela_linha(obj):
        return 0
    y = obj.Placement.Rotation.multVec(App.Vector(1, 0, 0)).y
    return 1 if y > 0.5 else -1 if y < -0.5 else 0


class Switch:
    """FeaturePython customizado para representar um Interruptor na planta 2D."""

    Type = "Switch"

    def __init__(self, obj):
        obj.Proxy = self
        self._add_properties(obj, fixacao="Linha")

    def _add_properties(self, obj, fixacao="Centro"):
        """Cria as propriedades que faltam. ``fixacao`` vale só para a propriedade nova: os
        interruptores de projetos antigos foram postos pelo centro e continuam onde estão."""
        # --- Snap especial do Draft: o eletroduto prende no ponto da caixa ---
        if not hasattr(obj, "SnapPoints"):
            obj.addProperty("App::PropertyVectorList", "SnapPoints", "Símbolo 2D",
                            "Ponto de ligação dos eletrodutos (a caixa), oferecido pelo snap especial")
            obj.SnapPoints = [App.Vector(0, 0, 0)]
            obj.setEditorMode("SnapPoints", 2)

        # --- Identificação ---
        if not hasattr(obj, "Circuito"):
            obj.addProperty(
                "App::PropertyString", "Circuito", "Interruptor",
                "Número do circuito no quadro"
            ).Circuito = "1"

        if not hasattr(obj, "Comando"):
            obj.addProperty(
                "App::PropertyString", "Comando", "Interruptor",
                "Letra do comando (a, b, c, ...); com mais de uma seção, uma letra para cada (a,b)"
            ).Comando = "a"

        if not hasattr(obj, "Tipo"):
            obj.addProperty(
                "App::PropertyEnumeration", "Tipo", "Interruptor",
                "Tipo do interruptor"
            )
            obj.Tipo = ["Simples", "Paralelo", "Intermediário"]
            obj.Tipo = "Simples"

        if not hasattr(obj, "Secoes"):
            obj.addProperty(
                "App::PropertyIntegerConstraint", "Secoes", "Interruptor",
                "Número de interruptores na mesma caixa: o círculo do símbolo é cortado em tantas partes"
            ).Secoes = (1, 1, MAXIMO_SECOES, 1)

        # --- Geometria 2D ---
        if not hasattr(obj, "Fixacao"):
            obj.addProperty(
                "App::PropertyEnumeration", "Fixacao", "Símbolo 2D",
                "Ponto do símbolo que fica na parede: a ponta da linha ou o centro do círculo"
            ).Fixacao = list(FIXACOES)
            obj.Fixacao = fixacao

        if not hasattr(obj, "RaioSimbolo"):
            obj.addProperty(
                "App::PropertyDistance", "RaioSimbolo", "Símbolo 2D",
                "Raio do círculo do símbolo na planta"
            ).RaioSimbolo = 80.0

        if not hasattr(obj, "LinhaComprimento"):
            obj.addProperty(
                "App::PropertyDistance", "LinhaComprimento", "Símbolo 2D",
                "Comprimento da linha que sai da borda do círculo"
            ).LinhaComprimento = 40.0

        if not hasattr(obj, "Escala"):
            obj.addProperty(
                "App::PropertyFloat", "Escala", "Símbolo 2D",
                "Multiplica o tamanho do símbolo (2 = dobro)"
            ).Escala = 1.0

        if not hasattr(obj, "MostrarTipo"):
            obj.addProperty(
                "App::PropertyBool", "MostrarTipo", "Símbolo 2D",
                "Escreve o tipo ao lado do círculo: S (simples), P (paralelo) ou FW (four-way)"
            ).MostrarTipo = True

        if not hasattr(obj, "CorAutomatica"):
            self._criando = True  # criar a propriedade não repinta (a cor pode ser do usuário)
            obj.addProperty(
                "App::PropertyBool", "CorAutomatica", "Símbolo 2D",
                "Interruptor em verde na planta. Desligue para escolher a cor na aba Vista"
            ).CorAutomatica = True
            self._criando = False

        # --- Geração 3D ---
        if not hasattr(obj, "Altura3D"):
            obj.addProperty(
                "App::PropertyDistance", "Altura3D", "Caixa 3D",
                "Altura (elevação Z) onde a caixa será posicionada"
            ).Altura3D = 1200.0

        if not hasattr(obj, "CotaPiso"):
            self._criando = True  # criar a propriedade não move o interruptor
            obj.addProperty(
                "App::PropertyDistance", "CotaPiso", "Caixa 3D",
                "Cota do piso do pavimento, preenchida pela bancada. O símbolo 2D fica nela; a caixa 3D, em CotaPiso + Altura3D"
            ).CotaPiso = 0.0
            obj.setEditorMode("CotaPiso", 1)
            self._criando = False

        if not hasattr(obj, "CaixaAltura"):
            obj.addProperty(
                "App::PropertyDistance", "CaixaAltura", "Caixa 3D",
                "Altura da caixa 4x2 (eixo Z)"
            ).CaixaAltura = 100.0

        if not hasattr(obj, "CaixaLargura"):
            obj.addProperty(
                "App::PropertyDistance", "CaixaLargura", "Caixa 3D",
                "Largura da caixa 4x2 (eixo X)"
            ).CaixaLargura = 60.0

        if not hasattr(obj, "CaixaProfundidade"):
            obj.addProperty(
                "App::PropertyDistance", "CaixaProfundidade", "Caixa 3D",
                "Profundidade da caixa 4x2 (eixo Y)"
            ).CaixaProfundidade = 40.0

    def execute(self, obj):
        """Gera o símbolo 2D (``core.simbolos.geometria_interruptor``), no plano Z=0."""
        raio = obj.RaioSimbolo.Value if hasattr(obj.RaioSimbolo, "Value") else float(obj.RaioSimbolo)
        linha = obj.LinhaComprimento.Value if hasattr(obj.LinhaComprimento, "Value") else float(obj.LinhaComprimento)

        escala = float(getattr(obj, "Escala", 1.0))
        if escala > 0:
            raio *= escala
            linha *= escala
        if raio <= 0:
            return
        edges = []
        tipo, fixacao = str(getattr(obj, "Tipo", "Simples")), str(getattr(obj, "Fixacao", "Centro"))
        formas = geometria_interruptor(tipo, secoes=secoes_do(obj), fixacao=fixacao, raio=raio, linha=linha)
        if getattr(obj, "MostrarTipo", True):
            formas += sigla_interruptor(tipo, fixacao=fixacao, angulo=_angulo(obj), raio=raio, linha=linha)
        if fixacao == "Linha":
            formas = caixa_combinada.interruptor_na_frente(formas, distancia_da_parede(obj))
        for forma in formas:
            if forma[0] == "circulo":
                edges.append(Part.makeCircle(forma[3], App.Vector(forma[1], forma[2], 0), App.Vector(0, 0, 1)))
            else:
                edges.append(Part.makeLine(App.Vector(forma[1], forma[2], 0), App.Vector(forma[3], forma[4], 0)))

        # Vértice no ponto de inserção (a caixa), onde o snap do Draft prende o eletroduto.
        compound = Part.makeCompound(edges + [Part.Vertex(App.Vector(0, 0, 0))])
        obj.Shape = compound

    def onChanged(self, fp, prop):
        """Mantém o símbolo 2D do interruptor na cota do piso do pavimento e na cor automática."""
        acompanhar_cota(fp, prop)
        if prop == "Secoes" and hasattr(fp, "CaixaLargura") and "Restore" not in getattr(fp, "State", ()):
            ajustar_largura(fp)
        if prop == "CorAutomatica" and not getattr(self, "_criando", False) and "Restore" not in getattr(fp, "State", ()):
            pintar_interruptor(fp)

    def onDocumentRestored(self, obj):
        """Acrescenta propriedades criadas em versões mais novas da bancada (como CotaPiso)."""
        self._add_properties(obj)
        pintar_interruptor(obj, ao_abrir=True)

    def dumps(self):
        return {"Type": self.Type}

    def loads(self, state):
        if state:
            self.Type = state.get("Type", "Switch")


class ViewProviderSwitch:
    """Provedor visual para o Switch."""

    def __init__(self, vobj):
        vobj.Proxy = self

    def getIcon(self):
        import os
        from freecad.Circuits import ICON_PATH
        return os.path.join(ICON_PATH, "interruptor.svg")

    def attach(self, vobj):
        self.ViewObject = vobj
        self.Object = vobj.Object

    def updateData(self, fp, prop):
        pass

    def onChanged(self, vp, prop):
        pass

    def getDefaultDisplayMode(self):
        return "Flat Lines"

    def dumps(self):
        return None

    def loads(self, state):
        return None


def create_switch(name="Interruptor", placement=None):
    """Função utilitária para criar um Switch no documento ativo.
    
    Args:
        name: Nome interno do objeto.
        placement: App.Placement opcional para posicionar na planta.
        
    Returns:
        O objeto FreeCAD criado, ou None se não houver documento ativo.
    """
    doc = App.activeDocument()
    if not doc:
        return None

    obj = doc.addObject("Part::FeaturePython", name)
    Switch(obj)

    if GUI_AVAILABLE:
        ViewProviderSwitch(obj.ViewObject)
        obj.ViewObject.PointSize = 1  # os vértices borrariam a sigla do tipo
        pintar_interruptor(obj)

    if placement:
        obj.Placement = placement

    doc.recompute()
    return obj

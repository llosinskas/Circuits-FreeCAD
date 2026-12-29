"""Objeto FeaturePython para pontos elétricos em planta (PontoEletrico).

Um único objeto serve tomadas, pontos de energia e iluminação: a propriedade
``Simbolo`` escolhe o desenho 2D em ``core.simbolos``. Os dados elétricos
(potência, tensão, circuito) são lidos por ``services.circuitos`` para montar
os circuitos do quadro e o diagrama unifilar.

Depois de usado em projetos, o nome deste módulo e das classes fica congelado.
"""
import math
import os

import FreeCAD as App
import Part

from freecad.Circuits.core import caixa_combinada, simbolos
from freecad.Circuits.core.caixa_combinada import caixa_de, tomadas_do_ponto
from freecad.Circuits.core.circuitos import OPCOES_DR
from freecad.Circuits.core.pavimentos import cota_de_desenho
from freecad.Circuits.core.simbologia import tamanho_efetivo

try:
    import FreeCADGui as Gui  # noqa: F401
    GUI_AVAILABLE = True
except ImportError:
    GUI_AVAILABLE = False

TAMANHO_PADRAO = 200.0  # mm: cerca de 4 mm impressos em 1:50
TENSOES = ["127V", "220V", "380V"]
DICA_DR = ("DR do circuito. Automático: tomadas e pontos de uso específico (todos, no TT). A escolha de um ponto vale "
           "para o circuito inteiro; use Definir circuito e depois Montar circuitos")
PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"


def escala_padrao():
    """Escala dos símbolos novos, gravada pelo comando Escala dos símbolos."""
    return App.ParamGet(PREFERENCIAS).GetFloat("EscalaSimbolos", 1.0) or 1.0


def tamanho_do_ponto(obj):
    """Tamanho do símbolo na planta, em mm, já com a escala."""
    tamanho = obj.Tamanho.Value if hasattr(obj.Tamanho, "Value") else float(obj.Tamanho)
    return tamanho_efetivo(tamanho, getattr(obj, "Escala", 1.0))


def _mm(valor):
    return valor.Value if hasattr(valor, "Value") else float(valor)


def acompanhar_cota(fp, prop):
    """Põe o símbolo 2D no Z do piso do pavimento (CotaPiso) quando ela muda.

    A altura de montagem (Altura3D) não move o símbolo: só vale para o 3D.
    Não age enquanto o documento é aberto nem enquanto as propriedades são criadas.
    """
    if prop != "CotaPiso" or "Restore" in getattr(fp, "State", ()):
        return
    if getattr(fp.Proxy, "_criando", False) or not hasattr(fp, "CotaPiso"):
        return
    z = cota_de_desenho(_mm(fp.CotaPiso))
    posicao = fp.Placement
    if abs(posicao.Base.z - z) > 1e-6:
        posicao.Base = App.Vector(posicao.Base.x, posicao.Base.y, z)
        fp.Placement = posicao


def adicionar_cor_por_tensao(obj):
    """Propriedade que liga a cor automática (False deixa a cor da aba Vista por conta do usuário)."""
    if not hasattr(obj, "CorPorTensao"):
        obj.addProperty("App::PropertyBool", "CorPorTensao", "Símbolo 2D",
                        "Cor do símbolo pela tensão: 127 V azul, 220 V vermelho, 380 V roxo (115, 230, 254 e 440 V, a cor da faixa); "
                        "quadros, comandos, SPDA e aterramento, pela cor do tipo. "
                        "Desligue para escolher a cor na aba Vista")
        obj.CorPorTensao = True


def cor_e_a_padrao(vista):
    """Se a linha ainda está no preto padrão do FreeCAD (ninguém escolheu a cor)."""
    return max(vista.LineColor[:3]) <= 0.11


def pintar(vista, cor):
    """Pinta as linhas e os pontos, sem regravar a cor que já está lá."""
    for nome in ("LineColor", "PointColor"):
        if hasattr(vista, nome) and any(abs(a - b) > 0.005 for a, b in zip(getattr(vista, nome), cor)):
            setattr(vista, nome, cor)


def pintar_pela_tensao(obj, ao_abrir=False):
    """Pinta o símbolo com a cor da tensão ou, nos que não são carga, a do tipo.

    Ao abrir um arquivo, os que não são carga só mudam se ainda estão no preto padrão: antes de
    terem cor automática, o usuário podia tê-los pintado sem desligar ``CorPorTensao``.
    """
    vista = getattr(obj, "ViewObject", None)
    if vista is None or not getattr(obj, "CorPorTensao", False):
        return
    simbolo, tensao = str(getattr(obj, "Simbolo", "")), getattr(obj, "Tensao", "")
    cor = simbolos.cor_do_simbolo(simbolo, tensao)
    if cor is None:
        return
    if ao_abrir and simbolos.tensao_do_simbolo(simbolo, tensao) is None and not cor_e_a_padrao(vista):
        return
    pintar(vista, cor)


def acompanhar_tensao(obj, prop):
    """Repinta quando a tensão ou o símbolo mudam (não ao abrir o arquivo: veja onDocumentRestored)."""
    if prop in ("Tensao", "Simbolo", "CorPorTensao") and "Restore" not in getattr(obj, "State", ()):
        pintar_pela_tensao(obj)


def _trocar_nomes(obj, antigo):
    """Leva o rótulo e a descrição para os do símbolo novo, se ainda são os do antigo (não os do usuário)."""
    antes, depois = simbolos.CATALOGO[antigo], simbolos.CATALOGO[obj.Simbolo]
    if obj.Label.rstrip("0123456789") == antes["legenda"]:
        obj.Label = depois["legenda"]
    if getattr(obj, "Descricao", None) == antes["descricao"]:
        obj.Descricao = depois["descricao"]


def classificar_pela_altura(obj):
    """Troca o símbolo da tomada de parede por baixa, média ou alta conforme ``Altura3D``. Devolve se mudou."""
    antigo = str(getattr(obj, "Simbolo", ""))
    if not hasattr(obj, "Altura3D"):
        return False
    novo = simbolos.tomada_pela_altura(antigo, _mm(obj.Altura3D))
    if novo == antigo:
        return False
    obj.Simbolo = novo
    return True


def acompanhar_altura(obj, prop, anterior=None):
    """Mantém a tomada e a altura de acordo: a altura escolhe baixa, média ou alta, e a tomada
    escolhida à mão em ``Simbolo`` vai para a altura usual dela, se estava em outra faixa.

    Args:
        anterior: símbolo de antes da mudança de ``Simbolo``.
    """
    if "Restore" in getattr(obj, "State", ()):
        return
    if prop == "Altura3D":
        classificar_pela_altura(obj)
    elif prop == "Simbolo" and anterior in simbolos.CATALOGO and anterior != obj.Simbolo:
        tomada = simbolos.CATALOGO[obj.Simbolo]["categoria"] == simbolos.TOMADA
        if tomada and hasattr(obj, "Altura3D"):
            fora = simbolos.tomada_pela_altura(obj.Simbolo, _mm(obj.Altura3D)) != obj.Simbolo
            if fora or "tomada_piso" in (anterior, obj.Simbolo):
                obj.Altura3D = float(simbolos.CATALOGO[obj.Simbolo]["altura_mm"])
        _trocar_nomes(obj, anterior)


# --- tomada na mesma caixa de um interruptor ---------------------------------------------------------

def por_na_caixa(obj, interruptor, quantidade=1):
    """Liga a tomada à caixa do interruptor: ela passa a seguir a posição e a altura dele."""
    if not hasattr(obj, "NaCaixaDe"):
        obj.addProperty("App::PropertyLink", "NaCaixaDe", "Caixa combinada", "Interruptor que divide a caixa com a tomada")
        obj.addProperty("App::PropertyIntegerConstraint", "QtdTomadas", "Caixa combinada", "Quantidade de tomadas na caixa")
        obj.QtdTomadas = (1, 1, caixa_combinada.MAXIMO_TOMADAS, 1)
        obj.addProperty("App::PropertyPlacement", "PosicaoCaixa", "Caixa combinada", "Última posição da caixa")
        obj.setEditorMode("PosicaoCaixa", 2)
    obj.QtdTomadas = int(quantidade)
    obj.Placement = interruptor.Placement
    obj.PosicaoCaixa = interruptor.Placement
    obj.NaCaixaDe = interruptor


def _mesmo_lugar(a, b):
    return (max(abs(a.Base.x - b.Base.x), abs(a.Base.y - b.Base.y), abs(a.Base.z - b.Base.z)) < 1e-6
            and max(abs(p - q) for p, q in zip(a.Rotation.Q, b.Rotation.Q)) < 1e-9)


def acompanhar_caixa(obj):
    """Mantém a tomada na posição, na altura e no pavimento do interruptor da mesma caixa.

    Se só a tomada foi movida (Mover do Draft, Alinhar), a caixa inteira vai com ela.
    """
    caixa = caixa_de(obj)
    if caixa is None:
        return
    if not _mesmo_lugar(obj.Placement, obj.PosicaoCaixa) and _mesmo_lugar(caixa.Placement, obj.PosicaoCaixa):
        caixa.Placement = obj.Placement
        caixa.Proxy.execute(caixa)  # a sigla fica de pé se a caixa girou
        caixa.Placement = obj.Placement  # gravar a forma fora do recálculo leva o objeto para a origem
        caixa.purgeTouched()
    if _mm(obj.CotaPiso) != _mm(caixa.CotaPiso):
        obj.CotaPiso = _mm(caixa.CotaPiso)
    if not _mesmo_lugar(obj.Placement, caixa.Placement):
        obj.Placement = caixa.Placement
    if not _mesmo_lugar(obj.PosicaoCaixa, caixa.Placement):
        obj.PosicaoCaixa = caixa.Placement
    if _mm(obj.Altura3D) != _mm(caixa.Altura3D):
        obj.Altura3D = _mm(caixa.Altura3D)


def icone_do_simbolo(simbolo):
    from freecad.Circuits import ICON_PATH
    return os.path.join(ICON_PATH, "simbologia", f"{simbolo}.svg")


def _aresta(primitiva):
    tipo = primitiva[0]
    if tipo == "linha":
        _, x1, y1, x2, y2 = primitiva
        return Part.makeLine(App.Vector(x1, y1, 0), App.Vector(x2, y2, 0))
    centro = App.Vector(primitiva[1], primitiva[2], 0)
    eixo = App.Vector(0, 0, 1)
    if tipo == "circulo":
        return Part.makeCircle(primitiva[3], centro, eixo)
    return Part.makeCircle(primitiva[3], centro, eixo, primitiva[4], primitiva[5])


def forma_das_primitivas(primitivas, com_vertice=False, com_fundo=False):
    """Compound com as arestas das primitivas de ``core.simbolos``, no plano Z=0.

    Com ``com_vertice``, inclui um vértice no ponto de inserção (a caixa), onde o
    snap do Draft prende o eletroduto ao desenhar. Com ``com_fundo``, os traços ficam um pouco
    acima do piso, sobre o fundo branco dos contornos fechados (``core.simbolos.fundos``): o
    eletroduto passa por baixo do símbolo.
    """
    formas = [_aresta(p) for p in primitivas]
    if com_fundo:
        for forma in formas:
            forma.translate(App.Vector(0, 0, COTA_TEXTO))
        formas = [_face(fundo) for fundo in simbolos.fundos(primitivas)] + formas
    if com_vertice:
        formas.append(Part.Vertex(App.Vector(0, 0, 0)))
    return Part.makeCompound(formas)


COTA_FUNDO, COTA_TEXTO = 1.0, 2.0  # mm acima do piso: o fundo branco encobre o eletroduto, e os traços ficam sobre ele
COR_DO_FUNDO = (1.0, 1.0, 1.0)


def _face(fundo):
    """Face branca de um contorno de ``core.simbolos.fundos``, acima da linha do eletroduto."""
    if fundo[0] == "circulo":
        fio = Part.Wire(_aresta(fundo))
    else:
        fio = Part.makePolygon([App.Vector(x, y, 0) for x, y in fundo[1] + fundo[1][:1]])
    face = Part.Face(fio)
    face.translate(App.Vector(0, 0, COTA_FUNDO))
    return face


def angulo_na_planta(obj):
    """Rotação do símbolo na planta [graus]."""
    eixo = obj.Placement.Rotation.multVec(App.Vector(1, 0, 0))
    return math.degrees(math.atan2(eixo.y, eixo.x))


def forma_da_luz(obj, tamanho):
    """Luminária (``core.simbolos.geometria_luz``) com os dados do ponto dentro do círculo, sobre um
    fundo branco: o eletroduto chega ao centro da caixa e passaria por cima do texto."""
    circulo, *linhas = simbolos.geometria_luz(
        tamanho * simbolos.ampliacao(obj.Simbolo), simbolos.texto_da_potencia(obj.Potencia), obj.Circuito,
        getattr(obj, "Comando", ""), angulo_na_planta(obj), obj.Simbolo)
    disco = _face(circulo)
    tracos = [_aresta(linha) for linha in linhas]
    for traco in tracos:
        traco.translate(App.Vector(0, 0, COTA_TEXTO))
    return Part.makeCompound([disco] + tracos + [Part.Vertex(App.Vector(0, 0, 0))])


def pintar_fundo(obj):
    """Fundo branco e vértices discretos nos símbolos, que encobrem a linha do eletroduto."""
    vista = getattr(obj, "ViewObject", None)
    if vista is None:
        return
    if any(abs(a - b) > 0.005 for a, b in zip(vista.ShapeColor, COR_DO_FUNDO)):
        vista.ShapeColor = COR_DO_FUNDO
    materiais = list(getattr(vista, "ShapeAppearance", ()) or ())
    if any(tuple(m.EmissiveColor[:3]) != COR_DO_FUNDO for m in materiais):
        for material in materiais:
            material.EmissiveColor = COR_DO_FUNDO  # luz própria: a iluminação da vista deixa o branco cinza
        vista.ShapeAppearance = materiais
    if vista.PointSize != 1:
        vista.PointSize = 1


def forma_do_simbolo(simbolo, tamanho, com_vertice=False):
    """Compound com as arestas do símbolo do catálogo (veja ``forma_das_primitivas``)."""
    return forma_das_primitivas(simbolos.geometria(simbolo, tamanho), com_vertice, com_fundo=com_vertice)


class PontoEletrico:
    """Ponto elétrico na planta 2D: tomada, ponto de energia ou iluminação."""

    Type = "Ponto"

    def __init__(self, obj, simbolo="tomada_baixa"):
        obj.Proxy = self
        self._add_properties(obj, simbolo)
        self._criando = False

    def _add_properties(self, obj, simbolo="tomada_baixa"):
        self._criando = True  # criar propriedades não move o símbolo (veja acompanhar_cota)
        dados = simbolos.CATALOGO[simbolo]

        def nova(tipo, nome, grupo, dica):
            """Cria a propriedade se faltar. Devolve True quando foi criada agora."""
            if hasattr(obj, nome):
                return False
            obj.addProperty(tipo, nome, grupo, dica)
            return True

        # --- Elétrica ---
        if nova("App::PropertyEnumeration", "Simbolo", "Elétrica", "Símbolo desenhado na planta"):
            obj.Simbolo = list(simbolos.CATALOGO)
            obj.Simbolo = simbolo
        if nova("App::PropertyString", "Descricao", "Elétrica", "Descrição do ponto (vai para o quadro de cargas)"):
            obj.Descricao = dados["descricao"]
        if nova("App::PropertyFloat", "Potencia", "Elétrica", "Potência aparente do ponto, em VA"):
            obj.Potencia = float(dados["potencia_va"])
        if nova("App::PropertyFloat", "FatorPotencia", "Elétrica", "Fator de potência (0 a 1)"):
            obj.FatorPotencia = float(dados["fator_potencia"])
        if nova("App::PropertyEnumeration", "Tensao", "Elétrica", "Tensão entre os condutores do ponto"):
            obj.Tensao = TENSOES
            obj.Tensao = f"{dados['tensao']}V"
        if nova("App::PropertyEnumeration", "Ligacao", "Elétrica", "F+N: fase e neutro; F+F: duas fases; 3F: trifásico"):
            obj.Ligacao = list(simbolos.LIGACOES)
            obj.Ligacao = dados["ligacao"]
        if nova("App::PropertyString", "Circuito", "Elétrica", "Número do circuito no quadro"):
            obj.Circuito = "" if dados["categoria"] == simbolos.QUADRO else "1"
        if nova("App::PropertyString", "Quadro", "Elétrica", "Quadro que alimenta o ponto (vazio: qualquer quadro)"):
            obj.Quadro = ""
        if dados["categoria"] not in simbolos.SEM_CARGA and nova("App::PropertyEnumeration", "DR", "Elétrica", DICA_DR):
            obj.DR = list(OPCOES_DR)
            obj.DR = OPCOES_DR[0]
        if nova("App::PropertyString", "Ambiente", "Elétrica", "Retângulo do luminotécnico que criou o ponto"):
            obj.Ambiente = ""
        if nova("App::PropertyString", "Comando", "Elétrica", "Letra do interruptor que comanda o ponto (iluminação)"):
            obj.Comando = ""  # preenchido pelo comando Ligar interruptor

        if dados["categoria"] == simbolos.QUADRO and nova(
            "App::PropertyString", "Planilha", "Elétrica", "Nome da planilha com os dados deste quadro"
        ):
            obj.Planilha = ""
        if "medidores" in dados and nova("App::PropertyInteger", "Medidores", "Elétrica", "Quantidade de medidores"):
            obj.Medidores = dados["medidores"]

        # --- Símbolo 2D ---
        if nova("App::PropertyDistance", "Tamanho", "Símbolo 2D", "Tamanho do símbolo na planta"):
            obj.Tamanho = TAMANHO_PADRAO
        if nova("App::PropertyFloat", "Escala", "Símbolo 2D", "Multiplica o tamanho do símbolo (2 = dobro)"):
            obj.Escala = 1.0

        adicionar_cor_por_tensao(obj)

        # --- Snap especial do Draft: o eletroduto prende no ponto da caixa ---
        if not hasattr(obj, "SnapPoints"):
            obj.addProperty("App::PropertyVectorList", "SnapPoints", "Símbolo 2D",
                            "Ponto de ligação dos eletrodutos (a caixa), oferecido pelo snap especial")
            obj.SnapPoints = [App.Vector(0, 0, 0)]
            obj.setEditorMode("SnapPoints", 2)

        # --- Geração 3D ---
        largura, profundidade, altura = dados["caixa_mm"]
        if nova("App::PropertyDistance", "Altura3D", "Caixa 3D", "Altura de montagem em relação ao piso; na tomada, escolhe baixa, média ou alta"):
            obj.Altura3D = float(dados["altura_mm"])
        if nova("App::PropertyDistance", "CaixaLargura", "Caixa 3D", "Largura da caixa (eixo X)"):
            obj.CaixaLargura = largura
        if nova("App::PropertyDistance", "CaixaProfundidade", "Caixa 3D", "Profundidade da caixa (eixo Y)"):
            obj.CaixaProfundidade = profundidade
        if nova("App::PropertyDistance", "CaixaAltura", "Caixa 3D", "Altura da caixa (eixo Z)"):
            obj.CaixaAltura = altura
        if nova("App::PropertyDistance", "CotaPiso", "Caixa 3D",
                "Cota do piso do pavimento, preenchida pela bancada. O símbolo 2D fica nela; a caixa 3D, em CotaPiso + Altura3D"):
            obj.CotaPiso = 0.0
            obj.setEditorMode("CotaPiso", 1)  # só leitura no painel
        self._criando = False

    def onBeforeChange(self, obj, prop):
        if prop == "Simbolo":
            self._simbolo_anterior = str(getattr(obj, "Simbolo", ""))

    def onChanged(self, obj, prop):
        """Mantém o símbolo 2D na cota do piso do pavimento, na cor da tensão e na faixa da altura."""
        acompanhar_cota(obj, prop)
        if not getattr(self, "_criando", False):
            acompanhar_tensao(obj, prop)
            acompanhar_altura(obj, prop, getattr(self, "_simbolo_anterior", None))
            if prop == "NaCaixaDe":  # na caixa combinada, a altura é a do interruptor
                obj.setEditorMode("Altura3D", 1 if caixa_de(obj) is not None else 0)
            if prop in ("QtdTomadas", "Tamanho", "Escala") and caixa_de(obj) is not None \
                    and "Restore" not in getattr(obj, "State", ()):
                obj.NaCaixaDe.touch()  # o interruptor é desenhado na frente das tomadas
                from freecad.Circuits.objects.switch import ajustar_largura  # aqui, porque ele usa este módulo
                ajustar_largura(obj.NaCaixaDe)

    def execute(self, obj):
        """Gera o símbolo 2D, no plano do próprio objeto."""
        acompanhar_caixa(obj)
        tamanho = tamanho_do_ponto(obj)
        if tamanho <= 0:
            return
        if obj.Simbolo in simbolos.LUZES:
            obj.Shape = forma_da_luz(obj, tamanho)
        elif tomadas_do_ponto(obj) > 1:
            obj.Shape = forma_das_primitivas(
                caixa_combinada.geometria_tomadas(obj.Simbolo, tamanho, tomadas_do_ponto(obj)), com_vertice=True, com_fundo=True)
        else:
            obj.Shape = forma_do_simbolo(obj.Simbolo, tamanho, com_vertice=True)

    def onDocumentRestored(self, obj):
        """Acrescenta propriedades criadas em versões mais novas da bancada."""
        self._add_properties(obj, getattr(obj, "Simbolo", "tomada_baixa"))
        pintar_fundo(obj)
        pintar_pela_tensao(obj, ao_abrir=True)  # projetos de antes da cor automática

    def dumps(self):
        return {"Type": self.Type}

    def loads(self, state):
        if state:
            self.Type = state.get("Type", "Ponto")


class ViewProviderPontoEletrico:
    """Provedor visual do PontoEletrico: o ícone acompanha o símbolo."""

    def __init__(self, vobj):
        vobj.Proxy = self

    def getIcon(self):
        return icone_do_simbolo(getattr(getattr(self, "Object", None), "Simbolo", "tomada_baixa"))

    def attach(self, vobj):
        self.ViewObject = vobj
        self.Object = vobj.Object

    def updateData(self, fp, prop):
        if prop == "Simbolo" and hasattr(fp.ViewObject, "signalChangeIcon"):
            fp.ViewObject.signalChangeIcon()  # a tomada muda de baixa para alta: o ícone da árvore acompanha

    def onDelete(self, vobj, subelementos):
        """Apagada a tomada, o interruptor da mesma caixa volta ao desenho sozinho."""
        caixa = caixa_de(vobj.Object)
        if caixa is not None:
            caixa.touch()
        return True

    def onChanged(self, vp, prop):
        pass

    def getDefaultDisplayMode(self):
        return "Flat Lines"

    def dumps(self):
        return None

    def loads(self, state):
        return None


def create_ponto(simbolo, placement=None):
    """Cria um PontoEletrico no documento ativo.

    Args:
        simbolo: chave de ``core.simbolos.CATALOGO``.
        placement: App.Placement opcional.
    Returns:
        O objeto criado, ou None se não houver documento ativo.
    """
    doc = App.activeDocument()
    if not doc:
        return None

    obj = doc.addObject("Part::FeaturePython", "Ponto")
    PontoEletrico(obj, simbolo)
    obj.Label = simbolos.CATALOGO[simbolo]["legenda"]
    obj.Escala = escala_padrao()
    if GUI_AVAILABLE:
        ViewProviderPontoEletrico(obj.ViewObject)
        pintar_pela_tensao(obj)
        pintar_fundo(obj)
    if placement:
        obj.Placement = placement

    doc.recompute()
    return obj

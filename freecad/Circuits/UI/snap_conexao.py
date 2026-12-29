"""Snap especial de ligação: o eletroduto prende no ponto da caixa dos símbolos e na borda das eletrocalhas.

Como o conector de um dispositivo no Revit: ao desenhar uma linha do Draft (eletroduto,
eletrocalha) com o cursor perto do ponto de ligação de uma tomada, luminária, interruptor,
quadro ou caixa de passagem (o raio de snap do Draft, ``snapRange``, em pixels: não basta
estar sobre o símbolo), o ponto vai direto para a caixa do símbolo (``SnapPoints``, o ponto de
inserção), com o marcador do snap especial, em vez do ponto mais próximo da linha do
desenho, que o snap "Próximo" do Draft escolheria. Sobre uma eletrocalha ou leito (a linha
de centro ou o contorno em linha dupla) e à mesma distância da borda, o ponto vai para ela,
na perpendicular (``core.bandejas.ponto_na_borda``): onde a ponta do eletroduto vira uma
saída de eletrocalha.

O Draft já oferece os ``SnapPoints`` no snap especial, mas como mais um candidato, e o
mais perto do cursor ganha. Este módulo envolve o ``snapToObject`` do snapper (conferido
no FreeCAD 1.0.2) e dá prioridade ao ponto de ligação. Qualquer erro cai no snap normal.

O botão **Snap nos componentes** (``SnapComponentes``, barra Snap) liga e desliga, e grava a
preferência booleana ``SnapConexao`` em ``BaseApp/Preferences/Mod/Circuits``. Desligado, valem só
os snaps comuns do Draft (extremidade, próximo...), sem o snap especial nos símbolos.
"""
import math

import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.core import bandejas as regras_bandejas
from freecad.Circuits.services import bandejas

PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"
PREFERENCIA = "SnapConexao"
TIPOS = ("Ponto", "Switch", "Outlet", "Lighting")

_instalado = None


def ligado():
    try:
        return App.ParamGet(PREFERENCIAS).GetBool(PREFERENCIA, True)
    except Exception:
        return True


def ligar(valor):
    """Liga ou desliga o snap nos componentes; vale na hora, mesmo no meio de uma linha."""
    App.ParamGet(PREFERENCIAS).SetBool(PREFERENCIA, bool(valor))


def pontos_de_ligacao(obj):
    """Pontos de ligação do símbolo, em coordenadas globais; [] se não é um símbolo da bancada."""
    tipo = getattr(getattr(obj, "Proxy", None), "Type", "")
    if tipo in TIPOS:
        locais = list(getattr(obj, "SnapPoints", [])) or [App.Vector(0, 0, 0)]
        return [obj.Placement.multVec(p) for p in locais]
    if getattr(obj, "tipo", "") == "tomada":  # tomada TUG antiga, em Sketch
        return [obj.Placement.Base]
    return []


def mais_perto(pontos, alvo):
    return min(pontos, key=lambda p: math.hypot(p.x - alvo.x, p.y - alvo.y))


def ponto_na_eletrocalha(obj, cursor, raio=math.inf):
    """Ponto da borda da eletrocalha sob o cursor, a até ``raio`` [mm] dele, ou None se o objeto não é
    eletrocalha nem o contorno dela. No contorno (um objeto por pavimento), vale a eletrocalha mais perto."""
    if bandejas.eh_bandeja(obj):
        candidatas = [obj]
    elif hasattr(obj, "contorno_bandejas_de"):
        candidatas = bandejas.listar(obj.Document)
    else:
        return None
    caminhos = []
    for bandeja in candidatas:
        try:
            caminhos.append(dict(bandejas._caminho(bandeja), objeto=bandeja))
        except Exception:
            continue
    # sobre a própria linha da eletrocalha, sempre ela; sobre o contorno, só perto de uma
    folga = math.inf if bandejas.eh_bandeja(obj) else regras_bandejas.FOLGA_SNAP_MM
    achado = regras_bandejas.bandeja_sob_o_cursor(caminhos, (cursor.x, cursor.y), folga=folga)
    if achado is None:
        return None
    caminho, (x, y) = achado
    if math.hypot(x - cursor.x, y - cursor.y) > raio:
        return None
    objeto = caminho["objeto"]
    z = objeto.Placement.multVec(objeto.Points[0]).z if objeto.Points else cursor.z
    return App.Vector(x, y, z)


def ponto_de_ligacao(obj, cursor, raio=math.inf):
    """Onde a linha prende, a até ``raio`` [mm] do cursor: a caixa do símbolo ou a borda da eletrocalha."""
    pontos = pontos_de_ligacao(obj)
    if pontos:
        ponto = mais_perto(pontos, cursor)
        return ponto if math.hypot(ponto.x - cursor.x, ponto.y - cursor.y) <= raio else None
    return ponto_na_eletrocalha(obj, cursor, raio)


def _cursor(snapper):
    info = snapper.snapInfo
    return App.Vector(info["x"], info["y"], info["z"])


def _objeto_sob_o_cursor(snapper):
    info = snapper.snapInfo or {}
    pai = info.get("ParentObject")
    if pai is not None:
        return pai.getSubObject(info.get("SubName", ""), retType=1)
    return App.ActiveDocument.getObject(info.get("Object", "")) if App.ActiveDocument else None


def _prender(snapper, ponto, lastpoint, constrain):
    """Faz o que o snapper faz com o ponto vencedor (marcador, linha de rastro, cursor)."""
    alvo = snapper.toWP(ponto)
    if snapper.tracker and not snapper.selectMode:
        snapper.tracker.setCoords(alvo)
        snapper.tracker.setMarker(snapper.mk["special"])
        snapper.tracker.on()
    fp = snapper.cstr(lastpoint, constrain, alvo)
    if snapper.trackLine and lastpoint:
        snapper.trackLine.p2(fp)
        snapper.trackLine.setColor()
        snapper.trackLine.on()
    snapper.setCursor("special")
    if lastpoint:
        snapper.setArchDims(lastpoint, fp)
    snapper.spoint = fp
    snapper.running = False
    return fp


def instalar(snapper=None):
    """Envolve o ``snapToObject`` do snapper do Draft (uma vez por sessão). Devolve True se instalou."""
    global _instalado
    snapper = snapper or getattr(Gui, "Snapper", None)
    if snapper is None or _instalado is snapper or not hasattr(snapper, "snapToObject"):
        return False
    original = snapper.snapToObject

    def snap_to_object(lastpoint, active, constrain, eline, point):
        if active and ligado():
            try:
                obj = _objeto_sob_o_cursor(snapper)
                ponto = ponto_de_ligacao(obj, _cursor(snapper), snapper.radius) if obj is not None else None
                if ponto is not None:
                    snapper.lastSnappedObject = obj
                    return _prender(snapper, ponto, lastpoint, constrain)
            except Exception as erro:
                App.Console.PrintLog(f"Circuits: snap de ligação ignorado: {erro}\n")
        return original(lastpoint, active, constrain, eline, point)

    snapper.snapToObject = snap_to_object

    especiais = getattr(snapper, "snapToSpecials", None)
    if especiais is not None:
        def snap_to_specials(obj, *args, **kwargs):
            """O snap especial do Draft não oferece o ponto da caixa dos símbolos: perto dele, já prendeu
            em ``snap_to_object``; longe, ou com o botão desligado, não é para puxar."""
            if pontos_de_ligacao(obj):
                return []
            return especiais(obj, *args, **kwargs)

        snapper.snapToSpecials = snap_to_specials
    _instalado = snapper
    return True

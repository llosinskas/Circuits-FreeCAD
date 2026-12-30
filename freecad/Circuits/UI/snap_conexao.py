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

O Draft só olha o objeto mais perto da câmera: vista de cima, a parede (ou a caixa 3D) por cima da
tomada ficava com o snap. Aqui vale o símbolo ou a eletrocalha que estiver sob o cursor, mesmo encoberto.

O Draft já oferece os ``SnapPoints`` no snap especial, mas como mais um candidato, e o
mais perto do cursor ganha. Este módulo envolve o ``snapToObject`` do snapper (conferido
no FreeCAD 1.0.2) e dá prioridade ao ponto de ligação. Qualquer erro cai no snap normal.

O botão **Snap nos componentes** (``SnapComponentes``, barra Snap) liga e desliga, e grava a
preferência booleana ``SnapConexao`` em ``BaseApp/Preferences/Mod/Circuits``. Desligado, valem só
os snaps comuns do Draft (extremidade, próximo...), sem o snap especial nos símbolos. O **Controle do
snap** (``ControleSnap``, ``UI/dialogs/snap_dialog.py``) escolhe também o raio (o ``snapRange`` do Draft,
que vale para a inserção de símbolos), símbolos e eletrocalhas em separado (``SnapSimbolos`` e
``SnapEletrocalhas``) e os snaps do Draft. O cadeado da barra desliga tudo.

Com o snap Próximo desligado, o Draft prende no ponto mais perto do objeto sob o cursor a qualquer
distância; aqui o ponto livre entra como candidato na distância do raio, e nada prende além dele.
"""
import math

import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.core import bandejas as regras_bandejas
from freecad.Circuits.services import bandejas

PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"
PREFERENCIA = "SnapConexao"
SIMBOLOS, ELETROCALHAS = "SnapSimbolos", "SnapEletrocalhas"
PREFERENCIAS_DRAFT = "User parameter:BaseApp/Preferences/Mod/Draft"
RAIO_PADRAO, RAIO_MAXIMO = 8, 40  # pixels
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


def tipos_ligados():
    """(símbolos, eletrocalhas): em que componentes a linha prende."""
    if not ligado():
        return False, False
    try:
        preferencias = App.ParamGet(PREFERENCIAS)
        return preferencias.GetBool(SIMBOLOS, True), preferencias.GetBool(ELETROCALHAS, True)
    except Exception:
        return True, True


def ligar_tipos(simbolos, eletrocalhas):
    """Escolhe os componentes; sem nenhum, desliga o botão, que ao ser religado volta com os dois."""
    algum = bool(simbolos or eletrocalhas)
    preferencias = App.ParamGet(PREFERENCIAS)
    preferencias.SetBool(SIMBOLOS, bool(simbolos) or not algum)
    preferencias.SetBool(ELETROCALHAS, bool(eletrocalhas) or not algum)
    ligar(algum)
    acertar_botao("SnapComponentes", algum)


def raio_px():
    """Raio de snap em pixels: o do Draft, também na inserção de símbolos."""
    return App.ParamGet(PREFERENCIAS_DRAFT).GetInt("snapRange", RAIO_PADRAO)


def mudar_raio(pixels):
    App.ParamGet(PREFERENCIAS_DRAFT).SetInt("snapRange", max(1, min(RAIO_MAXIMO, int(pixels))))


def acertar_botao(comando, valor):
    """O estado do botão da barra acompanha a escolha, sem disparar o comando."""
    registrado = Gui.Command.get(comando)
    for acao in (registrado.getAction() if registrado else ()):
        acao.blockSignals(True)
        acao.setChecked(bool(valor))
        acao.blockSignals(False)


def ligar_draft(escolhas, snapper=None):
    """Liga e desliga snaps do Draft ({'Endpoint': True, ...}), como os botões da barra Snap."""
    snapper = snapper or Gui.Snapper
    for nome, valor in escolhas.items():
        if valor and nome not in snapper.active_snaps:
            snapper.active_snaps.append(nome)
        elif not valor and nome in snapper.active_snaps:
            snapper.active_snaps.remove(nome)
        acertar_botao(f"Draft_Snap_{nome}", valor)
    snapper.save_snap_state()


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


def ponto_de_ligacao(obj, cursor, raio=math.inf, simbolos=True, eletrocalhas=True):
    """Onde a linha prende, a até ``raio`` [mm] do cursor: a caixa do símbolo ou a borda da eletrocalha."""
    pontos = pontos_de_ligacao(obj)
    if pontos:
        if not simbolos:
            return None
        ponto = mais_perto(pontos, cursor)
        return ponto if math.hypot(ponto.x - cursor.x, ponto.y - cursor.y) <= raio else None
    return ponto_na_eletrocalha(obj, cursor, raio) if eletrocalhas else None


def _lugar(info):
    return App.Vector(info["x"], info["y"], info["z"])


def _cursor(snapper):
    return _lugar(snapper.snapInfo)


def _objeto(info):
    pai = info.get("ParentObject")
    if pai is not None:
        return pai.getSubObject(info.get("SubName", ""), retType=1)
    return App.ActiveDocument.getObject(info.get("Object", "")) if App.ActiveDocument else None


def _objeto_sob_o_cursor(snapper):
    return _objeto(snapper.snapInfo or {})


def _vista():
    from draftutils import gui_utils
    return gui_utils.get_3d_view()


def _perto_na_tela(pontos, tela):
    """(distância na tela [px], ponto) do ponto de ligação mais perto do cursor."""
    vista, achados = _vista(), []
    for ponto in pontos:
        x, y = vista.getPointOnViewport(ponto)
        achados.append((math.hypot(x - tela[0], y - tela[1]), len(achados), ponto))
    distancia, _ordem, ponto = min(achados)
    return distancia, ponto


def _ligacao_sob_o_cursor(snapper, tela, simbolos, eletrocalhas):
    """(objeto, ponto) em que a linha prende, ou None.

    O Draft só olha o primeiro objeto, o mais perto da câmera; aqui, se ele não prende, valem os outros sob o
    cursor. O ponto que o FreeCAD dá em cada um é de um traço do símbolo, até na outra ponta dele: por isso a
    distância à caixa é medida na tela.

    Args:
        tela: pixel do cursor na vista, ou None (sem ele, só o primeiro objeto, pelo ponto dele).
    """
    def prende(obj, info):
        """(ordem, distância, ponto) ou None."""
        ligacoes = pontos_de_ligacao(obj)
        if not ligacoes or tela is None:
            ponto = ponto_de_ligacao(obj, _lugar(info), snapper.radius, simbolos, eletrocalhas)
            return None if ponto is None else (1, 0.0, ponto)
        distancia, ponto = _perto_na_tela(ligacoes, tela)
        return (0, distancia, ponto) if simbolos and distancia <= raio_px() else None

    info = snapper.snapInfo or {}
    primeiro = _objeto(info)
    achado = prende(primeiro, info) if primeiro is not None else None
    if achado is not None or tela is None:
        return (primeiro, achado[2]) if achado is not None else None
    vistos, achados = {primeiro.Name} if primeiro is not None else set(), []
    for info in _vista().getObjectsInfo(tela) or ():
        obj = _objeto(info)
        if obj is None or obj.Name in vistos:
            continue
        vistos.add(obj.Name)
        achado = prende(obj, info)
        if achado is not None:
            achados.append((*achado[:2], len(achados), obj, achado[2]))
    return min(achados)[3:] if achados else None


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
    tela = []  # [pixel do cursor] durante o snap
    livre = []  # [(cursor, ponto livre)] durante o snap do Draft, com o Próximo desligado

    def snap_to_object(lastpoint, active, constrain, eline, point):
        cadeado = "Lock" in getattr(snapper, "active_snaps", ("Lock",))
        simbolos, eletrocalhas = tipos_ligados() if active and cadeado else (False, False)
        if simbolos or eletrocalhas:
            try:
                achado = _ligacao_sob_o_cursor(snapper, tela[-1] if tela else None, simbolos, eletrocalhas)
                if achado is not None:
                    snapper.lastSnappedObject, ponto = achado
                    return _prender(snapper, ponto, lastpoint, constrain)
            except Exception as erro:
                App.Console.PrintLog(f"Circuits: snap de ligação ignorado: {erro}\n")
        if not active or not cadeado or point is None or snapper.isEnabled("Near"):
            return original(lastpoint, active, constrain, eline, point)
        livre.append((_cursor(snapper), point))
        try:
            preso = original(lastpoint, active, constrain, eline, point)
        finally:
            livre.clear()
        if preso == point and snapper.tracker:
            snapper.tracker.off()  # ponto livre: sem marcador
        return preso

    snapper.snapToObject = snap_to_object

    procurar = getattr(snapper, "snap", None)
    if procurar is not None:
        def snap(screenpos, *args, **kwargs):
            tela.append(tuple(screenpos.getValue() if hasattr(screenpos, "getValue") else screenpos))
            try:
                return procurar(screenpos, *args, **kwargs)
            finally:
                tela.pop()

        snapper.snap = snap

    especiais = getattr(snapper, "snapToSpecials", None)
    if especiais is not None:
        def snap_to_specials(obj, *args, **kwargs):
            """O snap especial do Draft não oferece o ponto da caixa dos símbolos: perto dele, já prendeu
            em ``snap_to_object``; longe, ou com o botão desligado, não é para puxar."""
            pontos = [] if pontos_de_ligacao(obj) else list(especiais(obj, *args, **kwargs))
            for cursor, ponto in livre:
                pontos.append([App.Vector(cursor.x, cursor.y, cursor.z + snapper.radius), "passive", ponto])
            return pontos

        snapper.snapToSpecials = snap_to_specials
    _instalado = snapper
    return True

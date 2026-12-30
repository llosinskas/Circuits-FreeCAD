"""Teste de regressão com o FreeCAD real (sem janela).

Executa os comandos da bancada num documento novo e grava um retrato JSON de
tudo o que foi criado. Dois retratos (antes/depois de uma mudança) podem ser
comparados com ``diff`` para provar que o comportamento não mudou.

Uso (Git Bash, a partir da raiz do repositório)::

    QT_QPA_PLATFORM=offscreen CIRCUITS_SMOKE_OUT=/tmp/retrato.json \
      "/c/Program Files/FreeCAD 1.1/bin/freecad.exe" \
      --user-cfg /tmp/u.cfg --system-cfg /tmp/s.cfg tests/gui/smoke_gui.py

Encerra o FreeCAD ao terminar. Não salva nada na bancada nem na biblioteca.
"""
import importlib
import json
import os
import re
import tempfile
import traceback

import FreeCAD as App
import FreeCADGui as Gui

try:
    from PySide6 import QtWidgets
except ImportError:
    from PySide2 import QtWidgets

OUT = os.environ.get("CIRCUITS_SMOKE_OUT") or os.path.join(tempfile.gettempdir(), "circuits_smoke.json")
WORKBENCH = "CircuitsWorkbench"
result = {"errors": [], "steps": {}}

# Sem janela ninguém responde a perguntas: a de instalar bibliotecas (reportlab) fica desligada
# (só vale para o --user-cfg temporário) e qualquer diálogo modal que sobrar é fechado e anotado.
App.ParamGet("User parameter:BaseApp/Preferences/Mod/Circuits").SetBool("NaoPerguntarDependencias", True)
result["dialogos_fechados"] = []


def _fechar_dialogos():
    janela = QtWidgets.QApplication.activeModalWidget()
    if janela is not None:
        result["dialogos_fechados"].append(janela.windowTitle())
        janela.close()


try:
    from PySide6 import QtCore
except ImportError:
    from PySide2 import QtCore
_vigia = QtCore.QTimer()
_vigia.timeout.connect(_fechar_dialogos)
_vigia.start(2000)

QET_SAMPLE = """<project><diagram>
<conductor num="W1" element1_name="Bobina" element2_name="Rele" element1_label="K1" element2_label="K2"
  terminalname1="A1" terminalname2="A2" conductor_color="azul" conductor_section="1.5"/>
<conductor num="W2" element1_name="Bobina" element2_name="Rele" element1_label="K3" element1_linked="K9"
  element2_label="K4" element2_linked="" terminalname1="13" terminalname2="14" conductor_color="preto" conductor_section="2.5"/>
<conductor num="W3" element1_name="Going arrow" element2_name="Rele" element2_label="K5" terminalname2="11"
  conductor_color="vermelho" conductor_section="4"/>
<conductor num="W3" element1_name="Rele" element2_name="Coming arrow" element1_label="K6" terminalname1="12"
  conductor_color="vermelho" conductor_section="4"/>
</diagram></project>"""

DADOS_QUADRO = {
    "indentificacao": "QD01", "bitola_entrada": "16", "origem": "QGBT", "curto_circuito": "5",
    "descricao": "Quadro teste", "tensao": "220", "n_fases": "3", "terra": True, "neutro": True,
    "curva_disjuntor": "C", "corrente_nominal_disjuntor": "40", "corrente_cc_disjuntor": "6",
    "pot_quadro": "10", "demanda": "8", "material": "Aco", "dps": True, "classe_DPS": "II",
    "tensao_DPS": "275", "corrente_DPS": "20",
}
DADOS_CIRCUITO = {
    "N_circuito": "1", "Destino": "Tomadas", "Potencia": "1500", "Tensao": "220", "Corrente": "8.5",
    "Cabo": "2.5", "Disjuntor": "16", "Curva": "C", "Fase_R": "True", "Fase_S": "False",
    "Fase_T": "False", "Neutro": "True", "Terra": "True", "DR": "True", "Corrente_DR": "30mA",
}
IGNORED_PROPS = {
    "Shape", "Label", "Label2", "Proxy", "ExpressionEngine", "Visibility", "Geometry", "Constraints",
    "ExternalGeo", "cells", "column_widths", "row_heights", "AddSubShape", "SuppressedShape",
    "Support", "AttachmentSupport",
}


def locate(*candidates):
    """Devolve o primeiro atributo encontrado entre 'modulo:atributo'."""
    for candidate in candidates:
        module_name, attr = candidate.split(":")
        try:
            return getattr(importlib.import_module(module_name), attr)
        except (ImportError, AttributeError):
            continue
    raise LookupError(candidates)


def clean(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, (int, str, bool)) or value is None:
        return value
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if hasattr(value, "UserString"):
        return value.UserString
    return re.sub(r" at (0x)?[0-9A-Fa-f]{8,}", "", str(value))  # endereços de memória mudam a cada execução


def snapshot(doc):
    data = []
    for obj in sorted(doc.Objects, key=lambda o: o.Name):
        item = {"name": obj.Name, "label": obj.Label, "type": obj.TypeId}
        props = {}
        for prop in obj.PropertiesList:
            if prop in IGNORED_PROPS:
                continue
            try:
                props[prop] = clean(getattr(obj, prop))
            except Exception as exc:  # propriedade ilegível também é informação
                props[prop] = "<erro %s>" % type(exc).__name__
        item["props"] = props
        proxy = getattr(obj, "Proxy", None)
        if proxy is not None:
            item["proxy"] = "%s.%s" % (type(proxy).__module__, type(proxy).__name__)
        if hasattr(obj, "Group"):
            item["group"] = [o.Name for o in obj.Group]
        if hasattr(obj, "Geometry"):
            item["geometry"] = [str(g) for g in obj.Geometry]
        shape = getattr(obj, "Shape", None)
        if shape is not None and not shape.isNull():
            item["shape"] = {
                "type": shape.ShapeType, "edges": len(shape.Edges), "length": round(shape.Length, 3),
                "volume": round(shape.Volume, 3), "bbox": str(shape.BoundBox),
            }
        view = getattr(obj, "ViewObject", None)
        if view is not None and hasattr(view, "ShapeColor"):
            item["color"] = clean(tuple(round(c, 4) for c in view.ShapeColor))
        if obj.TypeId == "Spreadsheet::Sheet":
            item["cells"] = {c: clean(obj.getContents(c)) for c in sorted(obj.getUsedCells())}
        data.append(item)
    return data


def run(name):
    """Executa um comando registrado no FreeCAD e anota os passos que ele deixou no Desfazer."""
    doc = App.ActiveDocument
    before = doc.UndoCount if doc is not None else 0
    Gui.runCommand(name, 0)
    Gui.updateGui()
    if doc is not None and doc is App.ActiveDocument:
        added = doc.UndoCount - before
        result["steps"].setdefault("desfazer", []).append([name, added, list(doc.UndoNames[:max(added, 0)])])


def stop_insertion_mode():
    mode_cls = locate("freecad.Circuits.UI.dialogs.ComponentInserter:ComponentInsertionMode")
    active = mode_cls._active_instance
    if active is not None:
        active.stop()


def scenario(doc):
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetBool("DuplicateLabels", True)

    # Diálogos substituídos: o teste não pode ficar parado esperando clique.
    criar = locate("freecad.Circuits.UI.dialogs.quadro_dialogs:CriarQuadro",
                   "freecad.Circuits.commands.gerar_unifilar:CriarQuadro")
    criar.exec_ = lambda self: 1
    criar.get_dados = lambda self: dict(DADOS_QUADRO)
    add = locate("freecad.Circuits.UI.dialogs.quadro_dialogs:Add_circuito",
                 "freecad.Circuits.commands.gerar_unifilar:Add_circuito")
    add.exec_ = lambda self: 1
    reservas = locate("freecad.Circuits.UI.dialogs.reservas_dialog:ReservasDialog")
    reservas.exec_ = lambda self: 1  # o número sugerido (NBR 5410)
    add.get_dados = lambda self: dict(DADOS_CIRCUITO)
    projeto = locate("freecad.Circuits.UI.dialogs.novo_projeto_dialog:NovoProjetoDialog")
    projeto.exec_ = lambda self: 1  # padrões: casa térrea, só o Térreo

    qet_path = os.path.join(tempfile.gettempdir(), "circuits_smoke_sample.qet")
    with open(qet_path, "w", encoding="utf-8") as handle:
        handle.write(QET_SAMPLE)
    QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (qet_path, ""))

    for name in ("newProjetctEletrical", "NewQuadro", "newSpreadsheet", "ComponentEletric"):
        run(name)
    pontos = [
        "Ponto_tomada_baixa", "Ponto_tomada_media", "Ponto_tomada_alta", "Ponto_tomada_piso",
        "Ponto_chuveiro", "Ponto_ar_condicionado", "Ponto_ventilador", "Ponto_exaustor", "Ponto_ponto_forca",
        "Ponto_luz_teto", "Ponto_arandela", "Ponto_fluorescente", "Ponto_embutida", "Ponto_emergencia",
        "Ponto_quadro_distribuicao", "Ponto_quadro_comando", "Ponto_quadro_medicao", "Ponto_medicao_agrupada",
        "Ponto_campainha", "Ponto_cigarra", "Ponto_botao_campainha", "Ponto_fotocelula", "Ponto_caixa_passagem",
        "Ponto_haste_aterramento", "Ponto_caixa_inspecao", "Ponto_bep",
    ]
    interruptores = ["InsertSwitch", "InsertSwitchParalelo", "InsertSwitchIntermediario"]
    for name in ["InsertTugs", "InsertLighting", "InsertOutlet"] + interruptores + pontos:
        run(name)
        stop_insertion_mode()
    # Interruptor e tomada na mesma caixa: a tomada segue o interruptor e fica no circuito dela.
    dialogo_caixa = locate("freecad.Circuits.UI.dialogs.caixa_combinada_dialog:CaixaCombinadaDialog")
    dialogo_caixa.exec_ = lambda self: 1
    Gui.Selection.clearSelection()
    antes = {o.Name for o in doc.Objects}
    run("InsertCaixaCombinada")
    stop_insertion_mode()
    na_caixa = [o for o in doc.Objects if o.Name not in antes and getattr(o, "NaCaixaDe", None) is not None]
    for tomada in na_caixa:
        tomada.NaCaixaDe.Placement.Base = App.Vector(2500, 0, 0)
    doc.recompute()
    result["steps"]["caixa_combinada"] = [
        [o.Simbolo, o.Circuito, o.NaCaixaDe.Circuito, o.Placement.Base.x, float(o.NaCaixaDe.CaixaLargura)] for o in na_caixa]
    # Circuitos exclusivos para os pontos de uso específico, como manda a norma.
    for numero, obj in enumerate((o for o in doc.Objects if getattr(o, "Simbolo", "") in
                                  ("chuveiro", "ar_condicionado", "ponto_forca")), start=10):
        obj.Circuito = str(numero)
    doc.recompute()
    result["steps"]["inseridos"] = snapshot(doc)
    run("PintarSketches")
    result["steps"]["sketches_pretos"] = sorted({
        tuple(round(c, 2) for c in o.ViewObject.LineColor[:3])
        for o in doc.Objects if o.TypeId == "Sketcher::SketchObject" and o.ViewObject is not None
    })

    # Pavimentos: os símbolos entram nas pastas do Térreo; um pavimento novo recebe os próximos e depois o ponto volta.
    pav = importlib.import_module("freecad.Circuits.services.pavimentos")

    def pastas(nome):
        pavimento = pav.por_nome(doc, nome)
        return {f.pasta: len(f.Group) for f in pavimento.Group} if pavimento else None

    result["steps"]["pavimento_terreo"] = pastas("Térreo")
    dialogo_pav = locate("freecad.Circuits.UI.dialogs.pavimento_dialog:DefinirPavimentoDialog")
    dialogo_pav.exec_ = lambda self: 1
    dialogo_pav.get_dados = lambda self: {"nome": "1º Pavimento", "elevacao_mm": 3000.0, "altura_mm": 3000.0}
    run("DefinirPavimento")
    run("Ponto_tomada_baixa")
    stop_insertion_mode()
    novo = [o for o in doc.Objects if getattr(o, "Pavimento", "") == "1º Pavimento" and hasattr(o, "Simbolo")]
    result["steps"]["pavimento_primeiro"] = pastas("1º Pavimento")
    getitem_original = QtWidgets.QInputDialog.getItem
    QtWidgets.QInputDialog.getItem = staticmethod(lambda *a, **k: ("Térreo", True))
    Gui.Selection.clearSelection()
    for obj in novo:
        Gui.Selection.addSelection(obj)
    run("MoverParaPavimento")
    Gui.Selection.clearSelection()
    QtWidgets.QInputDialog.getItem = getitem_original
    pav.definir(doc, "Térreo", 0.0, 3000.0)  # o Térreo volta a ser o ativo para os passos seguintes
    result["steps"]["pavimento_depois_de_mover"] = {"terreo": pastas("Térreo"), "primeiro": pastas("1º Pavimento")}

    run("Cabo")
    run("Cabo")  # segunda execução: precisa substituir a fiação, não duplicar
    result["steps"]["fiacao"] = len([o for o in doc.Objects if hasattr(o, "fiacao_de")])
    result["steps"]["fiacao_pastas"] = sorted({getattr(o.getParentGroup(), "Label", "") for o in doc.Objects
                                               if hasattr(o, "fiacao_de")})
    QtWidgets.QInputDialog.getDouble = staticmethod(lambda *a, **k: (1.5, True))
    Gui.Selection.clearSelection()
    run("EscalaSimbolos")
    result["steps"]["escala"] = sorted({round(o.Escala, 2) for o in doc.Objects if hasattr(o, "Escala")})
    run("Gerar3D")
    run("Generate3DSwitches")
    result["steps"]["3d_caixas"] = snapshot(doc)

    avisos = []
    QtWidgets.QMessageBox.information = staticmethod(lambda *a, **k: avisos.append(a[2]))
    # As teclas ganham letras em sequência, sem repetir nos interruptores simples.
    run("RenumerarTeclas")
    result["steps"]["teclas"] = sorted([o.Name, o.Comando] for o in doc.Objects if hasattr(o, "Secoes"))
    dialogo = locate("freecad.Circuits.UI.dialogs.circuito_dialog:DefinirCircuitoDialog")
    dialogo.exec_ = lambda self: 1
    dialogo.get_dados = lambda self: {"circuito": "2", "quadro": None}
    luzes = [o for o in doc.Objects if getattr(o, "Simbolo", "") in ("luz_teto", "arandela")]
    interruptores = [o for o in doc.Objects if getattr(getattr(o, "Proxy", None), "Type", "") == "Switch"]
    Gui.Selection.clearSelection()
    for obj in luzes:
        Gui.Selection.addSelection(obj)
    run("DefinirCircuito")
    Gui.Selection.addSelection(interruptores[0])
    run("LigarInterruptor")
    Gui.Selection.clearSelection()
    run("IdentificarPontos")
    run("IdentificarPontos")  # segunda execução: precisa substituir, não duplicar
    result["steps"]["identificacao"] = {
        "circuitos": [o.Circuito for o in luzes + interruptores[:1]],
        "comandos": [o.Comando for o in luzes + interruptores[:1]],
        "grupos": [o["name"] for o in snapshot(doc) if o["name"].startswith("Identificacao")],
        "textos": len([o for o in doc.Objects if hasattr(o, "identificacao_de")]),
        "pastas": sorted({getattr(o.getParentGroup(), "Label", "") for o in doc.Objects if hasattr(o, "identificacao_de")}),
    }

    run("ConferirCircuitos")
    result["steps"]["conferir_circuitos"] = {
        "linhas": sorted((o.Label, len(o.Shape.Edges)) for o in doc.Objects if hasattr(o, "conferencia_de") and hasattr(o, "Shape")),
        "textos": sorted(o.Text[0] for o in doc.Objects if hasattr(o, "conferencia_de") and hasattr(o, "Text")),
    }
    run("ConferirCircuitos")  # segunda execução, sem seleção: apaga as linhas
    result["steps"]["conferir_circuitos"]["apagado"] = not any(hasattr(o, "conferencia_de") for o in doc.Objects)

    run("LegendaSimbolos")
    run("LegendaSimbolos")  # segunda execução: precisa substituir, não duplicar
    result["steps"]["legenda"] = [o["name"] for o in snapshot(doc) if o["name"].startswith("Legenda")]

    import Draft as _draft
    ambiente = _draft.make_rectangle(5000, 4000)
    doc.recompute()
    calculo = locate("freecad.Circuits.UI.dialogs.calculo_dialog:CalculoDialog")
    exec_original = calculo.exec_
    calculo.exec_ = lambda self: (self.calcular(), 1)[1]
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(ambiente)
    run("DistribuirLuminarias")
    run("DistribuirLuminarias")  # segunda execução: precisa substituir, não duplicar
    Gui.Selection.clearSelection()
    calculo.exec_ = exec_original
    result["steps"]["luminotecnico"] = len([o for o in doc.Objects if getattr(o, "Ambiente", "") == ambiente.Name])

    run("PlanilhaNotas")
    run("GerarNotas")
    run("GerarNotas")  # segunda execução: precisa substituir, não duplicar
    result["steps"]["notas"] = [o["name"] for o in snapshot(doc) if o["name"].startswith("Notas")]

    run("ParametrosProjeto")
    run("ParametrosProjeto")  # segunda execução: abre a mesma planilha, não cria outra
    result["steps"]["parametros"] = [o.Label for o in doc.Objects if hasattr(o, "parametros_do_projeto")]
    run("GerarPlanilha")
    run("AddCircuito")
    run("MontarCircuitos")
    run("MontarCircuitos")  # segunda execução: atualiza as linhas, não duplica
    result["steps"]["montar_circuitos"] = avisos
    result["steps"]["criterios"] = [
        (o.getContents("A2"), o.getContents("P2"), o.getContents("P3"), o.getContents("O3"))
        for o in doc.Objects if hasattr(o, "circuitos_de")
    ]
    run("CircuitosQuadro")
    result["steps"]["planilha_circuitos"] = [
        {c: clean(o.getContents(c)) for c in sorted(o.getUsedCells())}
        for o in doc.Objects if hasattr(o, "circuitos_de")
    ]
    run("ComponentesQuadro")
    result["steps"]["componentes"] = avisos[-1]
    run("CalcDemanda")
    result["steps"]["demanda"] = avisos[-1]
    run("GerarUnifilar")
    result["steps"]["unifilar"] = snapshot(doc)
    run("LegendaUnifilar")

    base_quantitativo = os.path.join(tempfile.gettempdir(), "circuits_smoke_quantitativo")
    salvar_original = QtWidgets.QFileDialog.getSaveFileName
    QtWidgets.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (base_quantitativo + ".csv", ""))
    run("GerarQuantitativos")
    QtWidgets.QFileDialog.getSaveFileName = salvar_original
    result["steps"]["quantitativos"] = {
        ext: os.path.exists(base_quantitativo + ext) and os.path.getsize(base_quantitativo + ext) > 0
        for ext in (".csv", "_pavimentos.csv", ".xlsx", ".pdf")
    }
    run("GerarUnifilar")  # segunda execução: precisa substituir, não duplicar
    result["steps"]["unifilar_repetido"] = [o["name"] for o in snapshot(doc)]
    result["steps"]["legenda_unifilar"] = [str(o.legenda_unifilar) for o in doc.Objects
                                           if hasattr(o, "legenda_unifilar")]  # refeita pelo Unifilar, sem duplicar

    import Draft
    wire = Draft.make_wire([App.Vector(0, 0, 0), App.Vector(1000, 0, 0), App.Vector(1000, 1000, 0)])
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(wire)
    run("ConectarEletrodutos")
    run("ListaVerticais")
    result["steps"]["verticais"] = [o.Name for o in doc.Objects if hasattr(o, "lista_de_verticais")]
    run("Generate3DConduits")
    Gui.Selection.clearSelection()

    eletroduto_dialogo = locate("freecad.Circuits.UI.dialogs.eletroduto_dialog:EletrodutoDialog")
    eletroduto_dialogo.exec_ = lambda self: 1
    eletroduto_dialogo.get_dados = lambda self: {"diametro": "3/4", "tipo": "Rígido", "material": "PVC",
                                                 "instalacao": "Embutido no teto ou parede", "altura": 2800.0}
    tronco = Draft.make_wire([App.Vector(0, -2000, 0), App.Vector(6000, -2000, 0), App.Vector(6000, -5000, 0)])
    ramal = Draft.make_wire([App.Vector(3000, -1920, 0), App.Vector(3000, 0, 0)])  # ponta a 8 cm: vira derivação
    doc.recompute()
    for linha in (tronco, ramal):
        Gui.Selection.addSelection(linha)
    run("InsertConduit")
    Gui.Selection.clearSelection()
    result["steps"]["eletroduto_dinamica"] = {
        "tipo": [(o.Name, o.Tipo, getattr(o, "Material", ""), getattr(o, "Instalacao", "")) for o in (tronco, ramal)],
        "pastas": sorted({getattr(o.getParentGroup(), "Label", "") for o in (tronco, ramal)}),
        "ramal_inicio": [round(ramal.Points[0].x), round(ramal.Points[0].y)],
        "caixas_criadas": len([o for o in doc.Objects if getattr(o, "Simbolo", "") == "caixa_passagem"]),
        "textos": sorted(o.rotulo_eletroduto for o in doc.Objects if hasattr(o, "rotulo_eletroduto")),
    }
    result["steps"]["eletrodutos"] = [o for o in snapshot(doc) if o["name"].startswith("Wire")]

    # Prumada: ponta solta no Térreo e outra no mesmo ponto em planta no 1º Pavimento
    sobe = Draft.make_wire([App.Vector(-3000, -2000, 0), App.Vector(-3000, -4000, 0)])
    doc.recompute()
    Gui.Selection.addSelection(sobe)
    run("InsertConduit")
    Gui.Selection.clearSelection()
    pav.definir(doc, "1º Pavimento", 3000.0, 3000.0)  # ativa o de cima para a próxima linha
    chega = Draft.make_wire([App.Vector(-3000, -4000, 3000), App.Vector(-1000, -4000, 3000)])
    doc.recompute()
    Gui.Selection.addSelection(chega)
    run("InsertConduit")
    Gui.Selection.clearSelection()
    pav.definir(doc, "Térreo", 0.0, 3000.0)
    verticais_servico = importlib.import_module("freecad.Circuits.services.verticais")
    result["steps"]["prumadas"] = sorted((i["pavimento"], i["nivel"], i["destino"])
                                         for i in verticais_servico.prumadas(doc))

    # Subida vertical pela janela (aceita com os padrões: eletroduto do Térreo ao 1º Pavimento), na ponta
    # selecionada de um eletroduto, sem o clique na planta
    subida_dialogo = locate("freecad.Circuits.UI.dialogs.subida_dialog:SubidaDialog")
    subida_dialogo.exec_ = lambda self: 1
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, sobe.Name, "Vertex1")
    run("SubidaVertical")
    Gui.Selection.clearSelection()
    subidas_servico = importlib.import_module("freecad.Circuits.services.subidas")
    # SPDA pelo contorno da cobertura (janela aceita com os padrões: classe III em malha)
    spda_dialogo = locate("freecad.Circuits.UI.dialogs.spda_dialog:SPDADialog")
    # em alumínio: barra chata, conexões e fixação da Termotécnica
    spda_dialogo.exec_ = lambda self: self.material.setCurrentIndex(self.material.findData("Alumínio")) or 1
    contorno_spda = Draft.make_rectangle(15000, 10000, placement=App.Placement(App.Vector(20000, 0, 0), App.Rotation()))
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(contorno_spda)
    run("ProjetoSPDA")
    Gui.Selection.clearSelection()
    spda_servico = importlib.import_module("freecad.Circuits.services.spda")
    result["steps"]["spda"] = [
        (o.Label, str(o.MaterialCondutor), str(o.BarraChata), str(o.FixacaoCondutor), o.Descidas, o.Shape.isValid(), len([d for d in doc.Objects if getattr(d, "spda_planta_de", None) == o.Name]))
        for o in spda_servico.listar(doc)]
    caixa_mensagem = locate("freecad.Circuits.qt:QtWidgets").QMessageBox
    pergunta_original = caixa_mensagem.question
    caixa_mensagem.question = staticmethod(lambda *a, **k: caixa_mensagem.Yes)
    for o in spda_servico.listar(doc):  # o SPDA gerado vira elementos soltos (a pergunta responde Sim)
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(o)
        run("ExplodirSPDA")
    caixa_mensagem.question = pergunta_original
    Gui.Selection.clearSelection()
    result["steps"]["explodir_spda"] = [
        len(spda_servico.listar(doc)), len(spda_servico.listar_condutores(doc)),
        sorted({o.Simbolo for o in doc.Objects if getattr(o, "Simbolo", "") in
                ("descida_spda", "conector_medicao", "protecao_descida", "terminal_aereo", "conector_cruzamento")})]
    condutor_dialogo = locate("freecad.Circuits.UI.dialogs.spda_dialog:CondutorSPDADialog")
    condutor_dialogo.exec_ = lambda self: 1
    anel_spda = Draft.make_wire([App.Vector(-2000, -2000, 0), App.Vector(8000, -2000, 0), App.Vector(8000, 9000, 0),
                                 App.Vector(-2000, 9000, 0)], closed=True)
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(anel_spda)
    run("CondutorSPDA")  # captação, cobre 35 mm² (o padrão do formulário)
    Gui.Selection.clearSelection()
    result["steps"]["condutor_spda"] = [
        (str(o.FuncaoSPDA), str(o.SecaoSPDA), o.MakeFace,
         len([d for d in doc.Objects if getattr(d, "condutor_spda_3d", None) == o.Name]))
        for o in spda_servico.listar_condutores(doc)]
    result["steps"]["subida_vertical"] = [
        (o.Label, round(o.Comprimento), o.Lajes, o.Shape.isValid(),
         len([s for s in doc.Objects if getattr(s, "subida_planta_de", None) == o.Name and s.TypeId == "Part::Feature"]))
        for o in subidas_servico.listar(doc)]

    run("ControleSnap")  # a janela do snap: escolha pronta e volta ao que estava
    controle = importlib.import_module("freecad.Circuits.UI.dialogs.snap_dialog")._aberto
    antes_do_snap = list(Gui.Snapper.active_snaps)
    controle.prontas["Planta"].click()
    result["steps"]["controle_snap"] = {"raio": controle.raio.value(), "planta": sorted(Gui.Snapper.active_snaps)}
    Gui.Snapper.active_snaps[:] = antes_do_snap
    controle.close()

    bandeja_dialogo = locate("freecad.Circuits.UI.dialogs.bandeja_dialog:BandejaDialog")
    bandeja_dialogo.exec_ = lambda self: 1
    suportes_dialogo = locate("freecad.Circuits.UI.dialogs.bandeja_dialog:SuportesDialog")
    suportes_dialogo.exec_ = lambda self: 1
    tronco = Draft.make_wire([App.Vector(0, 3000, 0), App.Vector(6000, 3000, 0), App.Vector(6000, 6000, 0)])
    ramal = Draft.make_wire([App.Vector(3000, 3000, 0), App.Vector(3000, 5000, 0)])
    descida = Draft.make_wire([App.Vector(6000, 6000, 0), App.Vector(8000, 6000, 0)])
    doc.recompute()
    Gui.Selection.clearSelection()
    for linha in (tronco, ramal):
        Gui.Selection.addSelection(linha)
    run("InsertCableTray")
    bandeja_dialogo.get_dados = lambda self: {"tipo": "eletrocalha_perfurada", "largura": 100.0, "aba": 50.0,
                                              "altura": 2300.0, "tampa": False}
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(descida)
    run("InsertCableTray")  # mais estreita e mais baixa: redução e curvas verticais
    Gui.Selection.clearSelection()
    run("GerarSuportes")
    run("GerarSuportes")  # segunda execução: precisa substituir, não duplicar
    result["steps"]["bandejas"] = {
        "marcadas": [o.Name for o in doc.Objects if hasattr(o, "TipoBandeja")],
        # linhas reais do Draft (Proxy.Type == "Wire") precisam cair na pasta do pavimento
        "pastas": sorted({getattr(o.getParentGroup(), "Label", "") for o in doc.Objects if hasattr(o, "TipoBandeja")}),
        "pastas_eletrodutos": sorted({getattr(o.getParentGroup(), "Label", "") for o in doc.Objects
                                      if hasattr(o, "Diametro") and hasattr(o, "Altura3D") and hasattr(o, "Points")}),
        "conexoes": sorted(o.conexao_bandeja for o in doc.Objects if hasattr(o, "conexao_bandeja")),
        "suportes": [(o.Label, o.Quantidade) for o in doc.Objects if hasattr(o, "suportes_de")],
        "modelos_3d": [o.Name for o in doc.Objects if o.Name.endswith("_3D") and o.Name.startswith("Wire")],
        "pecas_3d": [(o.Label, o.Shape.isValid(), len(o.Shape.Solids)) for o in doc.Objects
                     if hasattr(o, "conexoes_3d_de")],
        "contorno": [(o.Label, len(o.Shape.Edges)) for o in doc.Objects if hasattr(o, "contorno_bandejas_de")],
    }
    run("Gerar3DCompleto")
    run("Gerar3DCompleto")  # segunda execução: refaz, não duplica
    from freecad.Circuits.services import visibilidade_3d
    a_vista = lambda: sum(bool(o.ViewObject.Visibility) for o in visibilidade_3d.listar(doc))  # noqa: E731
    result["steps"]["esconder_3d"] = [a_vista()]
    for _ in range(2):  # esconde e mostra
        run("Esconder3D")
        result["steps"]["esconder_3d"].append(a_vista())
    tomada_3d = next((o for o in doc.Objects if o.Name.endswith("_3D") and getattr(doc.getObject(o.Name[:-3]), "Simbolo", "")
                      .startswith("tomada_") and getattr(doc.getObject(o.Name[:-3]), "Simbolo", "") != "tomada_piso"), None)
    if tomada_3d is not None:
        origem = doc.getObject(tomada_3d.Name[:-3])
        caixa = tomada_3d.Shape.BoundBox
        # a caixa fica atrás do ponto de inserção (dentro da parede): o ponto está numa face, não no meio
        result["steps"]["tomada_3d_na_parede"] = {
            "ponto": [round(origem.Placement.Base.x), round(origem.Placement.Base.y)],
            "caixa_x": [round(caixa.XMin), round(caixa.XMax)], "caixa_y": [round(caixa.YMin), round(caixa.YMax)],
        }
    result["steps"]["modelo_3d"] = len([o for o in doc.Objects if o.Name.endswith("_3D")])
    run("SimbolosVerticais")
    run("SimbolosVerticais")  # segunda execução: precisa substituir, não duplicar
    run("DetalharVerticais")
    run("DetalharVerticais")
    result["steps"]["verticais_simbolos"] = sorted(o.Label for o in doc.Objects if hasattr(o, "simbolo_vertical")
                                                   and o.TypeId == "Part::Feature")
    result["steps"]["verticais_detalhes"] = [o.Label for o in doc.Objects if o.Name.startswith("Detalhe_V")]

    run("ImportQET")
    # DXF de uma linha e um texto, na pasta do pavimento, com a janela aceita como abre
    entidades = "0\nLINE\n8\nPAREDES\n10\n0\n20\n0\n11\n8\n21\n0\n0\nTEXT\n8\nTEXTOS\n10\n1\n20\n1\n40\n0.2\n1\nSALA\n"
    caminho_dxf = os.path.join(tempfile.mkdtemp(), "planta.dxf")
    with open(caminho_dxf, "w", encoding="utf-8") as arquivo_dxf:
        arquivo_dxf.write(f"0\nSECTION\n2\nENTITIES\n{entidades}0\nENDSEC\n0\nEOF\n")
    abrir_arquivo = QtWidgets.QFileDialog.getOpenFileName
    QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (caminho_dxf, ""))
    locate("freecad.Circuits.UI.dialogs.desenho_dialog:DesenhoDialog").exec_ = lambda self: 1
    run("ImportarDesenho")
    QtWidgets.QFileDialog.getOpenFileName = abrir_arquivo
    result["steps"]["desenho"] = [(g.Label, g.UnidadeDesenho, [o.Label for o in g.Group])
                                  for g in App.ActiveDocument.Objects if hasattr(g, "desenho_importado")]
    result["steps"]["qet"] = [o for o in snapshot(doc) if "circuits_smoke_sample" in o["name"]]

    pdf_cls = locate("freecad.Circuits.services.pdf_generator:PDFGenerator",
                     "freecad.Circuits.core.pdf_generator:PDFGenerator")
    pdf_path = os.path.join(tempfile.gettempdir(), "circuits_smoke.pdf")
    generator = pdf_cls(doc, pdf_path, {"materiais": True, "calculos": True, "projeto": "T", "autor": "A"})
    result["steps"]["pdf_materiais"] = clean(generator._get_materiais_table())
    result["steps"]["pdf_calculos"] = clean(generator._get_calculos_table())
    generator.generate()
    result["steps"]["pdf_gerado"] = os.path.getsize(pdf_path) > 0

    locate("freecad.Circuits.UI.dialogs.alimentadores_dialog:AlimentadoresDialog").exec_ = (
        lambda self: (self.comprimentos[0].setValue(60), self.usar_sugeridos(), 1)[-1])
    run("CalcAlimentadores")
    run("CalcAlimentadores")  # segunda vez: a mesma planilha
    folhas_alim = [o for o in doc.Objects if hasattr(o, "alimentadores_do_projeto")]
    result["steps"]["alimentadores"] = [len(folhas_alim)] + [
        str(folhas_alim[0].getContents(f"{c}4")) for c in "ACDEGLMN"] if folhas_alim else []

    run("PlanilhaQuantitativos")
    run("PlanilhaQuantitativos")  # segunda vez: a mesma planilha, refeita
    run("RevisaoComponentes")
    run("RevisaoComponentes")  # sem edições: só relê
    planilha_q = [o for o in doc.Objects if hasattr(o, "quantitativos_do_projeto")]
    planilha_r = [o for o in doc.Objects if hasattr(o, "revisao_componentes")]
    result["steps"]["planilhas_projeto"] = {
        "quantitativos": [len(planilha_q), str(planilha_q[0].getContents("A6")) if planilha_q else ""],
        "revisao": [len(planilha_r), str(planilha_r[0].getContents("A3")) if planilha_r else "",
                    bool(str(planilha_r[0].getContents("A4"))) if planilha_r else False],
    }

    locate("freecad.Circuits.UI.dialogs.detalhes_dialog:DetalhamentosDialog").exec_ = lambda self: 1
    locate("freecad.Circuits.UI.dialogs.detalhes_dialog:FolhasProjetoDialog").exec_ = lambda self: 1
    run("Detalhamentos")
    run("FolhasDoProjeto")
    dialogo_folhas = locate("freecad.Circuits.UI.dialogs.detalhes_dialog:FolhasProjetoDialog")
    dados_folhas = dialogo_folhas.get_dados
    dialogo_folhas.get_dados = lambda self: dict(dados_folhas(self), fase="As built")
    run("FolhasDoProjeto")  # segunda vez: refaz as mesmas folhas, na fase As built (faixa colorida do carimbo)
    dialogo_folhas.get_dados = dados_folhas
    dialogo_quadro = locate("freecad.Circuits.UI.dialogs.detalhe_quadro_dialog:DetalheQuadroDialog")
    dialogo_quadro.exec_ = lambda self: 1
    dados_quadro = dialogo_quadro.get_dados
    dialogo_quadro.get_dados = lambda self: dict(dados_quadro(self), tipo_barramento="Espinha de peixe")
    Gui.Selection.clearSelection()
    detalhe = next((o for o in doc.Objects if str(getattr(o, "detalhe_tipico", "")).startswith("quadro_frontal")), None)
    if detalhe is not None:
        Gui.Selection.addSelection(detalhe)
    run("DetalheQuadro")  # folha própria, com a espinha de peixe
    Gui.Selection.clearSelection()
    dialogo_quadro.get_dados = dados_quadro
    import Draft
    linha_corte = Draft.make_wire([App.Vector(-500, 1000, 0), App.Vector(6000, 1000, 0)], face=False)
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(linha_corte)
    run("CorteNaFolha")
    Gui.Selection.clearSelection()
    run("AtualizarFolhas")
    result["steps"]["corte"] = [(o.TypeId, o.Label, "evenodd" in o.Symbol, len(o.Symbol) > 500)
                                for o in doc.Objects if '"tipo": "corte"' in str(getattr(o, "vista_circuits", ""))]
    servico_folhas = importlib.import_module("freecad.Circuits.services.folhas")
    folha_do_corte = servico_folhas.listar_folhas(doc)[0]
    folha_do_corte.EspessuraLinha = 0.2
    result["steps"]["espessura"] = [servico_folhas.aplicar_espessuras(doc), sorted(
        servico_folhas._info(v).get("espessura", 0) for v in servico_folhas._vistas(folha_do_corte))]
    notas_da_planta = doc.getObject("Notas_projeto")
    result["steps"]["eletroduto_nas_notas"] = [
        getattr(notas_da_planta, "nota_eletrodutos", None),
        len(importlib.import_module("freecad.Circuits.services.eletrodutos_planta").rotulos_nas_notas(doc))]
    folhas_bancada = [o for o in doc.Objects if o.TypeId == "TechDraw::DrawPage"]
    result["steps"]["detalhamentos"] = {
        "detalhes": sorted(o.Label for o in doc.Objects if hasattr(o, "detalhe_tipico")),
        "planilha": [o.Label for o in doc.Objects if hasattr(o, "detalhamentos_do_projeto")],
        "quadro_editado": [(o.Label, bool(o.desenho_folha), "Espinha de peixe" in o.desenho_folha)
                           for o in doc.Objects if hasattr(o, "desenho_folha")],
        "folhas": sorted((f.Label, str(getattr(f, "conteudo_folha", "")), len(f.Views)) for f in folhas_bancada),
        "faixa_do_carimbo": sorted({(f.Template.EditableTexts.get("Disciplina", ""),
                                     f.Template.EditableTexts.get("Fase", ""),
                                     str(getattr(f.Template, "cores_do_carimbo", ""))) for f in folhas_bancada}),
    }

    run("Add_Node")  # sem seleção: não pode quebrar
    run("GetSpaces")


def attempt(name, action):
    """Executa uma verificação extra e registra 'ok' ou o traceback completo."""
    try:
        result["extras"][name] = action() or "ok"
    except Exception:
        result["extras"][name] = traceback.format_exc()


def scenario_extras(doc):
    """Caminhos que dependem de diálogo ou da biblioteca, chamados diretamente."""
    import shutil

    result["extras"] = {}
    package = "freecad.Circuits"
    module = lambda name: importlib.import_module(f"{package}.{name}")

    attempt("dialogo_quadro", lambda: module("UI.dialogs.quadro_dialogs").CriarQuadro().close() and None)
    attempt("dialogo_add_circuito", lambda: module("UI.dialogs.quadro_dialogs").Add_circuito().close() and None)
    calculos = module("commands.calculos")
    for nome, comando in (("pressurizacao", calculos.CalcPressurizacao), ("recalque", calculos.CalcRecalque)):
        def calcular(comando=comando):
            dialogo = module("UI.dialogs.calculo_dialog").CalculoDialog("Teste", comando.CAMPOS, comando._calcular, "Ok")
            dialogo.calcular()
            return [dialogo.saida.toPlainText(), dialogo.btn_aceitar.isEnabled()]
        attempt("calculo_" + nome, calcular)

    def gerador():
        servico = module("services.gerador")
        folha = servico.planilha(doc) or servico.criar(doc)[0]
        cargas = servico.ler_cargas(folha)
        regras = module("core.functions.Predial.gerador")
        argumentos = module("core.formularios").argumentos_gerador(
            module("core.formularios").valores_iniciais(module("core.formularios").GERADOR))
        resultado = regras.dimensionar(cargas, **argumentos)
        servico.gravar_resultado(folha, resultado)
        diagrama = module("services.unifilar").gerar_diagrama_gerador(doc)
        return [len(cargas), resultado["gerador_kva"], folha.getContents("L5"), len(diagrama.Group)]
    attempt("gerador", gerador)
    attempt("balancear_fases", lambda: [sorted(r["depois"].items()) if r else None for r in (
        module("services.planilhas").balancear_fases(q) for q in module("services.planilhas").listar_quadros(doc))])
    attempt("saidas_eletrocalha", lambda: [[len(r.get("saidas", [])) for r in
                                            module("services.eletrodutos_planta").analisar(doc).values()],
                                           module("services.eletrodutos").gerar_saidas_3d(doc)])
    attempt("multifilar", lambda: module("services.unifilar").gerar_multifilares(
        doc, module("services.planilhas").listar_quadros(doc)))
    attempt("descidas", lambda: [len(module("services.eletrodutos_planta").descidas(doc)),
                                 module("services.eletrodutos").gerar_descidas(doc)])
    attempt("dialogo_relatorio", lambda: sorted(module("UI.dialogs.report_dialog").ReportDialog().get_opcoes()))
    attempt("dialogo_circuito", lambda: module("UI.insert_circuit").InsertCircuit().close())
    def corpo_da_biblioteca():
        """Componente salvo só com o símbolo: ganha o corpo 3D e aparece na cena da Vista GPU."""
        servico = module("services.biblioteca")
        caminho = os.path.join(servico.ELECTRIC_LIBRARY_PATH, "Interruptores", "Interruptor_2botoes.FCStd")
        teste = App.newDocument("BibliotecaTeste")
        try:
            parte = servico.inserir(teste, caminho, servico.COPIA)
            leitor = module("services.cena_gpu").Leitor(teste)
            leitor.ler()
            corpos = [o for o, _ in servico._finais(parte) if hasattr(o, "corpo_da_biblioteca")]
            return [(o.Label, o.Name in leitor.pecas) for o in corpos]
        finally:
            App.closeDocument(teste.Name)
            App.setActiveDocument(doc.Name)

    def quadro_parametrico():
        """Propriedade do símbolo mudada: a planilha e o quadro 3D acompanham."""
        servico, quadro_3d = module("services.quadro_parametrico"), module("services.quadro_3d")
        teste = App.newDocument("QuadroTeste")
        try:
            simbolo = module("objects.ponto").create_ponto("quadro_distribuicao")
            folha = module("services.planilhas").criar_planilha_quadro(teste, {"indentificacao": "QD9", "numero_fases": "3"})
            module("services.identificacao").vincular_planilha(teste, simbolo, folha, "QD9")
            quadro_3d.gerar(teste, simbolo)
            servico.sincronizar(simbolo)
            simbolo.QuadroLargura, simbolo.QuadroIDR = 900, True
            servico.atualizar(teste, {simbolo.Name}, set())
            return [simbolo.QuadroResumo, teste.getObject(f"{simbolo.Name}_3D").Dimensoes, quadro_3d.ler_config(folha)["largura"]]
        finally:
            App.closeDocument(teste.Name)
            App.setActiveDocument(doc.Name)

    attempt("corpo_da_biblioteca", corpo_da_biblioteca)
    attempt("quadro_parametrico", quadro_parametrico)
    attempt("exemplo_biblioteca", lambda: [o.Label for o in module("services.biblioteca").inserir(
        doc, "exemplo:quadro_embutir_24", pavimento=module("services.pavimentos").garantir_ativo(doc)).Group])
    attempt("seletor_componentes", lambda: module("UI.dialogs").ComponentSelectorDialog(
        module("services.biblioteca").ELECTRIC_LIBRARY_PATH).close())

    # A biblioteca é trocada por uma cópia temporária: nada é gravado em Componentes/.
    biblioteca = module("services.biblioteca")
    commands = module("commands.new_project")
    original = biblioteca.ELECTRIC_LIBRARY_PATH
    temp_library = tempfile.mkdtemp(prefix="circuits_smoke_")
    os.makedirs(os.path.join(temp_library, "Iluminação"))
    shutil.copy(os.path.join(original, "Iluminação", "Lampada.FCStd"), os.path.join(temp_library, "Iluminação"))
    biblioteca.ELECTRIC_LIBRARY_PATH = commands.ELECTRIC_LIBRARY_PATH = temp_library
    QtWidgets.QInputDialog.getText = staticmethod(lambda *a, **k: ("ModeloTeste", True))
    # Criar modelo pergunta a pasta (categoria); Importar modelo, o arquivo (caminho relativo)
    QtWidgets.QInputDialog.getItem = staticmethod(
        lambda *a, **k: ("Iluminação" if "Pasta" in str(a[2]) else "Iluminação/Lampada.FCStd", True))
    try:
        attempt("criar_modelo", lambda: commands.CreateModel().Activated())
        attempt("modelo_salvo", lambda: str(os.path.exists(os.path.join(temp_library, "Iluminação",
                                                                         "ModeloTeste.FCStd"))))
        App.setActiveDocument(doc.Name)
        App.ActiveDocument = doc
        attempt("listar_elementos", lambda: commands.listElements().Activated())
    finally:
        biblioteca.ELECTRIC_LIBRARY_PATH = commands.ELECTRIC_LIBRARY_PATH = original
    App.closeDocument("ModeloTeste")
    App.setActiveDocument(doc.Name)
    App.ActiveDocument = doc

    insert = module("commands.insert_component")
    messages = []
    QtWidgets.QMessageBox.information = staticmethod(lambda *a, **k: messages.append(a[2]))
    perguntar_original = insert.perguntar
    insert.perguntar = lambda titulo, texto: True  # a fiação automática pergunta antes de traçar
    try:
        Gui.Selection.clearSelection()
        attempt("fiacao_automatica", lambda: (insert.Wire().Activated(), sorted(
            (o.Label, str(o.Instalacao)) for o in module("services.tracado").automaticos(doc)))[1])
    finally:
        insert.perguntar = perguntar_original
    result["extras"]["mensagens"] = messages

    attempt("reiniciar_bancada", lambda: module("commands.tools").ReiniciarBancada().Activated())
    result["extras"]["apos_reiniciar"] = {
        "ativa": type(Gui.activeWorkbench()).__name__,
        "modulo": type(Gui.activeWorkbench()).__module__,
        "comando": bool(Gui.Command.get("GerarUnifilar")),
        "barras": "Quadros e documentos" in Gui.activeWorkbench().listToolbars(),
    }
    before = len(doc.Objects)
    run("newSpreadsheet")
    result["extras"]["comando_apos_reiniciar"] = len(doc.Objects) == before + 1
    result["loaded_from_services"] = "freecad.Circuits.services.unifilar" in __import__("sys").modules


try:
    workbenches = Gui.listWorkbenches()
    result["workbench_menu"] = workbenches[WORKBENCH].MenuText
    Gui.activateWorkbench(WORKBENCH)
    Gui.updateGui()
    workbench = Gui.activeWorkbench()
    own_toolbars = ["Planta elétrica", "Quadros e documentos", "Modelo e biblioteca",
                    "Desenho", "Modificador", "Snap", "Arquitetura"]
    items = workbench.getToolbarItems()
    result["toolbars"] = {t: items.get(t) for t in own_toolbars}
    commands = {}
    for names in result["toolbars"].values():
        for name in names or []:
            command = Gui.Command.get(name)
            if command is None:
                commands[name] = None
                continue
            info = command.getInfo()
            commands[name] = {"menu": info.get("menuText"), "tooltip": info.get("toolTip"),
                              "icon": os.path.basename(info.get("pixmap") or "")}
    result["commands"] = dict(sorted(commands.items()))
    App.ParamGet("User parameter:BaseApp/Preferences/Document").SetInt("MaxUndoSize", 500)  # o padrão guarda 20
    document = App.newDocument("Smoke")
    scenario(document)
    scenario_extras(document)
except Exception:
    result["errors"].append(traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1, sort_keys=True)
os._exit(0)

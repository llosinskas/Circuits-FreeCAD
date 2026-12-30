"""Registro da bancada no FreeCAD.

O FreeCAD importa este módulo na inicialização, para todo pacote ``freecad.*``.
Mantenha-o leve: os comandos só são importados em ``Initialize``, na primeira
ativação da bancada.
"""
import os

import FreeCAD as app
import FreeCADGui as gui

from freecad.Circuits import ICON_PATH, TRANSLATIONS_PATH
from freecad.Circuits.qt import QtCore, QtWidgets

gui.addLanguagePath(TRANSLATIONS_PATH)
gui.updateLocale()

# --- Comandos nativos do FreeCAD ---------------------------------------------
# Nas barras ficam só os de uso frequente em planta; a lista completa está no menu.
SNAP_TOOLS = [
    "Draft_ToggleGrid",
    "Draft_Snap_Lock",
    "SnapComponentes",  # símbolos e eletrocalhas da bancada
    "ControleSnap",  # raio, componentes e tipos de snap
    "Draft_Snap_Endpoint",
    "Draft_Snap_Midpoint",
    "Draft_Snap_Intersection",
    "Draft_Snap_Perpendicular",
    "Draft_Snap_Near",
    "Draft_Snap_Ortho",
]
SNAP_EXTRA_TOOLS = [
    "Draft_Snap_Grid",
    "Draft_Snap_Parallel",
    "Draft_Snap_Angle",
    "Draft_Snap_Center",
    "Draft_Snap_Extension",
    "Draft_Snap_Special",
    "Draft_Snap_Dimensions",
    "Draft_Snap_WorkingPlane",
]
DRAWING_TOOLS = [
    "Draft_SelectPlane",  # plano de trabalho atual: planta, vista ou face selecionada
    "Draft_Line",
    "Draft_Wire",
    "Draft_Rectangle",
    "Draft_Circle",
    "Draft_Arc",
    "BIM_Text",
    "Draft_Dimension",
    "Draft_Label",
]
DRAWING_EXTRA_TOOLS = [
    "BIM_Sketch",
    "Draft_Arc_3Points",
    "Draft_Ellipse",
    "Draft_Polygon",
    "Draft_BSpline",
    "Draft_BezCurve",
    "Draft_Point",
    "Arch_SectionPlane",
    "BIM_Shape2DView",
    "BIM_TDView",
]
MODIFY_TOOLS = [
    "Draft_Move",
    "Draft_Rotate",
    "Draft_Mirror",
    "Draft_Offset",
    "Draft_Trimex",
    "Draft_Scale",
    "Draft_Edit",
    "AlinharPontos",
    "DistribuirPontos",
    "EscalaSimbolos",
]
ALIGN_TOOLS = ["AlinharPontos", "DistribuirPontos", "EscalaSimbolos"]
MODIFY_EXTRA_TOOLS = ["Draft_Join", "Draft_OrthoArray", "Draft_PathArray", "Draft_Draft2Sketch"]
BIM_TOOLS = ["ParedesSketch", "Arch_Wall", "BIM_Door", "Arch_Space", "BIM_Library"]
BIM_EXTRA_TOOLS = ["BIM_Project", "BIM_Column", "BIM_Beam", "BIM_Slab"]

# --- Comandos da bancada -------------------------------------------------------
# Organização por etapa de trabalho: projeto e planta → infraestrutura → quadros e documentos →
# modelo 3D, BIM e biblioteca. Cada lista é um grupo (botão com lista suspensa) e um submenu.
PROJECT_TOOLS = [
    "newProjetctEletrical",
    "ParametrosProjeto",
    "DefinirPavimento",
    "AdicionarNivelBIM",
    "MoverParaPavimento",
    "AjustarCotas",
    "ImportarDesenho",
    "ImportQET",
]
ROOM_TOOLS = ["AmbientesNasParedes", "SeparadorAmbiente", "GerarAmbientes", "PontosAutomaticos"]
OUTLET_TOOLS = ["Ponto_tomada_baixa", "Ponto_tomada_media", "Ponto_tomada_alta", "Ponto_tomada_piso"]
POWER_TOOLS = ["Ponto_chuveiro", "Ponto_ar_condicionado", "Ponto_ventilador", "Ponto_exaustor", "Ponto_ponto_forca",
               "Ponto_campainha", "Ponto_cigarra"]
LIGHTING_TOOLS = [
    "Ponto_luz_teto",
    "Ponto_arandela",
    "Ponto_fluorescente",
    "Ponto_embutida",
    "Ponto_emergencia",
    "DistribuirLuminarias",
]
SWITCH_TOOLS = [
    "InsertSwitch",
    "InsertSwitch2",
    "InsertSwitch3",
    "InsertSwitchParalelo",
    "InsertSwitchIntermediario",
    "InsertCaixaCombinada",
    "Ponto_botao_campainha",
    "Ponto_fotocelula",
]
CIRCUIT_TOOLS = ["DefinirCircuito", "LigarInterruptor", "RenumerarTeclas", "ConferirCircuitos", "IdentificarPontos"]
GROUNDING_TOOLS = [
    "ProjetoSPDA",
    "ExplodirSPDA",
    "Ponto_captor_franklin",
    "Ponto_terminal_aereo",
    "Ponto_conector_cruzamento",
    "Ponto_suporte_cabo",
    "Ponto_descida_spda",
    "Ponto_protecao_descida",
    "Ponto_conector_medicao",
    "CondutorSPDA",
    "Ponto_haste_aterramento",
    "Ponto_caixa_inspecao",
    "Ponto_bep",
    "Ponto_bel",
    "CondutorAterramento",
    "CalcAterramento",
]
CONDUIT_TOOLS = [
    "InsertConduit", "Ponto_caixa_passagem", "ConectarEletrodutos", "Add_Node", "MudarAltura", "EditarDescidas",
]
TRAY_TOOLS = ["InsertCableTray", "GerarSuportes"]
VERTICAL_TOOLS = ["SubidaVertical", "SimbolosVerticais", "DetalharVerticais", "ListaVerticais", "ProjetoPrumadas"]
WIRING_TOOLS = ["InsertWire", "Cabo", "IdentificarFios", "AjustarFiacao", "RotaCircuito", "OcupacaoEletrodutos"]
INFRA_TOOLS = CONDUIT_TOOLS + TRAY_TOOLS + VERTICAL_TOOLS + WIRING_TOOLS
BOARD_SYMBOL_TOOLS = [
    "Ponto_quadro_distribuicao", "Ponto_quadro_comando", "Ponto_quadro_medicao", "Ponto_medicao_agrupada",
    "Ponto_gerador", "Ponto_qta",
]
METERING_TOOLS = ["PlanejarMedicao", "GerarCentroMedicao", "InserirColunaMedicao", "MuralMedicao", "InserirBusway"]
BOARD_DATA_TOOLS = ["GerarPlanilha", "CircuitosQuadro", "AddCircuito", "newSpreadsheet", "BalancearFases",
                    "QuadroCargas", "ComponentesQuadro"]
DIAGRAM_TOOLS = ["GerarUnifilar", "GerarMultifilar", "LegendaUnifilar"]
BOARD_TOOLS = BOARD_DATA_TOOLS + ["MontarCircuitos"] + DIAGRAM_TOOLS
CALC_TOOLS = ["CalcDemanda", "CalcAlimentadores", "CalcGerador", "CalcCurto", "CalcFatorPotencia", "CalcPartidaMotor", "CalcPressurizacao",
              "CalcRecalque"]
DOCUMENT_TOOLS = [
    "LegendaSimbolos",
    "PlanilhaNotas",
    "GerarNotas",
    "GerarQuantitativos",
    "PlanilhaQuantitativos",
    "RevisaoComponentes",
    "GenerateReport",
    "PintarSketches",
]
SHEET_TOOLS = ["FolhasDoProjeto", "Detalhamentos", "DetalheQuadro", "NovaFolha", "InserirNaFolha", "CorteNaFolha",
               "DetalheNaFolha", "OrganizarFolha", "AtualizarFolhas", "FolhaGPU"]
MODEL_3D_TOOLS = ["Gerar3DCompleto", "Quadro3D", "Generate3DSwitches", "Generate3DConduits", "Gerar3D",
                  "Esconder3D", "VistaGPU"]
BIM_EXPORT_TOOLS = ["PropriedadesBIM", "ExportarIFC"]
LIBRARY_TOOLS = ["InsertEquipaments", "InsertComponent", "CreateModel", "ListElements"]

# Só no menu: comandos antigos, incompletos ou de uso raro.
EXTRA_TOOLS = [
    "InsertTugs",
    "InsertOutlet",
    "InsertLighting",
    "ComponentEletric",
    "AddSpreadsheet",
    "NewQuadro",
    "GetSpaces",
    "ReiniciarBancada",
]

# Botões com lista suspensa: ID do grupo -> (legenda, dica, comandos).
# O botão mostra o ícone do último comando usado; a seta abre os demais.
# Os IDs ficam gravados nas barras personalizadas dos usuários: não mude os que já existem.
GROUPS = {
    "Grupo_Projeto": ("Projeto", "Novo projeto, parâmetros, pavimentos e níveis do BIM, cotas e importação de DWG, DXF e do QElectroTech", PROJECT_TOOLS),
    "Grupo_Ambientes": ("Ambientes", "Ambientes nas paredes (como o Room do Revit), separador, ambientes dos espaços e pontos automáticos pela NBR 5410", ROOM_TOOLS),
    "Grupo_Tomadas": ("Tomadas", "Tomadas baixa, média, alta e de piso", OUTLET_TOOLS),
    "Grupo_Energia": ("Energia", "Chuveiro, ar-condicionado, ventilador, exaustor, ponto de força, campainha e cigarra", POWER_TOOLS),
    "Grupo_Iluminacao": ("Iluminação", "Luz de teto, arandela, tubular, embutida, de emergência e o luminotécnico", LIGHTING_TOOLS),
    "Grupo_Interruptores": (
        "Comandos", "Interruptor simples, de 2 e 3 seções, paralelo e intermediário, interruptor com tomada, botão de campainha e fotocélula", SWITCH_TOOLS
    ),
    "Grupo_Circuitos": ("Circuitos", "Definir o circuito dos pontos, ligar interruptores, renumerar as teclas, conferir os circuitos com linhas e identificar os pontos", CIRCUIT_TOOLS),
    "Grupo_Aterramento": (
        "SPDA e aterramento", "Projeto do SPDA pela NBR 5419:2026 (captação, descidas, anel, hastes e caixas de inspeção), "
        "haste, caixa de inspeção, BEP, condutor de cobre nu e resistência de aterramento",
        GROUNDING_TOOLS,
    ),
    "Grupo_Infra": (
        "Eletrodutos", "Eletroduto, caixa de passagem, conexão às caixas, divisão de trecho, altura e descidas",
        CONDUIT_TOOLS,
    ),
    "Grupo_Eletrocalhas": ("Eletrocalhas", "Eletrocalhas e leitos com conexões, e os suportes", TRAY_TOOLS),
    "Grupo_Verticais": (
        "Verticais", "Símbolos e detalhes de subida e descida, lista de verticais e prumadas do edifício",
        VERTICAL_TOOLS,
    ),
    "Grupo_Fiacao": ("Fios e rotas", "Fiação automática (eletrodutos do quadro aos pontos), fiação nos pontos e nos eletrodutos, rota dos circuitos e ocupação dos eletrodutos", WIRING_TOOLS),
    "Grupo_Quadros": ("Quadros", "Quadro de distribuição, de comando, de medição, medição agrupada, gerador e QTA, na planta", BOARD_SYMBOL_TOOLS),
    "Grupo_Medicao": ("Medição", "Centro de medição Enel: planejar, gerar, colunas, mural e busway", METERING_TOOLS),
    "Grupo_DadosQuadro": ("Dados do quadro", "Planilha do quadro, planilha de circuitos, circuito por formulário, balanceamento das fases, quadro de cargas e componentes", BOARD_DATA_TOOLS),
    "Grupo_Diagramas": ("Diagramas", "Diagramas unifilar e multifilar de cada quadro e a legenda do unifilar", DIAGRAM_TOOLS),
    "Grupo_Calculos": ("Cálculos", "Demanda do quadro, alimentadores e queda de tensão total, gerador diesel, curto-circuito, fator de potência, partida de motor, pressurização de escada e bomba de recalque", CALC_TOOLS),
    "Grupo_Documentos": ("Documentos", "Legenda de símbolos, notas, quantitativos (arquivos e planilha), revisão de componentes, relatório em PDF e Sketches em preto", DOCUMENT_TOOLS),
    "Grupo_Folhas": (
        "Folhas", "Folhas de desenho com carimbo: planta, diagramas, cortes e detalhes arrumados na escala",
        SHEET_TOOLS,
    ),
    "Grupo_3D": ("Modelo 3D", "Modelo 3D completo num clique, quadro com os componentes, só caixas e eletrodutos, ou a vista GPU", MODEL_3D_TOOLS),
    "Grupo_BIM": ("BIM e IFC", "Propriedades BIM dos objetos e exportação IFC", BIM_EXPORT_TOOLS),
    "Grupo_Biblioteca": ("Biblioteca", "Equipamentos e componentes da biblioteca; criar e importar modelos", LIBRARY_TOOLS),
}

_tr = QtCore.QT_TRANSLATE_NOOP
ELECTRIC_TOOLBARS = [
    (
        _tr("Workbench", "Planta elétrica"),
        [
            "Grupo_Projeto",
            "Grupo_Ambientes",
            "Grupo_Tomadas",
            "Grupo_Energia",
            "Grupo_Iluminacao",
            "Grupo_Interruptores",
            "Grupo_Circuitos",
            "Grupo_Aterramento",
        ],
    ),
    (
        _tr("Workbench", "Infraestrutura"),
        ["Grupo_Infra", "Grupo_Eletrocalhas", "Grupo_Verticais", "Grupo_Fiacao"],
    ),
    (
        _tr("Workbench", "Quadros e documentos"),
        [
            "Grupo_Quadros",
            "Grupo_Medicao",
            "Grupo_DadosQuadro",
            "MontarCircuitos",
            "Grupo_Diagramas",
            "Grupo_Calculos",
            "Grupo_Documentos",
            "Grupo_Folhas",
        ],
    ),
    (_tr("Workbench", "Modelo e biblioteca"), ["Grupo_3D", "Esconder3D", "Grupo_BIM", "Grupo_Biblioteca", "ApoiarProjeto"]),
]
TOOLBARS = ELECTRIC_TOOLBARS + [
    (_tr("Workbench", "Desenho"), DRAWING_TOOLS),
    (_tr("Workbench", "Modificador"), MODIFY_TOOLS),
    (_tr("Workbench", "Snap"), SNAP_TOOLS),
    (_tr("Workbench", "Arquitetura"), BIM_TOOLS),
]
MENU = "&Elétrica"
MENU_DESENHO = "&Desenho 2D"
# O menu segue a mesma ordem das barras: uma etapa de trabalho por bloco.
MENUS = [
    ([MENU, "Projeto"], PROJECT_TOOLS),
    ([MENU, "Ambientes"], ROOM_TOOLS),
    ([MENU, "Tomadas"], OUTLET_TOOLS),
    ([MENU, "Pontos de energia"], POWER_TOOLS),
    ([MENU, "Iluminação"], LIGHTING_TOOLS),
    ([MENU, "Comandos e campainha"], SWITCH_TOOLS),
    ([MENU, "Circuitos"], CIRCUIT_TOOLS),
    ([MENU, "SPDA e aterramento"], GROUNDING_TOOLS),
    ([MENU, "Alinhar e escalar símbolos"], ALIGN_TOOLS),
    ([MENU, "Eletrodutos"], CONDUIT_TOOLS),
    ([MENU, "Eletrocalhas e leitos"], TRAY_TOOLS),
    ([MENU, "Verticais e prumadas"], VERTICAL_TOOLS),
    ([MENU, "Fiação e ocupação"], WIRING_TOOLS),
    ([MENU, "Quadros na planta"], BOARD_SYMBOL_TOOLS),
    ([MENU, "Centro de medição"], METERING_TOOLS),
    ([MENU, "Quadros e diagramas"], BOARD_TOOLS),
    ([MENU, "Cálculos"], CALC_TOOLS),
    ([MENU, "Documentos"], DOCUMENT_TOOLS),
    ([MENU, "Folhas de desenho"], SHEET_TOOLS),
    ([MENU, "Modelo 3D"], MODEL_3D_TOOLS),
    ([MENU, "BIM e IFC"], BIM_EXPORT_TOOLS),
    ([MENU, "Biblioteca"], LIBRARY_TOOLS),
    ([MENU, "Outros"], EXTRA_TOOLS),
    ([MENU], ["ApoiarProjeto"]),
    ([MENU_DESENHO, "Desenhar e anotar"], DRAWING_TOOLS + DRAWING_EXTRA_TOOLS),
    ([MENU_DESENHO, "Modificar"], MODIFY_TOOLS + MODIFY_EXTRA_TOOLS),
    ([MENU_DESENHO, "Snap"], SNAP_TOOLS + SNAP_EXTRA_TOOLS),
    ([MENU_DESENHO, "Arquitetura"], BIM_TOOLS + BIM_EXTRA_TOOLS),
]

# Barras que mostram a legenda (texto) embaixo de cada ícone.
BARRAS_COM_LEGENDA = [label for label, _ in ELECTRIC_TOOLBARS]
PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"


def _aplicar_legendas(mostrar):
    """Mostra ou esconde o texto dos botões nas barras próprias da bancada.

    Desligue pela preferência booleana ``LegendaBotoes`` em ``PREFERENCIAS``.
    """
    estilo = QtCore.Qt.ToolButtonTextUnderIcon if mostrar else QtCore.Qt.ToolButtonIconOnly
    try:
        for barra in gui.getMainWindow().findChildren(QtWidgets.QToolBar):
            if barra.objectName() in BARRAS_COM_LEGENDA:
                barra.setToolButtonStyle(estilo)
    except Exception as erro:  # a legenda é só estética: nunca impede a ativação
        app.Console.PrintWarning(f"Circuits: não foi possível ajustar as legendas dos botões: {erro}\n")


def _verificar_dependencias():
    try:
        from freecad.Circuits.UI.dialogs import dependencias

        dependencias.perguntar_e_instalar()
    except Exception as erro:  # nunca impede o uso da bancada
        app.Console.PrintWarning(f"Circuits: não foi possível conferir as bibliotecas: {erro}\n")


class CircuitsWorkbench(gui.Workbench):
    """Bancada para a criação e gerenciamento de projetos elétricos."""

    MenuText = QtCore.QCoreApplication.translate("Workbench", "Engenharia")
    ToolTip = QtCore.QCoreApplication.translate(
        "Workbench",
        "Bancada para projetos elétricos residenciais, industriais e comerciais",
    )
    Icon = os.path.join(ICON_PATH, "logo.svg")

    def GetClassName(self):
        return "Gui::PythonWorkbench"

    def Initialize(self):
        """Executada na primeira ativação: registra comandos, toolbars e menus."""
        # Registram os comandos Draft_*/BIM_*/Arch_* usados nas toolbars.
        import bimcommands  # noqa: F401
        import DraftTools  # noqa: F401
        import Arch  # noqa: F401
        import Draft  # noqa: F401

        # Cada módulo registra os próprios comandos ao ser importado.
        from .commands import (  # noqa: F401
            alinhar,
            ambientes,
            aterramento,
            bandejas,
            bim,
            caixa_combinada,
            centro_medicao,
            folhas,
            identificacao,
            pavimentos,
            rede,
            calculos,
            generate_3d,
            gerar_unifilar,
            import_QEletrotech,
            desenhos,
            insert_component,
            new_project,
            paredes,
            pontos,
            projeto_eletrico,
            projeto_quadro,
            prumadas,
            reports,
            tools,
        )

        # Subidas, descidas, rótulos e 3D dos eletrodutos se refazem sozinhos ao mudar a altura.
        try:
            from .UI import observador_verticais

            observador_verticais.instalar()
        except Exception as erro:
            app.Console.PrintWarning(f"Circuits: atualização automática das verticais desligada: {erro}\n")

        # Propriedades BIM (IFC) dos objetos se atualizam quando eles mudam.
        try:
            from .UI import observador_bim

            observador_bim.instalar()
        except Exception as erro:
            app.Console.PrintWarning(f"Circuits: propriedades BIM automáticas desligadas: {erro}\n")

        # Planilhas, diagramas, legenda e folhas criados na raiz vão para a pasta certa do projeto.
        try:
            from .UI import observador_estrutura

            observador_estrutura.instalar()
        except Exception as erro:
            app.Console.PrintWarning(f"Circuits: organização das pastas desligada: {erro}\n")

        # Símbolos das prumadas acompanham o objeto movido ou girado.
        try:
            from .UI import observador_prumadas

            observador_prumadas.instalar()
        except Exception as erro:
            app.Console.PrintWarning(f"Circuits: atualização das prumadas desligada: {erro}\n")

        # Quadro paramétrico: símbolo, planilha, 3D e detalhe do quadro andam juntos.
        try:
            from .UI import observador_quadros

            observador_quadros.instalar()
        except Exception as erro:
            app.Console.PrintWarning(f"Circuits: quadros paramétricos desligados: {erro}\n")

        # Carimbo paramétrico: as folhas acompanham os parâmetros do projeto e as propriedades Carimbo….
        try:
            from .UI import observador_carimbo

            observador_carimbo.instalar()
        except Exception as erro:
            app.Console.PrintWarning(f"Circuits: carimbo paramétrico desligado: {erro}\n")

        # Links da biblioteca: religa os componentes cujo arquivo mudou de pasta, ao abrir o projeto.
        try:
            from .UI import observador_biblioteca

            observador_biblioteca.instalar()
        except Exception as erro:
            app.Console.PrintWarning(f"Circuits: reparo dos links da biblioteca desligado: {erro}\n")

        # Snap especial de ligação: a linha do Draft prende no ponto da caixa dos símbolos.
        try:
            from .UI import snap_conexao, snap_leve

            snap_conexao.instalar()
            snap_leve.instalar(gui.Snapper)  # mais rápido com plantas grandes
        except Exception as erro:
            app.Console.PrintWarning(f"Circuits: snap de ligação desligado: {erro}\n")

        # Os grupos só podem ser registrados depois dos comandos que eles reúnem.
        from .commands import grupos

        grupos.registrar(GROUPS)

        for label, commands in TOOLBARS:
            self.appendToolbar(label, commands)
        for label, commands in MENUS:
            self.appendMenu(label, commands)

        gui.updateGui()

    def Activated(self):
        app.Console.PrintMessage("✓ Bancada Circuits ativada!\n")
        # Oferece instalar o reportlab (relatório e quantitativos em PDF), uma vez por sessão.
        QtCore.QTimer.singleShot(1500, _verificar_dependencias)
        if app.ParamGet(PREFERENCIAS).GetBool("LegendaBotoes", True):
            # As barras só existem depois que o FreeCAD termina de montar a bancada.
            QtCore.QTimer.singleShot(0, lambda: _aplicar_legendas(True))

    def Deactivated(self):
        # Outra bancada pode reutilizar uma barra com o mesmo nome.
        _aplicar_legendas(False)

    def ContextMenu(self, recipient):
        pass


gui.addWorkbench(CircuitsWorkbench())

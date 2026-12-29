"""Comandos utilitários e de desenvolvimento da bancada."""
import importlib
import sys

import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.commands._base import concluido, documento_ou_aviso, padronizar, recursos
from freecad.Circuits.UI import snap_conexao
from freecad.Circuits.services import estilo

_PACOTE = "freecad.Circuits"
_CHAVE_BANCADA = "CircuitsWorkbench"


class GetSpaces:
    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        for obj in doc.Objects:
            App.Console.PrintMessage(f"  → {obj.Label}\n")

    def GetResources(self):
        return recursos(
            "listar_objetos.svg",
            "Listar objetos",
            "Lista no painel de relatório todos os objetos do documento",
        )


class PintarSketches:
    """Pinta de preto todos os Sketches do documento, inclusive os de projetos antigos."""

    def Activated(self):
        doc = documento_ou_aviso()
        if doc:
            concluido("Sketches em preto", f"{estilo.pintar_todos(doc)} Sketch(es) pintado(s) de preto.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "sketches_pretos.svg",
            "Sketches em preto",
            "Pinta de preto as linhas de todos os Sketches do documento (os novos já nascem pretos)",
        )


class SnapComponentes:
    """Liga ou desliga o snap nos símbolos e eletrocalhas; o botão fica pressionado quando ligado."""

    def Activated(self, *_):
        ligado = not snap_conexao.ligado()
        snap_conexao.ligar(ligado)
        # o estado do botão acompanha a preferência também quando o comando não vem do clique
        snap_conexao.acertar_botao("SnapComponentes", ligado)
        concluido("Snap nos componentes", "ligado." if ligado else "desligado (valem só os snaps comuns).")

    def GetResources(self):
        dados = recursos(
            "snap_componentes.svg",
            "Snap nos componentes",
            "Liga ou desliga o snap nos componentes da bancada: a linha prende na caixa das tomadas, luminárias, "
            "interruptores e quadros e na borda das eletrocalhas. Desligado, valem só os outros snaps da barra. "
            "Pode ser usado no meio de uma linha",
        )
        return dict(dados, Checkable=snap_conexao.ligado(), CmdType="NoTransaction")


class ControleSnap:
    """Janela do raio, dos componentes e dos tipos de snap; fica aberta enquanto se desenha."""

    def Activated(self):
        from freecad.Circuits.UI.dialogs import snap_dialog

        snap_dialog.abrir()

    def GetResources(self):
        dados = recursos(
            "controle_snap.svg",
            "Controle do snap",
            "Raio do snap em pixels, em quais componentes a linha prende e quais snaps do desenho estão ligados, "
            "com escolhas prontas. Vale na hora, também no meio de uma linha",
        )
        return dict(dados, CmdType="NoTransaction")


class ReiniciarBancada:
    """Recarrega todo o código da bancada sem fechar o FreeCAD."""

    def Activated(self):
        try:
            for nome in [m for m in sys.modules if m == _PACOTE or m.startswith(_PACOTE + ".")]:
                del sys.modules[nome]

            Gui.removeWorkbench(_CHAVE_BANCADA)
            importlib.import_module(_PACOTE + ".init_gui")
            Gui.activateWorkbench(_CHAVE_BANCADA)
            Gui.updateGui()
            concluido("Reiniciar Bancada", "Bancada recarregada.")
        except Exception as e:
            App.Console.PrintError(f"Erro ao recarregar bancada: {str(e)}\n")

    def GetResources(self):
        return recursos(
            "recompute.svg",
            "Reiniciar Bancada",
            "Recarregar todos os módulos da bancada sem fechar o FreeCAD",
        )


class ApoiarProjeto:
    """Abre a janela com o QR code do LivePix para apoiar o desenvolvimento da bancada."""

    def Activated(self):
        from freecad.Circuits.UI.dialogs.apoiar_dialog import ApoiarDialog
        ApoiarDialog().exec_()

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "apoiar.svg",
            "Apoiar",
            "Apoie o desenvolvimento da bancada Circuits com um Pix pelo LivePix: abre o QR code para escanear "
            "com o celular e o link para o navegador",
        )


Gui.addCommand("GetSpaces", padronizar(GetSpaces(), transacao=False))
Gui.addCommand("ApoiarProjeto", padronizar(ApoiarProjeto(), documento=False, transacao=False))
Gui.addCommand("PintarSketches", padronizar(PintarSketches()))
Gui.addCommand("SnapComponentes", padronizar(SnapComponentes(), documento=False, transacao=False))
Gui.addCommand("ControleSnap", padronizar(ControleSnap(), documento=False, transacao=False))
Gui.addCommand("ReiniciarBancada", padronizar(ReiniciarBancada(), documento=False, transacao=False))

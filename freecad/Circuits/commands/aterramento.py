"""Comandos de aterramento: condutor de cobre nu e cálculo da resistência das hastes."""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.commands._base import concluido, documento_ou_aviso, padronizar, pedir_selecao, recursos
from freecad.Circuits.core import formularios
from freecad.Circuits.core.functions.Predial import aterramento as calculo
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.services import aterramento
from freecad.Circuits.UI.dialogs.calculo_dialog import CalculoDialog


class CondutorAterramento:
    """Marca as linhas selecionadas como condutor de aterramento de cobre nu."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = [obj for obj in Gui.Selection.getSelection() if hasattr(obj, "Points")]
        if not selecao:
            pedir_selecao("Condutor de aterramento", "a linha do caminho do condutor (desenhe-a com a barra Desenho)")
            return
        secao, ok = QtWidgets.QInputDialog.getItem(
            None, "Condutor de aterramento", "Seção do cabo de cobre nu [mm²]:", aterramento.SECOES,
            aterramento.SECOES.index(aterramento.SECAO_PADRAO), False,
        )
        if ok:
            marcadas = aterramento.marcar_condutores(doc, selecao, secao)
            concluido("Condutor de aterramento", f"{marcadas} linha(s) marcada(s) como cabo de cobre nu {secao} mm².")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "condutor_aterramento.svg",
            "Condutor de aterramento",
            "Marca as linhas selecionadas como cabo de cobre nu do aterramento, contado nos quantitativos",
        )


class CalcAterramento:
    """Calcula a resistência de aterramento e o número de hastes."""

    @staticmethod
    def _calcular(dados):
        dados = dict(dados)
        dados.pop("solo")
        resultado = calculo.dimensionar(**dados)
        return resultado, calculo.relatorio(resultado)

    def Activated(self):
        doc = App.ActiveDocument
        texto = "Gravar no projeto" if doc is not None else ""
        dialogo = CalculoDialog("Resistência de aterramento", formularios.ATERRAMENTO, self._calcular, texto,
                                "aterramento")
        if dialogo.exec_() and doc is not None and dialogo.resultado:
            dados = dict(dialogo.get_dados())
            dados.pop("solo", None)
            folha = aterramento.gravar_calculo(doc, dados)
            concluido("Resistência de terra", f"Cálculo de aterramento gravado em \"{folha.Label}\": entra no memorial do "
                                     "relatório.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "calc_aterramento.svg",
            "Resistência de terra",
            "Calcula a resistência das hastes de aterramento em linha e quantas hastes atingem o valor desejado; "
            "gravado no projeto, entra no memorial do relatório",
        )


Gui.addCommand("CondutorAterramento", padronizar(CondutorAterramento()))
Gui.addCommand("CalcAterramento", padronizar(CalcAterramento(), documento=False, transacao=False))

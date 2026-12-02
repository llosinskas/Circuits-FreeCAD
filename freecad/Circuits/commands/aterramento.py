"""Comandos de SPDA e aterramento: projeto do SPDA (NBR 5419), condutor de cobre nu e cálculo da
resistência das hastes."""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, padronizar, pedir_selecao, recursos
from freecad.Circuits.core import formularios
from freecad.Circuits.core.functions.Predial import aterramento as calculo
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.services import aterramento, spda
from freecad.Circuits.UI.dialogs.calculo_dialog import CalculoDialog
from freecad.Circuits.UI.dialogs.spda_dialog import SPDADialog

TITULO_SPDA = "Projeto SPDA"


def _resumo_spda(obj):
    return "\n".join(f"  {linha}" for linha in obj.Resumo)


class ProjetoSPDA:
    """SPDA externo completo (captação, descidas, anel, hastes, caixas de inspeção) a partir do contorno da
    cobertura; com um SPDA (ou um desenho dele) selecionado, edita."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = Gui.Selection.getSelection()
        existente = spda.da_selecao(selecao)
        if existente is not None:
            dialogo = SPDADialog(spda.pontos_do_texto(existente.Contorno),
                                 {nome: getattr(existente, nome) for nome in (
                                     "Classe", "Metodo", "MaterialCondutor", "CotaCobertura", "CotaBase", "AlturaCaptor",
                                     "Minicaptores", "EspacamentoMinicaptores", "Hastes", "ComprimentoHaste",
                                     "AfastamentoAnel", "ProfundidadeAnel", "Resistividade", "Ng", "Localizacao")},
                                 editando=True)
            if not dialogo.exec_():
                return
            doc.openTransaction(TITULO_SPDA)
            try:
                spda.atualizar(doc, existente, dialogo.get_dados())
                doc.commitTransaction()
            except Exception:
                doc.abortTransaction()
                raise
            concluido(TITULO_SPDA, f"SPDA atualizado:\n{_resumo_spda(existente)}", janela=True)
            return
        pontos = spda.contorno(doc, selecao)
        if not pontos:
            pedir_selecao(TITULO_SPDA, "o contorno da cobertura (uma linha fechada, um retângulo ou uma face) ou o "
                                       "edifício",
                          "Sem seleção, a bancada usa o contorno das paredes da bancada BIM, se houver.")
            return
        cobertura, base = spda.cotas_do_projeto(doc)
        dialogo = SPDADialog(pontos, {"CotaCobertura": cobertura, "CotaBase": base})
        if not dialogo.exec_():
            return
        doc.openTransaction(TITULO_SPDA)
        try:
            obj = spda.criar(doc, pontos, dialogo.get_dados())
            doc.commitTransaction()
        except ValueError as erro:
            doc.abortTransaction()
            avisar(TITULO_SPDA, str(erro))
            return
        except Exception:
            doc.abortTransaction()
            raise
        concluido(TITULO_SPDA, f"SPDA criado (captação na cobertura, descidas e aterramento no terreno, pasta SPDA):\n"
                               f"{_resumo_spda(obj)}", janela=True)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "spda.svg",
            TITULO_SPDA,
            "SPDA externo pela NBR 5419: selecione o contorno da cobertura (ou o edifício) e escolha a classe, o "
            "método de captação (malha ou captores pela esfera rolante), o material e o aterramento. Gera a "
            "captação, os terminais aéreos, as descidas, o anel com hastes e caixas de inspeção, em planta e em "
            "3D, com Nd, materiais e memorial. Com um SPDA selecionado, edita",
        )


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


Gui.addCommand("ProjetoSPDA", padronizar(ProjetoSPDA(), transacao=False))
Gui.addCommand("CondutorAterramento", padronizar(CondutorAterramento()))
Gui.addCommand("CalcAterramento", padronizar(CalcAterramento(), documento=False, transacao=False))

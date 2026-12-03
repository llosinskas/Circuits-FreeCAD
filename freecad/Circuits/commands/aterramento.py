"""Comandos de SPDA e aterramento: projeto do SPDA (NBR 5419), condutor de cobre nu e cálculo da
resistência das hastes."""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.commands._base import (avisar, concluido, documento_ou_aviso, padronizar, pedir_selecao,
                                             perguntar, recursos)
from freecad.Circuits.core import formularios
from freecad.Circuits.core import spda as regras_spda
from freecad.Circuits.core.functions.Predial import aterramento as calculo
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.services import aterramento, spda
from freecad.Circuits.UI.dialogs.calculo_dialog import CalculoDialog
from freecad.Circuits.UI.dialogs.spda_dialog import CondutorSPDADialog, SPDADialog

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


class ExplodirSPDA:
    """Troca o SPDA gerado pelos elementos soltos (símbolos e condutores marcados), para editar um a um."""

    TITULO = "Explodir SPDA"

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        obj = spda.da_selecao(Gui.Selection.getSelection())
        if obj is None:
            pedir_selecao(self.TITULO, "o SPDA (ou um desenho dele) gerado pelo Projeto SPDA")
            return
        if not perguntar(self.TITULO, f"Transformar {obj.Label} em elementos soltos?\n\nCaptores, terminais, "
                                      "conectores, descidas, hastes e caixas viram símbolos, e a captação, o anel e "
                                      "as ligações viram linhas marcadas (Condutor SPDA), para mover, apagar e "
                                      "acrescentar um a um. O objeto paramétrico deixa de existir (Desfazer volta)."):
            return
        feito = spda.explodir(doc, obj)
        Gui.Selection.clearSelection()
        concluido(self.TITULO, f"{feito['simbolos']} símbolo(s) e {feito['condutores']} condutor(es) nas pastas SPDA "
                               "e Aterramento da cobertura e do terreno. Os materiais vêm agora dos elementos soltos.",
                  janela=True)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "spda_explodir.svg",
            self.TITULO,
            "Transforma o SPDA gerado pelo Projeto SPDA em elementos soltos: cada captor, terminal aéreo, conector, "
            "descida, haste e caixa vira um símbolo, e a captação, o anel e as ligações viram condutores marcados, "
            "para editar um a um",
        )


class CondutorSPDA:
    """Marca as linhas desenhadas como condutores do SPDA (captação, descida, anel), como o Eletroduto."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = [obj for obj in Gui.Selection.getSelection() if hasattr(obj, "Points")]
        if not selecao:
            pedir_selecao("Condutor SPDA", "as linhas do caminho dos condutores (desenhe-as com a barra Desenho)",
                          "Captação na cobertura, descida na fachada ou anel em volta do edifício, no terreno.")
            return
        atual = next((o for o in selecao if spda.eh_condutor(o)), None)
        dialogo = CondutorSPDADialog(str(atual.FuncaoSPDA) if atual else regras_spda.CAPTACAO,
                                     str(atual.MaterialSPDA) if atual else "Cobre")
        if not dialogo.exec_():
            return
        dados = dialogo.get_dados()
        marcadas, avisos = spda.marcar_condutores(doc, selecao, dados["funcao"], dados["material"], dados["secao"])
        texto = (f"{marcadas} linha(s) marcada(s) como {dados['funcao'].lower()} do SPDA, "
                 f"{regras_spda.material_do_condutor(dados['funcao'], dados['material']).lower()} {dados['secao']} mm².")
        if avisos:
            avisar("Condutor SPDA", texto + "\n\n" + "\n".join(avisos))
        else:
            concluido("Condutor SPDA", texto)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "condutor_spda.svg",
            "Condutor SPDA",
            "Marca as linhas selecionadas como condutores do SPDA (captação, descida, anel de aterramento ou "
            "ligação ao BEP), com material e seção (a mínima da NBR 5419-3 sugerida), tipo de linha por função, "
            "cabo 3D e materiais nos quantitativos",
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
Gui.addCommand("ExplodirSPDA", padronizar(ExplodirSPDA()))
Gui.addCommand("CondutorSPDA", padronizar(CondutorSPDA()))
Gui.addCommand("CondutorAterramento", padronizar(CondutorAterramento()))
Gui.addCommand("CalcAterramento", padronizar(CalcAterramento(), documento=False, transacao=False))

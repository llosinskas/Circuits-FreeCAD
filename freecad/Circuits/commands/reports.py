"""Comando de geração do relatório técnico em PDF."""
import os

import FreeCADGui as Gui

from freecad.Circuits.commands._base import (avisar, concluido, documento_ou_aviso, falhou, padronizar, perguntar,
                                             recursos)
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.UI.dialogs import dependencias
from freecad.Circuits.core import revisao as regras_revisao
from freecad.Circuits.services import quantitativos, revisao
from freecad.Circuits.UI.dialogs.report_dialog import ReportDialog


def _caminho_padrao(doc):
    """Sugere salvar na pasta do projeto, se o documento já estiver salvo."""
    if not doc.FileName:
        return "Relatorio_Projeto.pdf"
    pasta = os.path.dirname(doc.FileName)
    nome = os.path.splitext(os.path.basename(doc.FileName))[0]
    return os.path.join(pasta, f"Relatorio_{nome}.pdf")


class GenerateReport:
    def Activated(self):
        if not dependencias.perguntar_e_instalar("Ele é necessário para gerar o relatório em PDF.", forcar=True):
            return

        doc = documento_ou_aviso()
        if not doc:
            return

        dialog = ReportDialog()
        if not dialog.exec_():
            return
        opcoes = dialog.get_opcoes()

        caminho, _ = QtWidgets.QFileDialog.getSaveFileName(
            None, "Salvar Relatório PDF", _caminho_padrao(doc), "PDF Files (*.pdf)"
        )
        if not caminho:
            return

        from freecad.Circuits.services.pdf_generator import PDFGenerator

        try:
            PDFGenerator(doc, caminho, opcoes).generate()
            concluido("Relatório PDF", f"Relatório gerado em:\n{caminho}", janela=True)
        except Exception as e:
            falhou("Relatório PDF", f"Ocorreu um erro ao gerar o PDF:\n{e}")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "gerarPDF.svg",
            "Relatório PDF",
            "Configura e exporta o relatório técnico do projeto em PDF",
        )


class GerarQuantitativos:
    """Levanta os materiais do projeto e grava a lista em CSV, XLSX e PDF."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        linhas, fiacao = quantitativos.levantar(doc)
        if not linhas:
            avisar("Quantitativos", "Nenhum material encontrado: insira pontos, eletrodutos ou quadros no projeto.")
            return
        caminho, _ = QtWidgets.QFileDialog.getSaveFileName(
            None, "Salvar quantitativos (CSV, XLSX e PDF)", quantitativos.caminho_padrao(doc),
            "Quantitativo (*.csv *.xlsx *.pdf)",
        )
        if not caminho:
            return
        try:
            gravados, avisos = quantitativos.exportar(doc, caminho, linhas, fiacao)
        except OSError as erro:
            falhou("Quantitativos", f"Não foi possível gravar os arquivos:\n{erro}")
            return
        texto = [f"{len(linhas)} item(ns) levantado(s). Arquivos gravados:"] + [f"  {c}" for c in gravados]
        avisos += fiacao["avisos"][:15]
        if len(fiacao["avisos"]) > 15:
            avisos.append(f"... e mais {len(fiacao['avisos']) - 15} aviso(s), listados no PDF.")
        if avisos:
            texto += ["", "Avisos:"] + [f"  {aviso}" for aviso in avisos]
        texto += ["", "Estimativa a partir do desenho: confira antes de comprar."]
        concluido("Quantitativos", "\n".join(texto), janela=True)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "quantitativos.svg",
            "Quantitativos",
            "Levanta pontos, caixas, eletrodutos, verticais, fios e quadros e grava em CSV, XLSX e PDF",
        )


class RevisaoComponentes:
    """Planilha com todos os componentes do projeto e as verificações; o que for editado nela volta aos objetos."""

    TITULO = "Revisão de componentes"

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        mudancas, erros = revisao.pendentes(doc)
        if erros:
            avisar(self.TITULO, "Corrija na planilha antes de aplicar (nada foi gravado):\n\n" + "\n".join(erros[:15])
                   + (f"\n... e mais {len(erros) - 15}" if len(erros) > 15 else ""))
            return
        aplicadas = 0
        if mudancas:
            lista = "\n".join(f"  {nome}: {chave} = {valor}" for nome, chave, valor in mudancas[:12])
            if len(mudancas) > 12:
                lista += f"\n  ... e mais {len(mudancas) - 12}"
            if perguntar(self.TITULO, f"A planilha tem {len(mudancas)} alteração(ões):\n{lista}\n\nSim leva as "
                                      "alterações aos componentes; Não as descarta e relê o projeto."):
                aplicadas = revisao.aplicar(doc, mudancas)
        folha, lista_componentes = revisao.gerar(doc)
        total, com_aviso, por_grupo = regras_revisao.resumo(lista_componentes)
        if not total:
            avisar(self.TITULO, "Nenhum componente no projeto: insira pontos, eletrodutos ou eletrocalhas na planta.")
            return
        grupos = ", ".join(f"{g}: {n}" for g, n in por_grupo.items())
        texto = (f"{aplicadas} alteração(ões) aplicada(s).\n" if aplicadas else "") + (
            f"{total} componente(s) na planilha {folha.Label} ({grupos}); {com_aviso} com verificação (coluna "
            "Verificação em vermelho). Edite as colunas em amarelo e clique de novo para aplicar.")
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(folha)
        concluido(self.TITULO, texto, janela=True)

    def GetResources(self):
        return recursos(
            "revisao_componentes.svg",
            self.TITULO,
            "Cria ou atualiza a planilha com todos os componentes do projeto (pavimento, tipo, quadro, circuito, "
            "comando, potência, tensão, altura, posição) e as verificações (sem circuito, sem comando, fora de "
            "pavimento, símbolos sobrepostos...). Edite as colunas em amarelo e clique de novo para levar as "
            "mudanças aos objetos",
        )


class PlanilhaQuantitativos:
    """Planilha de quantitativos dentro do projeto, total e por pavimento."""

    TITULO = "Planilha quantitativos"

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        folha, linhas = quantitativos.gravar_planilha(doc)
        if not linhas:
            avisar(self.TITULO, "Nenhum material no projeto ainda: insira pontos, eletrodutos ou quadros na planta.")
            return
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(folha)
        concluido(self.TITULO, f"{len(linhas)} item(ns) na planilha {folha.Label}, com o total e cada pavimento. "
                               "Clique de novo para atualizar depois de mudar o projeto.")

    def GetResources(self):
        return recursos(
            "planilha_quantitativos.svg",
            self.TITULO,
            "Cria ou atualiza, dentro do projeto, a planilha Quantitativos com os materiais (o mesmo levantamento do "
            "botão Quantitativos): o total por grupo e o de cada pavimento",
        )


Gui.addCommand("RevisaoComponentes", padronizar(RevisaoComponentes()))
Gui.addCommand("PlanilhaQuantitativos", padronizar(PlanilhaQuantitativos()))
Gui.addCommand("GenerateReport", padronizar(GenerateReport(), transacao=False))
Gui.addCommand("GerarQuantitativos", padronizar(GerarQuantitativos(), transacao=False))

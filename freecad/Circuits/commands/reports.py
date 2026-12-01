"""Comando de geração do relatório técnico em PDF."""
import os

import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, falhou, padronizar, recursos
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.UI.dialogs import dependencias
from freecad.Circuits.services import quantitativos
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


Gui.addCommand("GenerateReport", padronizar(GenerateReport(), transacao=False))
Gui.addCommand("GerarQuantitativos", padronizar(GerarQuantitativos(), transacao=False))

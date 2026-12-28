"""Comando Paredes por sketch: paredes paramétricas da bancada BIM desenhadas no Sketcher."""
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, padronizar, recursos
from freecad.Circuits.services import paredes, pavimentos
from freecad.Circuits.UI.dialogs.paredes_sketch_dialog import ParedesSketchDialog
from freecad.Circuits.UI.edicao_sketch import EdicaoSketch
from freecad.Circuits.services.transacao import apagar


class ParedesSketch:
    """Desenha as paredes num Sketch; com a parede (ou o Sketch dela) selecionada, edita as medidas."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = Gui.Selection.getSelection()
        sketch = paredes.sketch_da_selecao(selecao)
        if sketch is not None and paredes.paredes_do_sketch(sketch):
            EdicaoSketch(sketch, self._editado).iniciar()
            return
        pavimento = pavimentos.pavimento_para_insercao(doc, selecao)
        dialogo = ParedesSketchDialog(pavimento.Label, paredes.ESPESSURA_MM, pavimentos.altura(pavimento),
                                      paredes.ALINHAMENTOS, desenhar=sketch is None)
        if not dialogo.exec_():
            return
        dados = dialogo.get_dados()
        if sketch is not None:
            self._gerar(sketch, pavimento, dados)
            return
        doc.openTransaction("Sketch das paredes")
        try:
            sketch = paredes.criar_sketch(doc, pavimento)
            doc.recompute()
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        EdicaoSketch(sketch, lambda desenhado: self._desenhado(desenhado, pavimento, dados)).iniciar()

    def _desenhado(self, sketch, pavimento, dados):
        if not paredes.tem_linhas(sketch):
            apagar(sketch.Document, sketch.Name)  # fechado sem desenhar nada
            concluido("Paredes por sketch", "nada desenhado; o Sketch vazio foi apagado.")
            return
        self._gerar(sketch, pavimento, dados)

    def _gerar(self, sketch, pavimento, dados):
        doc = sketch.Document
        doc.openTransaction("Paredes por sketch")
        try:
            parede = paredes.criar_paredes(doc, sketch, pavimento, **dados)
            doc.commitTransaction()
        except ValueError as erro:
            doc.abortTransaction()
            avisar("Paredes por sketch", f"{erro}\n\nO Sketch ficou no projeto: selecione-o e clique de novo no "
                                         "botão depois de corrigir.")
            return
        except Exception:
            doc.abortTransaction()
            raise
        Gui.Selection.clearSelection()
        concluido("Paredes por sketch", f"{parede.Label} criada em {pavimento.Label}. Para mudar as medidas, "
                                        "selecione a parede e clique de novo no botão.")

    def _editado(self, sketch):
        sketch.ViewObject.Visibility = False  # volta a mostrar só a parede
        sketch.Document.recompute()
        concluido("Paredes por sketch", "paredes atualizadas pelo Sketch.")

    def GetResources(self):
        return recursos(
            "paredes_sketch.svg",
            "Paredes por sketch",
            "Desenha as paredes num Sketch paramétrico: cada linha, arco ou círculo vira parede, e mudar uma cota "
            "refaz as paredes. Com a parede selecionada, abre o Sketch dela para editar; com um Sketch seu "
            "selecionado, gera as paredes dele",
        )


Gui.addCommand("ParedesSketch", padronizar(ParedesSketch(), transacao=False))

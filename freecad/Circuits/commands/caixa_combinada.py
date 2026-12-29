"""Comando do interruptor com tomadas na mesma caixa."""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, padronizar, recursos
from freecad.Circuits.qt import QtCore
from freecad.Circuits.services import alinhamento, caixa_combinada, pavimentos
from freecad.Circuits.UI.dialogs.caixa_combinada_dialog import CaixaCombinadaDialog
from freecad.Circuits.UI.dialogs.ComponentInserter import ComponentInsertionMode

TITULO = "Interruptor + tomada"


class InsertCaixaCombinada:
    """Insere interruptor e tomadas na mesma caixa; com um interruptor selecionado, muda a caixa dele; com um
    interruptor e uma tomada, junta os dois."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        try:
            interruptor, tomada = caixa_combinada.da_selecao(Gui.Selection.getSelection())
            if tomada is not None:
                caixa_combinada.juntar(doc, interruptor, tomada)
                concluido(TITULO, f"{tomada.Label} está na caixa de {interruptor.Label}, no circuito {tomada.Circuito}.")
                return
            if interruptor is not None:
                self._mudar(doc, interruptor)
                return
        except ValueError as erro:
            avisar(TITULO, str(erro))
            return
        dialogo = CaixaCombinadaDialog(caixa_combinada.iniciais(doc), TITULO)
        if dialogo.exec_():
            self._inserir(dialogo.get_dados())

    @staticmethod
    def _mudar(doc, interruptor):
        dados = caixa_combinada.ler(interruptor)
        if not dados["tomadas"]:  # interruptor sozinho: sugere acrescentar uma tomada
            sugestao = caixa_combinada.iniciais(doc)
            dados.update(tomadas=1, potencia=sugestao["potencia"], circuito_tomadas=sugestao["circuito_tomadas"])
        dialogo = CaixaCombinadaDialog(dados, TITULO, editar=True)
        if dialogo.exec_():
            caixa_combinada.mudar(doc, interruptor, dialogo.get_dados())
            concluido(TITULO, f"Caixa de {interruptor.Label} atualizada.")

    def _inserir(self, dados):
        """Cria a caixa e a posiciona com o mouse; o clique fixa e começa a próxima igual, até ESC."""
        doc = App.activeDocument()
        if doc is None:
            return
        pavimento = pavimentos.pavimento_para_insercao(doc, Gui.Selection.getSelection())
        interruptor, tomada = caixa_combinada.criar(doc, dados, pavimento)
        concluido(TITULO, "Clique na parede para posicionar a caixa.")
        ComponentInsertionMode(
            interruptor,
            ao_fixar=lambda: QtCore.QTimer.singleShot(0, lambda: self._inserir(dados)),
            cota=pavimentos.cota_no_desenho(doc, interruptor, pavimento),
            referencias=alinhamento.posicoes_dos_simbolos(doc, exceto=[interruptor, tomada]),
            acompanhantes=[tomada],
        ).start()

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "interruptor_tomada.svg",
            TITULO,
            "Interruptor e tomadas na mesma caixa, cada um no seu circuito. Com um interruptor selecionado, "
            "acrescenta, muda ou retira as tomadas; com um interruptor e uma tomada, junta os dois na caixa",
        )


Gui.addCommand("InsertCaixaCombinada", padronizar(InsertCaixaCombinada(), transacao=False))

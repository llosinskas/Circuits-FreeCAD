"""Comandos para dar circuito e comando de interruptor aos pontos da planta."""
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, padronizar, pedir_selecao, recursos
from freecad.Circuits.core.identificacao import proximo_circuito
from freecad.Circuits.services import conferencia, identificacao, planilhas
from freecad.Circuits.UI.dialogs.circuito_dialog import DefinirCircuitoDialog, TeclaDialog


class DefinirCircuito:
    """Grava o mesmo circuito (e quadro) em todos os pontos selecionados."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = [obj for obj in Gui.Selection.getSelection() if identificacao.tem_circuito(obj)]
        if not selecao:
            pedir_selecao("Definir circuito", "na planta os pontos que vão para o mesmo circuito (Ctrl + clique)")
            return

        existentes = identificacao.circuitos_existentes(doc)
        atuais = {str(obj.Circuito) for obj in selecao}
        # Pontos que já estão juntos em um circuito: sugere o mesmo; misturados: sugere um novo.
        sugestao = atuais.pop() if len(atuais) == 1 else proximo_circuito(existentes)
        quadros = [quadro.Label for quadro in planilhas.listar_quadros(doc)]
        dialog = DefinirCircuitoDialog(len(selecao), existentes, sugestao, quadros)
        if not dialog.exec_():
            return
        dados = dialog.get_dados()
        if not dados["circuito"]:
            avisar("Definir circuito", "Informe o número do circuito.")
            return
        alterados = identificacao.definir_circuito(doc, selecao, dados["circuito"], dados["quadro"],
                                                   dados.get("dr"))
        if alterados < len(selecao):
            concluido("Definir circuito", f"{alterados} de {len(selecao)} ponto(s) alterado(s). As tomadas TUG só aceitam circuito numérico.")

    def IsActive(self):
        return True

    def GetResources(self):
        dados = recursos(
            "definir_circuito.svg",
            "Definir circuito",
            "Coloca os pontos selecionados no mesmo circuito e, se quiser, no mesmo quadro, com ou sem DR",
        )
        dados["Accel"] = "C, C"
        return dados


class LigarInterruptor:
    """Liga os interruptores selecionados aos pontos de luz selecionados."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        try:
            selecao, escolha = Gui.Selection.getSelection(), {}
            teclas = identificacao.teclas_do_interruptor(doc, selecao)
            if teclas:
                dialog = TeclaDialog(teclas)
                if not dialog.exec_():
                    return
                escolha = dialog.get_dados()
            comando = identificacao.ligar_interruptor(doc, selecao, **escolha)
        except ValueError as erro:
            avisar("Ligar interruptor", str(erro))
            return
        Gui.getMainWindow().statusBar().showMessage(f"Interruptor ligado aos pontos de luz pelo comando '{comando}'.", 8000)

    def IsActive(self):
        return True

    def GetResources(self):
        dados = recursos(
            "ligar_interruptor.svg",
            "Ligar interruptor",
            "Dá a mesma letra de comando ao interruptor e aos pontos de luz selecionados. "
            "No interruptor de mais de uma seção, pergunta qual tecla comanda as luzes",
        )
        dados["Accel"] = "C, I"
        return dados


class IdentificarPontos:
    """Escreve o circuito, o comando e a potência nos símbolos, e os cabos com a seção nos eletrodutos."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        pontos, trechos = identificacao.identificar(doc)
        if not pontos:
            avisar("Identificar pontos", "Nenhum ponto elétrico na planta.")
        elif not trechos:
            concluido("Identificar pontos", f"{pontos} símbolo(s). Os cabos e a seção aparecem nos eletrodutos: "
                      "desenhe-os, ou use a Fiação automática, e clique de novo.")
        else:
            concluido("Identificar pontos", f"{pontos} símbolo(s) com o circuito e {trechos} trecho(s) de eletroduto com os cabos.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "identificar_pontos.svg",
            "Identificar pontos",
            "Escreve o circuito, o comando e a potência em cada símbolo (nas luminárias, dentro do círculo) e os cabos, "
            "com a seção e o circuito, em cada eletroduto. Repetir refaz",
        )


class ConferirCircuitos:
    """Liga com linhas coloridas os elementos de cada circuito, para conferir a planta; outro clique apaga."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        titulo = "Conferir circuitos"
        filtro = conferencia.filtro_da_selecao(doc, Gui.Selection.getSelection())
        if filtro is None and conferencia.remover(doc):
            concluido(titulo, "linhas de conferência apagadas.")
            return
        resultado = conferencia.conferir(doc, filtro)
        if not resultado["elementos"]:
            avisar(titulo, "Nenhum ponto elétrico na planta. Insira os pontos e defina os circuitos deles.")
            return
        if not resultado["desenhou"]:
            onde = " e ".join(filtro["pavimentos"]) or "o que foi selecionado"
            avisar(titulo, f"Nenhum ponto elétrico para conferir em {onde}.")
            return
        Gui.Selection.clearSelection()  # para o próximo clique apagar as linhas
        ligados = "1 circuito ligado" if resultado["quantidade"] == 1 else f"{resultado['quantidade']} circuitos ligados"
        linhas = [f"{ligados} ({resultado['circuitos']})." if resultado["quantidade"] else
                  "Nenhum elemento com circuito: use Definir circuito nos pontos."]
        if resultado["escondidos"]:
            linhas.append(f"Pavimentos escondidos, não desenhados: {', '.join(resultado['escondidos'])}.")
        if resultado["pendencias"]:
            linhas += ["", "Confira:"] + [f"- {texto}" for texto in resultado["pendencias"]]
        linhas += ["", "Clique de novo no botão para apagar as linhas."]
        concluido(titulo, "\n".join(linhas), janela=bool(resultado["pendencias"]))

    def GetResources(self):
        dados = recursos(
            "conferir_circuitos.svg",
            "Conferir circuitos",
            "Liga com linhas coloridas, a partir do quadro, os elementos do mesmo circuito, e marca em vermelho os "
            "que estão sem circuito. Com pontos, um quadro ou um pavimento selecionados, só os deles. "
            "Clique de novo, sem seleção, para apagar as linhas",
        )
        dados["Accel"] = "C, F"
        return dados


Gui.addCommand("DefinirCircuito", padronizar(DefinirCircuito()))
Gui.addCommand("LigarInterruptor", padronizar(LigarInterruptor()))
Gui.addCommand("IdentificarPontos", padronizar(IdentificarPontos()))
Gui.addCommand("ConferirCircuitos", padronizar(ConferirCircuitos()))

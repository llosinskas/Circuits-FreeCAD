"""Comandos da rede de eletrodutos: encaixe nas caixas, verticais, rota dos circuitos e ocupação."""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, padronizar, pedir_selecao, perguntar, recursos
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.services import eletrodutos_planta, fiacao_planta, rede, roteamento, verticais
from freecad.Circuits.services.transacao import transacao
from freecad.Circuits.UI.ajuste_fiacao import ModoAjusteFiacao
from freecad.Circuits.UI.dialogs.descidas_dialog import CAIXA, DescidasDialog


class ConectarEletrodutos:
    """Marca as linhas selecionadas como eletrodutos e prende os vértices delas nas caixas próximas."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = Gui.Selection.getSelection()
        if not selecao and not rede.listar_eletrodutos(doc):
            pedir_selecao("Conectar às caixas", "as linhas dos eletrodutos (desenhe-as com o botão Eletroduto)")
            return
        tratados, ligadas, soltas = rede.conectar(doc, selecao)
        linhas = [f"{tratados} eletroduto(s) conectado(s); {ligadas} caixa(s) encaixada(s)."]
        if soltas:
            linhas += ["", "Pontos com circuito ainda sem eletroduto:"] + [f"  {nome}" for nome in soltas[:20]]
            if len(soltas) > 20:
                linhas.append(f"  ... e mais {len(soltas) - 20}")
        concluido("Conectar às caixas", "\n".join(linhas), janela=True)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "conectar_caixas.svg",
            "Conectar às caixas",
            "Prende os vértices dos eletrodutos selecionados (ou de todos) nas caixas próximas (10 cm; muda em "
            "Parâmetros do projeto, Raio de encaixe)",
        )


class ListaVerticais:
    """Grava no documento a planilha com as verticais de cada caixa."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        fiacao = rede.analisar(doc)
        if not fiacao["verticais"]:
            avisar("Lista de verticais", "Nenhuma vertical: conecte os eletrodutos às caixas (botão Conectar às caixas) primeiro.")
            return
        planilha = rede.gravar_planilha_verticais(doc, fiacao["verticais"])
        total = sum(v["comprimento"] for v in fiacao["verticais"])
        concluido("Lista de verticais", f"{len(fiacao['verticais'])} vertical(is), {total:.2f} m no total, na planilha '{planilha.Label}'.")
        try:
            planilha.ViewObject.doubleClicked()
        except Exception:
            pass

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "verticais.svg",
            "Lista de verticais",
            "Lista as descidas e subidas de eletroduto até cada caixa, com altura e comprimento",
        )


class SimbolosVerticais:
    """Desenha na planta os símbolos de subida e descida de eletrodutos e eletrocalhas."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        quantidade = verticais.desenhar_simbolos(doc)
        if not quantidade:
            avisar("Subidas e descidas", "Nenhuma vertical encontrada: conecte os eletrodutos às caixas, desenhe eletrodutos em alturas "
                "diferentes que se encontram ou eletrocalhas em alturas diferentes.")
            return
        concluido("Subidas e descidas", f"{quantidade} símbolo(s) de subida e descida desenhado(s) na planta.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "subidas_descidas.svg",
            "Subidas e descidas",
            "Símbolos de subida e descida na planta: eletroduto até as caixas, entre alturas diferentes "
            "(teto e piso) e eletrocalhas verticais, com diâmetro ou seção e comprimento",
        )


class DetalharVerticais:
    """Desenha um detalhe em elevação de cada tipo de vertical (V1, V2...)."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        quantidade = verticais.desenhar_detalhes(doc)
        if not quantidade:
            avisar("Detalhar verticais", "Nenhuma vertical de eletroduto ou eletrocalha.")
            return
        concluido("Detalhar verticais", f"{quantidade} detalhe(s) de verticais desenhado(s) ao lado da planta.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "detalhe_verticais.svg",
            "Detalhar verticais",
            "Detalhe em elevação de cada tipo de vertical de eletroduto e eletrocalha: piso, laje, alturas, "
            "curvas, caixa e quantidade",
        )


class EditarDescidas:
    """Lista as subidas e descidas entre eletrodutos de alturas diferentes para mudar alturas ou pôr caixa."""

    TITULO = "Editar descidas"

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        descidas = eletrodutos_planta.descidas(doc)
        if not descidas:
            avisar("Editar descidas", "Nenhuma descida: ligue dois eletrodutos de alturas diferentes no mesmo ponto da planta "
                "(ex.: um no teto e outro no piso), ou um eletroduto à caixa de um símbolo em outra altura, "
                "e marque-os com o botão Eletroduto.")
            return

        def selecionar(indice):
            Gui.Selection.clearSelection()
            for braco in descidas[indice][1]["bracos"]:
                obj = doc.getObject(braco["nome"])
                if obj is not None:
                    Gui.Selection.addSelection(obj)

        dialogo = DescidasDialog(descidas, selecionar)
        if not dialogo.exec_():
            return
        mudancas = dialogo.get_dados()
        if not mudancas:
            return
        doc.openTransaction(self.TITULO)
        try:
            alterados, caixas = 0, 0
            for mudanca in mudancas:
                pav, descida = descidas[mudanca["indice"]]
                alterados += len(eletrodutos_planta.editar_descida(doc, descida, mudanca["de"], mudanca["ate"]))
                if mudanca["forma"] == CAIXA and eletrodutos_planta.caixa_na_descida(doc, pav, descida):
                    caixas += 1
            if caixas:
                rede.conectar(doc)
            refez_3d, refez_simbolos = eletrodutos_planta.atualizar_depois_de_editar(doc)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        extras = [texto for feito, texto in ((refez_3d, "3D refeito"), (refez_simbolos, "símbolos refeitos")) if feito]
        concluido("Editar descidas", f"{alterados} eletroduto(s) com altura nova, {caixas} caixa(s) de passagem"
                                 f"{'; ' + ', '.join(extras) if extras else ''}.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "editar_descidas.svg",
            "Editar descidas",
            "Lista as subidas e descidas entre eletrodutos de alturas diferentes: muda a altura de cima e de "
            "baixo, ou troca as curvas por uma caixa de passagem. Refaz o 3D e os símbolos que já existirem",
        )



class RotaCircuito:
    """Seleciona os eletrodutos e eletrocalhas por onde passa o cabo do circuito, do quadro aos pontos."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = Gui.Selection.getSelection()
        rotas = roteamento.rotas_dos_objetos(doc, selecao)
        if not rotas:
            avisar("Rota do circuito", "Nenhum circuito chega ao quadro pela rede. Defina os circuitos dos pontos e conecte os "
                "eletrodutos às caixas (botão Conectar às caixas).")
            return
        if not selecao and len(rotas) > 1:
            nomes = [r["rotulo"] + (f" ({r['pavimento']})" if r.get("pavimento") else "") for r in rotas]
            escolha, ok = QtWidgets.QInputDialog.getItem(None, "Rota do circuito", "Circuito:", nomes, 0, False)
            if not ok:
                return
            rotas = [rotas[nomes.index(escolha)]]
        Gui.Selection.clearSelection()
        for rota in rotas:
            for nome in rota["objetos"]:
                obj = doc.getObject(nome)
                if obj is not None:
                    Gui.Selection.addSelection(obj)
        texto = "\n\n".join(roteamento.descrever(doc, rota) for rota in rotas[:15])
        if len(rotas) > 15:
            texto += f"\n\n... e mais {len(rotas) - 15} circuito(s)"
        concluido("Rota do circuito", texto, janela=True)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "rota_circuito.svg",
            "Rota do circuito",
            "Mostra e seleciona os eletrodutos e eletrocalhas por onde passa o cabo do circuito até o quadro. "
            "Selecione pontos, um quadro ou um eletroduto (os circuitos que passam nele), ou nada para escolher",
        )


class OcupacaoEletrodutos:
    """Conta os cabos de cada trecho pela rota dos circuitos e confere o diâmetro pela taxa de ocupação."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        dados = roteamento.ocupacao(doc)
        if not dados["eletrodutos"] and not dados["bandejas"]:
            avisar("Ocupação eletrodutos", "Nenhum eletroduto com circuito: desenhe e conecte os eletrodutos às caixas primeiro.")
            return
        planilha = roteamento.gravar_planilha(doc, dados)
        pequenos = [e for e in dados["eletrodutos"] if e["pequeno"]]
        linhas = [f"{len(dados['eletrodutos'])} eletroduto(s) e {len(dados['bandejas'])} eletrocalha(s) na "
                  f"planilha '{planilha.Label}'."]
        if not pequenos:
            concluido("Ocupação eletrodutos", "\n".join(linhas + ["", "Todos os eletrodutos comportam os cabos."]), janela=True)
            return
        linhas += ["", "Acima da taxa de ocupação (NBR 5410, 6.2.11.1.6):"] + [
            f"  {e['nome']}: Ø{e['diametro']} → Ø{e['minimo'] or '?'} ({e['cabos']} cabos, {e['taxa']:.0%})"
            for e in pequenos[:20]]
        if len(pequenos) > 20:
            linhas.append(f"  ... e mais {len(pequenos) - 20}")
        linhas += ["", "Aumentar o diâmetro desses eletrodutos para o sugerido?"]
        if not perguntar("Ocupação eletrodutos", "\n".join(linhas)):
            Gui.Selection.clearSelection()
            for e in pequenos:
                obj = doc.getObject(e["objeto"])
                if obj is not None:
                    Gui.Selection.addSelection(obj)
            return
        doc.openTransaction("Diâmetro dos eletrodutos pela ocupação")
        try:
            trocados = roteamento.aplicar_diametros(doc, dados)
            try:
                eletrodutos_planta.anotar(doc)
            except Exception as erro:
                App.Console.PrintWarning(f"Rótulos dos eletrodutos não atualizados: {erro}\n")
            roteamento.gravar_planilha(doc, roteamento.ocupacao(doc))
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        concluido("Ocupação eletrodutos", "".join(f"{nome}: Ø{de} → Ø{para}\n" for nome, de, para in trocados))

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "ocupacao_eletrodutos.svg",
            "Ocupação eletrodutos",
            "Segue os cabos de cada circuito até o quadro, conta os condutores em cada eletroduto e "
            "eletrocalha e sugere o diâmetro pela taxa de ocupação (53 %, 31 %, 40 %)",
        )


class IdentificarFios:
    """Desenha em cada eletroduto as marcas dos fios que passam nele, separadas por circuito, com o número."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        doc.openTransaction("Fiação nos eletrodutos")
        try:
            total = roteamento.identificar_fios(doc)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        if not total:
            avisar("Fiação nos eletrodutos",
                   "Nenhum trecho com fios: defina os circuitos dos pontos e conecte os eletrodutos às caixas.")
            return
        concluido("Fiação nos eletrodutos", f"{total} trecho(s) com a fiação, na pasta Fiação de cada pavimento.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "fios_trecho.svg",
            "Fiação nos eletrodutos",
            "Desenha em cada eletroduto as marcas dos fios que passam nele (fase, neutro, retorno e terra), "
            "separadas por circuito, com o número e a seção (C1, #2,5). Onde não cabem, numa linha de chamada. "
            "Na eletrocalha, escreve os circuitos. Repetir refaz",
        )


class AjustarFiacao:
    """Muda de lugar, com o mouse, a fiação que está na frente de outra coisa."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        titulo = "Ajustar fiação"
        desenhos = [o for o in doc.Objects if hasattr(o, fiacao_planta.MARCA_FIOS)]
        if not desenhos:
            avisar(titulo, "Não há fiação nos eletrodutos. Clique antes em Fiação nos eletrodutos.")
            return
        if not hasattr(Gui.ActiveDocument.ActiveView, "addEventCallback"):
            avisar(titulo, "Abra a vista da planta (a aba do projeto, não a da folha) e clique de novo.")
            return
        escolhidos = {o.Name for o in Gui.Selection.getSelection()}
        if not all(map(fiacao_planta.eh_ajustavel, desenhos)):  # de versão anterior: traços e textos separados
            escolhidos |= {o.fios_trecho for o in desenhos if o.Name in escolhidos}
            with transacao(doc, "Fiação nos eletrodutos"):
                roteamento.identificar_fios(doc)
        primeiro = next((o for o in doc.Objects if fiacao_planta.eh_ajustavel(o)
                         and escolhidos & {o.Name, o.fios_trecho}), None)
        ModoAjusteFiacao(doc, primeiro).start()

    def IsActive(self):
        return True

    def GetResources(self):
        dados = recursos(
            "ajustar_fiacao.svg",
            "Ajustar fiação",
            "Tira da frente a fiação dos eletrodutos: clique nela, leve ao lugar novo e clique de novo (R gira, "
            "V volta ao automático, ESC termina). A linha de chamada até o eletroduto é refeita, e o lugar fica "
            "guardado. Nas folhas já montadas, use depois Atualizar folhas",
        )
        dados["Accel"] = "A, F"
        return dados


class MudarAltura:
    """Muda a altura de um eletroduto inteiro, de trechos ou a partir de um vértice (offset do Revit)."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        escolhas = [s for s in Gui.Selection.getSelectionEx() if rede.eh_eletroduto(s.Object)
                    and len(getattr(s.Object, "Points", [])) >= 2]
        if not escolhas:
            pedir_selecao("Mudar altura", "um eletroduto (ele inteiro), um ou mais trechos dele, ou um vértice",
                          "Com um vértice, a altura muda dali até a ponta, e ali o eletroduto sobe ou desce, com as "
                          "curvas e o símbolo na planta. Para mudar no meio de um trecho, crie antes um vértice "
                          "(Dividir trecho).")
            return
        atual = rede.alturas_do_eletroduto(escolhas[0].Object)[0] / 1000.0
        altura, ok = QtWidgets.QInputDialog.getDouble(
            None, "Mudar altura", "Altura do piso até o eletroduto [m]:", atual, -5.0, 100.0, 2)
        if not ok:
            return
        sentido = "fim"
        if any(self._partes(s)[1] for s in escolhas):
            opcoes = ["Do vértice até o fim do eletroduto", "Do início do eletroduto até o vértice"]
            escolha, ok = QtWidgets.QInputDialog.getItem(None, "Mudar altura", "Mudar a altura:", opcoes, 0, False)
            if not ok:
                return
            sentido = "fim" if escolha == opcoes[0] else "inicio"
        doc.openTransaction("Mudar altura do eletroduto")
        try:
            for item in escolhas:
                arestas, vertices = self._partes(item)
                eletrodutos_planta.mudar_altura(item.Object, altura * 1000.0, arestas, vertices, sentido)
            eletrodutos_planta.atualizar_depois_de_editar(doc, sempre=True)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise

    @staticmethod
    def _partes(item):
        """(meios das arestas, vértices) selecionados no eletroduto, em planta."""
        arestas, vertices = [], []
        for nome, forma in zip(item.SubElementNames, item.SubObjects):
            if nome.startswith("Edge"):
                meio = forma.valueAt((forma.FirstParameter + forma.LastParameter) / 2.0)
                arestas.append((meio.x, meio.y))
            elif nome.startswith("Vertex"):
                vertices.append((forma.Point.x, forma.Point.y))
        return arestas, vertices

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "mudar_altura.svg",
            "Mudar altura",
            "Muda a altura do eletroduto selecionado, dos trechos selecionados ou do vértice selecionado até a "
            "ponta. Onde a altura muda, o eletroduto sobe ou desce com curvas, símbolo na planta e 3D, como no Revit",
        )


Gui.addCommand("ConectarEletrodutos", padronizar(ConectarEletrodutos()))
Gui.addCommand("EditarDescidas", padronizar(EditarDescidas(), transacao=False))
Gui.addCommand("ListaVerticais", padronizar(ListaVerticais()))
Gui.addCommand("SimbolosVerticais", padronizar(SimbolosVerticais()))
Gui.addCommand("DetalharVerticais", padronizar(DetalharVerticais()))
Gui.addCommand("RotaCircuito", padronizar(RotaCircuito(), transacao=False))
Gui.addCommand("OcupacaoEletrodutos", padronizar(OcupacaoEletrodutos(), transacao=False))
Gui.addCommand("IdentificarFios", padronizar(IdentificarFios(), transacao=False))
Gui.addCommand("AjustarFiacao", padronizar(AjustarFiacao(), transacao=False))
Gui.addCommand("MudarAltura", padronizar(MudarAltura(), transacao=False))

"""Comandos para inserir componentes e elementos no projeto."""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits import ELECTRIC_LIBRARY_PATH, LIBRARY_PATH
from freecad.Circuits.commands._base import (avisar, concluido, documento_ou_aviso, falhou, padronizar, perguntar,
                                              recursos)
from freecad.Circuits.objects.lighting import create_lighting
from freecad.Circuits.objects.outlet import create_outlet
from freecad.Circuits.objects.switch import create_switch
from freecad.Circuits.qt import QtCore
from freecad.Circuits.services import (alinhamento, biblioteca, eletrodutos, eletrodutos_planta, identificacao,
                                       parametros, pavimentos, rede, tensao, tracado, verticais)
from freecad.Circuits.services.tomadas import criar_tug
from freecad.Circuits.UI.dialogs.ComponentInserter import ComponentInsertionMode
from freecad.Circuits.UI.dialogs.ComponentSelectorDialog import ComponentSelectorDialog
from freecad.Circuits.UI.dialogs.eletroduto_dialog import EletrodutoDialog


def _posicionar_com_mouse(obj, mensagem, ao_fixar=None, cota=0.0, titulo="Inserir"):
    """Posiciona um símbolo 2D na planta, na cota dada, com alinhamento aos símbolos vizinhos."""
    concluido(titulo, f"{mensagem} Clique na planta para posicionar.")
    ComponentInsertionMode(
        obj,
        ao_fixar=ao_fixar,
        cota=cota,
        referencias=alinhamento.posicoes_dos_simbolos(App.activeDocument(), exceto=obj),
    ).start()


class _InserirDaBiblioteca:
    """Abre a biblioteca e insere o componente numa pasta própria em <pavimento> > Equipamentos.

    Exemplos são desenhados; arquivos entram como link ou cópia. Com o projeto
    ainda não salvo, o link vira cópia (com aviso). Depois, o clique posiciona.
    """

    pasta = LIBRARY_PATH
    mensagem = "Componente inserido"

    @property
    def titulo(self):
        return self.GetResources()["MenuText"]

    def _inserir_e_posicionar(self, doc, caminho, modo, pavimento, repetir=False):
        doc.openTransaction("Inserir componente")
        try:
            parte = biblioteca.inserir(doc, caminho, modo, pavimento)
            doc.commitTransaction()
        except Exception as erro:
            doc.abortTransaction()
            falhou(self.titulo, f"Não foi possível inserir:\n\n{erro}")
            return
        ao_fixar = None
        if repetir:
            ao_fixar = lambda: QtCore.QTimer.singleShot(
                0, lambda: self._inserir_e_posicionar(doc, caminho, modo, pavimento, True)
            )
        _posicionar_com_mouse(parte, f"{self.mensagem}: {parte.Label} (em {pavimento.Label} > Equipamentos).",
                              ao_fixar=ao_fixar, cota=pavimentos.elevacao(pavimento), titulo=self.titulo)

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        dialogo = ComponentSelectorDialog(self.pasta, title="Biblioteca de componentes")
        if not dialogo.exec_() or not dialogo.get_selected_component():
            return
        caminho, modo = dialogo.get_selected_component(), dialogo.get_modo()
        repetir = bool(getattr(dialogo, "get_repetir", lambda: False)())
        if modo == biblioteca.LINK and not doc.FileName and not biblioteca.regras.chave_do_exemplo(caminho):
            if not perguntar(self.titulo, "Para inserir como link, o projeto precisa estar salvo.\n\n"
                                          "Inserir como cópia agora?"):
                return
            modo = biblioteca.COPIA
        pavimento = pavimentos.pavimento_para_insercao(doc, Gui.Selection.getSelection())
        self._inserir_e_posicionar(doc, caminho, modo, pavimento, repetir=repetir)

    def IsActive(self):
        return True


class _CriarEPosicionar:
    """Cria um objeto FeaturePython e o posiciona com o mouse, em sequência até ESC."""

    criar = None
    mensagem = ""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        pavimento = pavimentos.pavimento_para_insercao(doc, Gui.Selection.getSelection())
        obj = type(self).criar()
        if obj:
            if identificacao.eh_interruptor(obj):
                identificacao.dar_letras(doc, obj)
            pavimentos.arquivar(doc, obj, pavimento)  # entra na pasta do tipo, dentro do pavimento
            # O próximo só começa depois que o clique atual terminar de ser tratado.
            _posicionar_com_mouse(
                obj, self.mensagem, lambda: QtCore.QTimer.singleShot(0, self.Activated),
                pavimentos.cota_no_desenho(doc, obj, pavimento), titulo=self.GetResources()["MenuText"],
            )

    def IsActive(self):
        return True


class InsertComponent(_InserirDaBiblioteca):
    def GetResources(self):
        return recursos(
            "Componentes.svg",
            "Componente",
            "Escolhe um componente da biblioteca e o posiciona na planta",
        )


class Equipaments(_InserirDaBiblioteca):
    pasta = ELECTRIC_LIBRARY_PATH
    mensagem = "Equipamento inserido (link com posicionamento)"

    def GetResources(self):
        return recursos(
            "equipamentos.svg",
            "Equipamento",
            "Escolhe um equipamento elétrico da biblioteca e o posiciona na planta",
        )


class Tugs:
    """Tomada em Sketch, compatível com ComponentEletric, posicionada com o mouse."""

    def Activated(self):
        doc = documento_ou_aviso()
        if doc:
            pavimento = pavimentos.pavimento_para_insercao(doc, Gui.Selection.getSelection())
            tug = criar_tug(doc)
            pavimentos.arquivar(doc, tug, pavimento)
            _posicionar_com_mouse(tug, "Tomada criada.", cota=pavimentos.cota_no_desenho(doc, tug, pavimento),
                                  titulo="Tomada TUG")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "tug.svg",
            "Tomada TUG",
            "Insere uma tomada de uso geral com fases, neutro, terra e circuito (clique para posicionar)",
        )


class InsertSwitch(_CriarEPosicionar):
    criar = staticmethod(create_switch)
    mensagem = "Interruptor criado."

    def GetResources(self):
        return recursos(
            "interruptor.svg",
            "Interruptor simples",
            "Insere um interruptor simples (uma tecla, um ponto de comando); clique na parede: a ponta da linha fica nela",
        )


def _criar_interruptor(tipo, secoes=1):
    def criar():
        obj = create_switch()
        if obj:
            obj.Tipo = tipo
            if secoes > 1:
                obj.Secoes = secoes
            App.activeDocument().recompute()
        return obj
    return criar


class InsertSwitch2(_CriarEPosicionar):
    criar = staticmethod(_criar_interruptor("Simples", 2))
    mensagem = "Interruptor de 2 seções criado."

    def GetResources(self):
        return recursos(
            "interruptor_2.svg",
            "Interruptor 2 seções",
            "Insere dois interruptores na mesma caixa (círculo cortado ao meio); ligue cada seção às luzes dela",
        )


class InsertSwitch3(_CriarEPosicionar):
    criar = staticmethod(_criar_interruptor("Simples", 3))
    mensagem = "Interruptor de 3 seções criado."

    def GetResources(self):
        return recursos(
            "interruptor_3.svg",
            "Interruptor 3 seções",
            "Insere três interruptores na mesma caixa (círculo em três partes); ligue cada seção às luzes dela",
        )


class InsertSwitchParalelo(_CriarEPosicionar):
    criar = staticmethod(_criar_interruptor("Paralelo"))
    mensagem = "Interruptor paralelo criado."

    def GetResources(self):
        return recursos(
            "interruptor_paralelo.svg",
            "Interruptor paralelo",
            "Insere um interruptor paralelo (three-way, sigla P), para comandar a luz de dois lugares",
        )


class InsertSwitchIntermediario(_CriarEPosicionar):
    criar = staticmethod(_criar_interruptor("Intermediário"))
    mensagem = "Interruptor intermediário criado."

    def GetResources(self):
        return recursos(
            "interruptor_intermediario.svg",
            "Interruptor four-way",
            "Insere um interruptor intermediário (four-way, sigla FW), para comandar a luz de três ou mais lugares",
        )


class InsertLighting(_CriarEPosicionar):
    criar = staticmethod(create_lighting)
    mensagem = "Ponto de iluminação criado."

    def GetResources(self):
        return recursos(
            "iluminacao.svg",
            "Iluminação antiga",
            "Insere o símbolo de ponto de iluminação e posiciona com o mouse",
        )


def _criar_tomada_antiga():
    obj = create_outlet()
    if obj is not None:
        tensao.aplicar_do_projeto(obj.Document, obj)
    return obj


class InsertOutlet(_CriarEPosicionar):
    criar = staticmethod(_criar_tomada_antiga)
    mensagem = "Tomada criada."

    def GetResources(self):
        return recursos(
            "tomadas.svg",
            "Tomada antiga",
            "Insere o símbolo de tomada (127 V, 220 V ou bifásica) e posiciona com o mouse",
        )


class Wire:
    """Fiação automática: eletrodutos do quadro a todos os pontos do pavimento e a fiação desenhada em cada trecho."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        nomes = tracado.pavimentos_da_selecao(doc, Gui.Selection.getSelection())
        onde = ", ".join(sorted(nomes)) if nomes else "todos os pavimentos"
        anteriores = len(tracado.automaticos(doc, nomes or None))
        texto = (f"Traçar os eletrodutos do quadro a todos os pontos ({onde})?\n\n"
                 "Cada pavimento ganha uma árvore de eletrodutos a partir do quadro de distribuição: pelo teto "
                 "entre o quadro, as luzes e as caixas de passagem, descendo para interruptores e tomadas; as "
                 "tomadas baixas se ligam entre si pelo piso; cada interruptor sai de uma luz que ele comanda. "
                 "Os eletrodutos desenhados à mão ficam e são usados. Depois o diâmetro é aumentado pela "
                 "ocupação e a fiação de cada trecho é desenhada na planta, com o número dos circuitos.")
        if anteriores:
            texto += f"\n\nOs {anteriores} eletroduto(s) da fiação automática anterior serão refeitos."
        if not perguntar("Fiação automática", texto):
            return
        doc.openTransaction("Fiação automática")
        try:
            r = tracado.tracar(doc, nomes or None)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        if not r["eletrodutos"]:
            avisar("Fiação automática", "\n".join(["Nenhum eletroduto traçado."] + r["avisos"]
                                                  + ["Insira o quadro de distribuição e os pontos na planta."]))
            return
        partes = [f"{n} eletroduto(s) pelo {onde_} ({_metros(m)})" for onde_, (n, m) in sorted(r["resumo"].items())]
        linhas = [f"{len(r['eletrodutos'])} eletroduto(s) em {', '.join(r['pavimentos'])}: " + "; ".join(partes) + "."]
        if r["ja_ligadas"]:
            linhas.append(f"{r['ja_ligadas']} caixa(s) já estavam nos eletrodutos desenhados.")
        if r["caixas"]:
            linhas.append(f"{r['caixas']} caixa(s) de passagem criada(s) nas derivações.")
        if r["diametros"]:
            linhas.append(f"{len(r['diametros'])} eletroduto(s) aumentado(s) pela ocupação: "
                          + ", ".join(f"{de}\" → {para}\"" for _, de, para in r["diametros"][:6]) + ".")
        linhas.append(f"{r['fios']} desenho(s) da fiação nos eletrodutos (circuitos sem número não aparecem).")
        if r["removidos"]:
            linhas.append(f"{r['removidos']} eletroduto(s) da fiação anterior refeito(s).")
        if r["avisos"]:
            linhas += [""] + r["avisos"][:10]
        linhas += ["", "Para mudar um caminho, edite ou apague o eletroduto (os desenhados à mão são mantidos na "
                       "próxima fiação automática); a rota de um circuito está em Fios e rotas > Rota."]
        concluido("Fiação automática", "\n".join(linhas), janela=True)

    def GetResources(self):
        return recursos(
            "fio.svg",
            "Fiação automática",
            "Traça os eletrodutos do quadro de distribuição a todos os pontos do pavimento (os dos símbolos "
            "selecionados, ou todos): árvore de menor comprimento pelo teto, tomadas baixas ligadas pelo piso, "
            "interruptor saindo da luz que comanda; usa os eletrodutos já desenhados, cria as caixas de "
            "passagem, aumenta o diâmetro pela ocupação e desenha a fiação de cada trecho, separada por circuito. Refaz a fiação "
            "automática anterior.",
        )


def _metros(valor):
    return f"{valor:.1f} m".replace(".", ",")


class Conduit:
    """Eletroduto com a dinâmica das eletrocalhas.

    Sem seleção, abre a linha do Draft para desenhar o caminho. Com linhas
    selecionadas, pergunta diâmetro, tipo, material, instalação e altura, junta
    as pontas aos vizinhos e às caixas, cria as caixas de passagem que faltam e
    escreve o diâmetro e as siglas das peças na planta.
    """

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        linhas = [obj for obj in Gui.Selection.getSelection() if hasattr(obj, "Points")]
        if not linhas:
            concluido("Eletroduto", "Desenhe o caminho com a linha, selecione as linhas e clique de novo em Eletroduto "
                "para definir diâmetro, tipo e instalação.")
            Gui.runCommand("Draft_Wire")
            return
        dialogo = EletrodutoDialog(len(linhas), _valores_do_eletroduto(doc, linhas[0]))
        if not dialogo.exec_():
            return
        doc.openTransaction("Eletrodutos")
        try:
            marcados = eletrodutos_planta.marcar(doc, linhas, **dialogo.get_dados())
            juncoes = eletrodutos_planta.encaixar(doc, marcados)
            juncoes += eletrodutos_planta.encaixar_nas_bandejas(doc, marcados)  # pontas que chegam à eletrocalha
            _, caixas_ligadas, _ = rede.conectar(doc, marcados)
            resultados = eletrodutos_planta.analisar(doc)
            caixas_novas = eletrodutos_planta.criar_caixas(doc, resultados)
            if caixas_novas:
                rede.conectar(doc, marcados)
            textos = eletrodutos_planta.anotar(doc)
            resultados = eletrodutos_planta.analisar(doc)
            descidas = eletrodutos_planta.descidas(doc, resultados, nas_caixas=False)
            nas_caixas = len(eletrodutos_planta.descidas(doc, resultados)) - len(descidas)
            if descidas:  # eletrodutos de alturas diferentes ligados: descida com curvas no 3D e símbolo na planta
                eletrodutos_planta.atualizar_depois_de_editar(doc, sempre=True)
            elif any(r.get("saidas") for r in resultados.values()):  # só saídas horizontais: a peça no 3D
                eletrodutos.gerar_saidas_3d(doc, resultados)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        avisos = verticais.avisos_de_pontas_soltas(doc)  # a ponta que é prumada para outro pavimento não é aviso
        linhas_msg = [f"{len(marcados)} eletroduto(s); {juncoes} junção(ões) entre eletrodutos; "
                      f"{caixas_ligadas} caixa(s) ligada(s); {caixas_novas} caixa(s) de passagem criada(s); "
                      f"{textos} texto(s) na planta; {len(descidas)} subida(s) ou descida(s) entre alturas e "
                      f"{nas_caixas} descida(s) até as caixas (edite em Infraestrutura > Editar descidas; "
                      "o 3D sai com o Modelo 3D)."]
        if avisos:
            linhas_msg += [""] + avisos[:15]
        concluido("Eletroduto", "\n".join(linhas_msg), janela=True)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "conduite.svg",
            "Eletroduto",
            "Sem seleção, desenha o caminho do eletroduto. Com as linhas selecionadas, define diâmetro, tipo, "
            "material e instalação, junta as pontas às caixas e aos vizinhos, cria caixas de passagem nas "
            "derivações e escreve o diâmetro e as curvas na planta",
        )


def _valores_do_eletroduto(doc, obj):
    """Valores da linha já marcada; na nova, só o material do projeto."""
    if not hasattr(obj, "Diametro"):
        return {"material": parametros.ler(doc)["eletroduto_teto"]}
    dados = eletrodutos_planta.caminho(obj)
    return {chave: dados[chave] for chave in ("diametro", "tipo", "material", "instalacao", "altura")}


Gui.addCommand("InsertComponent", padronizar(InsertComponent(), transacao=False))
Gui.addCommand("InsertTugs", padronizar(Tugs(), transacao=False))
Gui.addCommand("InsertEquipaments", padronizar(Equipaments(), transacao=False))
Gui.addCommand("InsertWire", padronizar(Wire(), transacao=False))
Gui.addCommand("InsertConduit", padronizar(Conduit(), transacao=False))
Gui.addCommand("InsertSwitch", padronizar(InsertSwitch(), transacao=False))
Gui.addCommand("InsertSwitch2", padronizar(InsertSwitch2(), transacao=False))
Gui.addCommand("InsertSwitch3", padronizar(InsertSwitch3(), transacao=False))
Gui.addCommand("InsertSwitchParalelo", padronizar(InsertSwitchParalelo(), transacao=False))
Gui.addCommand("InsertSwitchIntermediario", padronizar(InsertSwitchIntermediario(), transacao=False))
Gui.addCommand("InsertLighting", padronizar(InsertLighting(), transacao=False))
Gui.addCommand("InsertOutlet", padronizar(InsertOutlet(), transacao=False))

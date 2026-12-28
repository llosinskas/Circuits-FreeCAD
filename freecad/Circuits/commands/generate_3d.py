"""Comandos de geração de modelos 3D: eletrodutos e caixas."""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, falhou, padronizar, pedir_selecao, \
    recursos
from freecad.Circuits.UI.dialogs.dependencias import perguntar_e_instalar
from freecad.Circuits.services import caixas_3d, dependencias, eletrodutos, modelo_3d, quadro_3d, rede, visibilidade_3d


class Quadro3D:
    """Quadro de distribuição em 3D com os componentes da planilha nos trilhos DIN."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecionados = Gui.Selection.getSelection()
        simbolos = [o for o in selecionados if quadro_3d.eh_quadro_com_planilha(doc, o)]
        simbolos += [o for o in doc.Objects if getattr(o, "Planilha", None) in {s.Name for s in selecionados}
                     and quadro_3d.eh_quadro_com_planilha(doc, o) and o not in simbolos]
        if not simbolos:
            simbolos = [o for o in doc.Objects if quadro_3d.eh_quadro_com_planilha(doc, o)]
        if not simbolos:
            avisar("Quadro 3D", "Nenhum símbolo de quadro ligado a uma planilha. Selecione o símbolo do quadro na planta e use "
                "Dados do quadro > Quadro (planilha) para ligá-lo, depois clique aqui de novo.")
            return
        doc.openTransaction("Quadro 3D")
        try:
            feitos = [quadro_3d.gerar(doc, s) for s in simbolos]
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        doc.recompute()
        feitos = [f for f in feitos if f is not None]
        concluido("Quadro 3D", "; ".join(f"{f.Label}: {f.Resumo}" for f in feitos))

    def IsActive(self):
        return App.activeDocument() is not None

    def GetResources(self):
        return recursos(
            "quadro3d.svg",
            "Quadro 3D",
            "Desenha o quadro de distribuição em 3D com os componentes da planilha: disjuntor geral, DPS, IDR, "
            "DRs e disjuntores dos circuitos nos trilhos DIN, barramentos de fases, neutro e terra e a porta. "
            "Com o símbolo (ou a planilha) do quadro selecionado, só ele; sem seleção, todos os quadros ligados "
            "a uma planilha. O Modelo 3D completo também desenha assim os quadros ligados.",
        )


class Modelo3DCompleto:
    """Gera ou refaz todo o modelo 3D: caixas, eletrodutos, eletrocalhas e suportes."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        doc.openTransaction("Modelo 3D completo")
        try:
            feito = modelo_3d.gerar_tudo(doc)
            visibilidade_3d.mostrar(doc)  # os que não foram refeitos (biblioteca, colunas de medição...)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        if not any(feito.values()):
            avisar("Modelo 3D completo", "Nada para modelar: insira pontos, eletrodutos ou eletrocalhas na planta.")
            return
        concluido("Modelo 3D completo", f"{feito['caixas']} caixa(s), {feito['eletrodutos']} eletroduto(s), "
            f"{feito['bandejas']} eletrocalha(s) e {feito['suportes']} suporte(s)"
            + (f"; {feito['spda']} condutor(es) do SPDA" if feito.get("spda") else "")
            + (f"; {feito['passagens']} caixa(s) de passagem criada(s) nas derivações" if feito.get("passagens") else "")
            + ".")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "modelo3d.svg",
            "Modelo 3D completo",
            "Gera ou refaz todo o 3D de uma vez: caixas (tomadas dentro da parede), eletrodutos de caixa a caixa, eletrocalhas com "
            "curvas, tês e reduções, e suportes",
        )


class Generate3DConduits:
    """Gera os tubos 3D a partir da seleção ou de todos os ConduitPath do documento."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return

        caminhos = Gui.Selection.getSelection() or rede.listar_eletrodutos(doc)  # inclui as linhas marcadas
        if not caminhos:
            pedir_selecao("Eletrodutos 3D", "a linha (Wire) do eletroduto")
            return

        criados = eletrodutos.gerar_tubos(doc, caminhos)
        concluido("Eletrodutos 3D", f"{criados} eletrodutos 3D gerados.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "eletroduto3d.svg",
            "Eletrodutos 3D",
            "Gera os tubos 3D dos caminhos selecionados, ou de todos se nada estiver selecionado",
        )


class Generate3DSwitches:
    """Gera as caixas 3D de interruptores, pontos de iluminação e tomadas."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return

        objetos, tomadas = caixas_3d.listar_alvos(doc)
        if not objetos and not tomadas:
            avisar("Caixas 3D", "Nenhum interruptor, ponto de iluminação ou tomada encontrado no documento.\n"
                "Insira componentes primeiro usando os botões correspondentes.")
            return

        criadas = caixas_3d.gerar_caixas(doc, objetos, tomadas)
        concluido("Caixas 3D", f"{criadas} caixa(s) 3D gerada(s).")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "gerar3d_switch.svg",
            "Caixas 3D",
            "Gera as caixas 3D de interruptores, tomadas e pontos de iluminação",
        )


class Esconder3D:
    """Esconde todos os 3D da bancada; com eles escondidos, mostra de novo."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        feito, quantos = visibilidade_3d.alternar(doc)
        if not feito:
            avisar("Esconder/mostrar 3D", "Não há 3D no projeto. Gere-o em Modelo 3D > Modelo 3D completo.")
            return
        concluido("Esconder/mostrar 3D", f"{quantos} objeto(s) 3D {feito}."
                  + (" Clique de novo para mostrar." if feito == "escondidos" else ""))

    def GetResources(self):
        return recursos(
            "esconder3d.svg",
            "Esconder/mostrar 3D",
            "Esconde todos os 3D da bancada no projeto (caixas, eletrodutos, eletrocalhas, quadros, prumadas, medição, "
            "SPDA e componentes da biblioteca) e deixa a planta. Clique de novo para mostrar. As paredes e os "
            "símbolos continuam visíveis",
        )


class VistaGPU:
    """Protótipo: o modelo numa aba desenhada pela placa de vídeo com o wgpu (Rust), com inserção, snap e mover."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        if not perguntar_e_instalar("Ele desenha a vista na placa de vídeo (DirectX 12, Vulkan ou Metal).", forcar=True,
                                    conjunto=dependencias.VISTA_GPU):
            return
        try:
            from freecad.Circuits.UI import vista_gpu  # só aqui: precisa do wgpu instalado
            janela = vista_gpu.abrir(doc)
        except Exception as erro:
            falhou("Vista GPU (teste)", f"A vista não abriu nesta placa de vídeo: {erro}\n"
                   "Atualize o driver da placa e tente de novo. A vista normal do FreeCAD não é afetada.")
            return
        concluido("Vista GPU (teste)", janela.resumo())

    def GetResources(self):
        return recursos(
            "vista_gpu.svg",
            "Vista GPU (teste)",
            "Protótipo: abre uma aba com o modelo desenhado pela placa de vídeo (wgpu, em Rust), para trabalhar em "
            "projetos pesados: insere símbolos, desenha com os snaps e move o que está selecionado",
        )


Gui.addCommand("Esconder3D", padronizar(Esconder3D()))
Gui.addCommand("VistaGPU", padronizar(VistaGPU(), transacao=False))
Gui.addCommand("Quadro3D", padronizar(Quadro3D(), transacao=False))
Gui.addCommand("Gerar3DCompleto", padronizar(Modelo3DCompleto(), transacao=False))
Gui.addCommand("Generate3DConduits", padronizar(Generate3DConduits()))
Gui.addCommand("Generate3DSwitches", padronizar(Generate3DSwitches()))

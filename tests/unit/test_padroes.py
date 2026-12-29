"""Comportamento padrão dos comandos (``commands._base.padronizar``), cobrado no código-fonte."""
import ast
import pathlib
import re
import unittest

from tests import ROOT

COMANDOS = pathlib.Path(ROOT) / "freecad" / "Circuits" / "commands"
REGISTRO = re.compile(r"Gui\.addCommand\(([^\n]+)\)\n")
INTERATIVOS = {"InsertSwitch", "InsertSwitchParalelo", "InsertSwitchIntermediario", "InsertLighting", "InsertOutlet",
               "InsertTugs", "InsertCaixaCombinada", "InsertComponent", "InsertEquipaments"}


def _fontes():
    return {arquivo.name: arquivo.read_text(encoding="utf-8") for arquivo in sorted(COMANDOS.glob("*.py"))
            if arquivo.name not in ("_base.py", "grupos.py", "__init__.py")}


def _classes_com_transacao_propria(fonte):
    arvore = ast.parse(fonte)
    nomes = set()
    for no in arvore.body:
        if isinstance(no, ast.ClassDef):
            for metodo in no.body:
                if isinstance(metodo, ast.FunctionDef) and metodo.name == "Activated" \
                        and "openTransaction" in ast.unparse(metodo):
                    nomes.add(no.name)
    return nomes


class TestPadroes(unittest.TestCase):
    def test_todo_comando_passa_por_padronizar(self):
        sem = [f"{arquivo}: {linha}" for arquivo, fonte in _fontes().items()
               for linha in REGISTRO.findall(fonte) if "padronizar(" not in linha]
        self.assertEqual(sem, [])

    def test_quem_abre_transacao_propria_nao_ganha_outra(self):
        """Abrir uma transação dentro de outra fecha a de fora no FreeCAD: o Desfazer se partiria."""
        problemas = []
        for arquivo, fonte in _fontes().items():
            proprias = _classes_com_transacao_propria(fonte)
            for linha in REGISTRO.findall(fonte):
                classe = re.search(r"padronizar\((\w+)\(", linha)
                if classe and classe.group(1) in proprias and "transacao=False" not in linha:
                    problemas.append(f"{arquivo}: {linha}")
        self.assertEqual(problemas, [])

    def test_insercoes_com_o_mouse_sem_transacao(self):
        """A inserção continua depois do Activated: a transação fecharia antes do clique."""
        problemas = []
        for arquivo, fonte in _fontes().items():
            for linha in REGISTRO.findall(fonte):
                identificador = re.match(r'"(\w+)"', linha)
                interativo = (identificador and identificador.group(1) in INTERATIVOS) or "InserirPonto(" in linha
                if interativo and "transacao=False" not in linha:
                    problemas.append(f"{arquivo}: {linha}")
        self.assertEqual(problemas, [])


if __name__ == "__main__":
    unittest.main()


class TestMensagens(unittest.TestCase):
    """Toda mensagem passa pelos ajudantes de ``commands._base`` (título = nome do botão)."""

    def test_sem_caixa_de_mensagem_solta(self):
        soltas = [f"{arquivo}:{n}" for arquivo, fonte in _fontes().items()
                  for n, linha in enumerate(fonte.splitlines(), 1)
                  if re.search(r"QMessageBox\.(information|warning|critical|question)\(", linha)]
        self.assertEqual(soltas, [])

    def test_resultado_vai_pelo_concluido(self):
        soltas = [f"{arquivo}:{n}" for arquivo, fonte in _fontes().items()
                  for n, linha in enumerate(fonte.splitlines(), 1)
                  if "Console.PrintMessage(" in linha and arquivo != "tools.py"]  # GetSpaces lista no console
        self.assertEqual(soltas, [])

    def test_titulos_nao_sao_genericos(self):
        genericos = re.compile(r'\b(concluido|avisar|falhou|pedir_selecao|perguntar)\(\s*"(Aviso|Erro|Sucesso|Warning|Error)"')
        self.assertEqual([arquivo for arquivo, fonte in _fontes().items() if genericos.search(fonte)], [])

    def test_titulo_e_o_nome_do_botao(self):
        """Dentro de um comando, o título constante das mensagens é o MenuText dele."""
        problemas = []
        for arquivo, fonte in _fontes().items():
            for classe in ast.parse(fonte).body:
                if not isinstance(classe, ast.ClassDef):
                    continue
                nome = next((n.args[1].value for n in ast.walk(classe) if isinstance(n, ast.Call)
                             and ast.unparse(n.func) == "recursos" and len(n.args) > 1
                             and isinstance(n.args[1], ast.Constant)), None)
                if nome is None:
                    continue
                for n in ast.walk(classe):
                    if isinstance(n, ast.Call) and ast.unparse(n.func) in ("concluido", "avisar", "falhou",
                                                                            "pedir_selecao", "perguntar") \
                            and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value != nome:
                        problemas.append(f"{arquivo}:{n.lineno} {n.args[0].value!r} != {nome!r}")
        self.assertEqual(problemas, [])


class TestPadronizar(unittest.TestCase):
    def setUp(self):
        import importlib
        import sys
        import types
        from unittest import mock
        self.app = mock.MagicMock(name="FreeCAD")
        self.qt = types.SimpleNamespace(QtWidgets=mock.MagicMock(name="QtWidgets"))
        self.patch = mock.patch.dict(sys.modules, {"FreeCAD": self.app, "freecad.Circuits.qt": self.qt})
        self.patch.start()
        sys.modules.pop("freecad.Circuits.commands._base", None)
        self.base = importlib.import_module("freecad.Circuits.commands._base")

    def tearDown(self):
        import sys
        sys.modules.pop("freecad.Circuits.commands._base", None)
        self.patch.stop()

    def _comando(self, acao):
        class Comando:
            def GetResources(self):
                return {"MenuText": "Teste"}

            def Activated(self):
                return acao()
        return Comando()

    def _documento(self):
        from unittest import mock
        doc = mock.MagicMock(Name="Doc")
        doc.HasPendingTransaction = False

        def abrir(nome):
            doc.HasPendingTransaction = True

        def fechar():
            doc.HasPendingTransaction = False
        doc.openTransaction.side_effect = abrir
        doc.UndoCount = 0

        def fechar_com_passo():
            doc.HasPendingTransaction = False
            doc.UndoCount += 1
        doc.commitTransaction.side_effect = fechar_com_passo
        doc.abortTransaction.side_effect = fechar
        self.app.ActiveDocument = doc
        self.app.listDocuments.return_value = {"Doc": doc}
        return doc

    def test_delete_solto_nao_engole_o_comando(self):
        """Apagar algo fora de um comando deixa o passo "Delete" do FreeCAD aberto."""
        doc = self._documento()
        doc.HasPendingTransaction = True
        self.app.getActiveTransaction.return_value = None
        self.base.padronizar(self._comando(lambda: None)).Activated()
        self.assertEqual([c[0] for c in doc.method_calls if "Transaction" in c[0]],
                         ["commitTransaction", "openTransaction", "commitTransaction"])

    def test_concluido_com_o_desfazer_cheio(self):
        """O FreeCAD guarda 20 passos: depois disso, a contagem não aumenta mais."""
        doc = self._documento()
        doc.UndoCount = 20

        def fechar():
            doc.HasPendingTransaction = False
        doc.commitTransaction.side_effect = fechar
        antes = self.base._MENSAGENS["contagem"]
        self.base.padronizar(self._comando(lambda: None)).Activated()
        self.assertEqual(self.base._MENSAGENS["contagem"], antes + 1)

    def test_sem_documento_avisa_e_fica_inativo(self):
        self.app.ActiveDocument = None
        feito = []
        comando = self.base.padronizar(self._comando(lambda: feito.append(1)))
        self.assertFalse(comando.IsActive())
        comando.Activated()
        self.assertEqual(feito, [])
        self.qt.QtWidgets.QMessageBox.information.assert_called_once()

    def test_uma_transacao_com_o_nome_do_botao(self):
        doc = self._documento()
        comando = self.base.padronizar(self._comando(lambda: "ok"))
        self.assertTrue(comando.IsActive())
        self.assertEqual(comando.Activated(), "ok")
        doc.openTransaction.assert_called_once_with("Teste")
        doc.commitTransaction.assert_called_once()
        self.app.Console.PrintMessage.assert_called_with("Teste: concluído.\n")  # resultado automático

    def test_erro_desfaz_e_mostra_a_mensagem(self):
        doc = self._documento()

        def falha():
            raise ValueError("quadro sem planilha")
        self.base.padronizar(self._comando(falha)).Activated()
        doc.abortTransaction.assert_called_once()
        doc.commitTransaction.assert_not_called()
        texto = self.qt.QtWidgets.QMessageBox.critical.call_args[0][2]
        self.assertIn("quadro sem planilha", texto)

    def test_mensagens(self):
        self.base.concluido("Alinhar", "3 símbolos alinhados.")
        self.app.Console.PrintMessage.assert_called_with("Alinhar: 3 símbolos alinhados.\n")
        self.qt.QtWidgets.QMessageBox.information.assert_not_called()  # resultado de rotina: sem janela
        self.base.concluido("Quantitativos", "Gravado em x.csv", janela=True)
        self.qt.QtWidgets.QMessageBox.information.assert_called_once()
        self.base.pedir_selecao("Mover para pavimento", "os símbolos que quer mover (Ctrl + clique)", "Dica.")
        texto = self.qt.QtWidgets.QMessageBox.information.call_args[0][2]
        self.assertEqual(texto, "Selecione os símbolos que quer mover (Ctrl + clique) e clique de novo em "
                                "Mover para pavimento.\n\nDica.")
        self.base.avisar("Legenda", "Nenhum ponto na planta.")
        self.qt.QtWidgets.QMessageBox.warning.assert_called_once()

    def test_sem_transacao_e_sem_documento_quando_pedido(self):
        self.app.ActiveDocument = None
        feito = []
        comando = self.base.padronizar(self._comando(lambda: feito.append(1)), documento=False, transacao=False)
        comando.Activated()
        self.assertEqual(feito, [1])
        self.assertTrue(comando.IsActive())

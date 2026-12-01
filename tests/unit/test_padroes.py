"""Comportamento padrão dos comandos (``commands._base.padronizar``), cobrado no código-fonte."""
import ast
import pathlib
import re
import unittest

from tests import ROOT

COMANDOS = pathlib.Path(ROOT) / "freecad" / "Circuits" / "commands"
REGISTRO = re.compile(r"Gui\.addCommand\(([^\n]+)\)\n")
INTERATIVOS = {"InsertSwitch", "InsertSwitchParalelo", "InsertSwitchIntermediario", "InsertLighting", "InsertOutlet",
               "InsertTugs", "InsertComponent", "InsertEquipaments"}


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
        doc.commitTransaction.side_effect = fechar
        doc.abortTransaction.side_effect = fechar
        self.app.ActiveDocument = doc
        self.app.listDocuments.return_value = {"Doc": doc}
        return doc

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

    def test_erro_desfaz_e_mostra_a_mensagem(self):
        doc = self._documento()

        def falha():
            raise ValueError("quadro sem planilha")
        self.base.padronizar(self._comando(falha)).Activated()
        doc.abortTransaction.assert_called_once()
        doc.commitTransaction.assert_not_called()
        texto = self.qt.QtWidgets.QMessageBox.critical.call_args[0][2]
        self.assertIn("quadro sem planilha", texto)

    def test_sem_transacao_e_sem_documento_quando_pedido(self):
        self.app.ActiveDocument = None
        feito = []
        comando = self.base.padronizar(self._comando(lambda: feito.append(1)), documento=False, transacao=False)
        comando.Activated()
        self.assertEqual(feito, [1])
        self.assertTrue(comando.IsActive())

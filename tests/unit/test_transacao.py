"""Transações do Desfazer: os serviços não abrem uma dentro da do comando (``services.transacao``)."""
import importlib
import pathlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT


class TestTransacao(unittest.TestCase):
    def setUp(self):
        self.aberta = None
        def fechar():
            self.passos.append("fecha a solta")
            self.doc.HasPendingTransaction = False
        app = types.SimpleNamespace(getActiveTransaction=lambda: self.aberta, closeActiveTransaction=fechar,
                                    setActiveTransaction=lambda nome: None)
        patch = mock.patch.dict(sys.modules, {"FreeCAD": app})
        patch.start()
        self.addCleanup(patch.stop)
        sys.modules.pop("freecad.Circuits.services.transacao", None)
        self.addCleanup(sys.modules.pop, "freecad.Circuits.services.transacao", None)
        self.transacao = importlib.import_module("freecad.Circuits.services.transacao").transacao
        self.apagar = sys.modules["freecad.Circuits.services.transacao"].apagar
        self.passos = []
        self.doc = types.SimpleNamespace(openTransaction=self.passos.append,
                                         commitTransaction=lambda: self.passos.append("fecha"),
                                         abortTransaction=lambda: self.passos.append("desfaz"))

    def test_sozinha_abre_e_fecha(self):
        with self.transacao(self.doc, "Escala"):
            self.passos.append("muda")
        self.assertEqual(self.passos, ["Escala", "muda", "fecha"])

    def test_dentro_da_do_comando_aproveita_a_que_esta_aberta(self):
        self.aberta = ("Projeto elétrico", 7)
        with self.transacao(self.doc, "Definir pavimento"):
            self.passos.append("muda")
        self.assertEqual(self.passos, ["muda"])
        with self.assertRaises(ValueError), self.transacao(self.doc, "Definir pavimento"):
            raise ValueError
        self.assertEqual(self.passos, ["muda"])  # quem abriu desfaz

    def test_apagar_nao_deixa_transacao_aberta(self):
        # apagar fora de uma transação algo que está no Desfazer abre um "Delete"; no 26.3, aberto, ele
        # engole os comandos seguintes
        def remover(nome):
            self.passos.append(nome)
            self.doc.HasPendingTransaction = True
        self.doc.removeObject = remover
        self.doc.HasPendingTransaction = False
        self.apagar(self.doc, "Sketch")
        self.assertEqual(self.passos, ["Sketch", "fecha", "fecha a solta"])
        self.aberta = ("Comando", 3)  # já havia uma aberta: quem abriu fecha
        self.apagar(self.doc, "Outro")
        self.assertEqual(self.passos, ["Sketch", "fecha", "fecha a solta", "Outro"])

    def test_atualizacoes_automaticas_e_janelas_nao_apagam_fora_de_transacao(self):
        raiz = pathlib.Path(ROOT) / "freecad" / "Circuits"
        soltos = [a.name for pasta in ("UI", "UI/dialogs", "commands") for a in sorted((raiz / pasta).glob("*.py"))
                  if ".removeObject(" in a.read_text(encoding="utf-8")]
        self.assertEqual(soltos, [])
        for nome in ("observador_verticais", "observador_prumadas"):
            self.assertIn("with transacao(doc,", (raiz / "UI" / f"{nome}.py").read_text(encoding="utf-8"))

    def test_erro_desfaz(self):
        with self.assertRaises(ValueError), self.transacao(self.doc, "Escala"):
            raise ValueError
        self.assertEqual(self.passos, ["Escala", "desfaz"])

    def test_servicos_so_abrem_transacao_por_aqui(self):
        servicos = pathlib.Path(ROOT) / "freecad" / "Circuits" / "services"
        # quadro_parametrico: chamado só pelo observador, depois dos comandos
        fora = [a.name for a in sorted(servicos.glob("*.py")) if a.name not in ("transacao.py", "quadro_parametrico.py")
                and ".openTransaction(" in a.read_text(encoding="utf-8")]
        self.assertEqual(fora, [])


if __name__ == "__main__":
    unittest.main()

"""Regressoes do protocolo atual; execute: python3 -m unittest discover -v."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from src import engine


RAIZ = Path(__file__).resolve().parents[1]


class TestContratoSubmissao(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.base = self.raiz / "dados novos" / "dados.bin"
        self.entrada = self.raiz / "entrada.jsonl"
        self.saida = self.raiz / "saida.jsonl"

    def _executar(self, operacoes):
        self.entrada.write_text("".join(json.dumps(op, ensure_ascii=False) + "\n"
                                        for op in operacoes), encoding="utf-8")
        quantidade = engine.executar_workload(self.base, self.entrada, self.saida)
        respostas = [json.loads(linha) for linha in
                     self.saida.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(quantidade, len(operacoes))
        self.assertEqual(len(respostas), len(operacoes))
        self.assertEqual([r["id"] for r in respostas], [op["id"] for op in operacoes])
        return respostas

    def _inicializar(self):
        self.base.parent.mkdir()
        engine.inicializar(self.base)

    def test_cria_pasta_e_reabre_sem_reinicializar_dados(self):
        self.assertFalse(self.base.parent.exists())
        self.assertEqual(self._executar([
            {"id": 1, "op": "put", "key": 2**64 - 1, "value": "ação"},
        ]), [{"id": 1, "status": "ok"}])
        antes = self.base.read_bytes()
        self.assertEqual(self._executar([
            {"id": 2, "op": "get", "key": 2**64 - 1},
            {"id": 3, "op": "verify"},
        ]), [{"id": 2, "status": "ok", "value": "ação"}, {"id": 3, "status": "ok"}])
        self.assertEqual(self.base.read_bytes(), antes)

    def test_verify_sem_chave_em_base_vazia_nao_grava_registros(self):
        self.assertEqual(self._executar([
            {"id": "base vazia", "op": "verify"},
            {"id": "novamente", "op": "verify"},
        ]), [{"id": "base vazia", "status": "ok"}, {"id": "novamente", "status": "ok"}])
        self.assertEqual(self.base.read_bytes(), engine.MAGIC)

    def test_saida_dentro_da_pasta_de_dados_criada_automaticamente(self):
        self.saida = self.base.parent / "respostas.jsonl"
        self.assertFalse(self.saida.parent.exists())
        self.assertEqual(self._executar([
            {"id": 1, "op": "put", "key": 1, "value": "persistente"},
            {"id": 2, "op": "get", "key": 1},
        ]), [{"id": 1, "status": "ok"},
             {"id": 2, "status": "ok", "value": "persistente"}])

    def test_verify_aberto_detecta_corrupcao_e_cauda_sem_reparar(self):
        self.base.parent.mkdir()
        with engine.Engine(self.base, criar=True) as banco:
            banco.put(1, "valor")
            original = self.base.read_bytes()
            alterado = bytearray(original)
            alterado[len(engine.MAGIC) + engine.CABECALHO.size + engine.CRC.size] ^= 1
            for dados in (bytes(alterado), original + b"\x01\x00"):
                with self.subTest(tamanho=len(dados)):
                    banco.arquivo.seek(0)
                    banco.arquivo.write(dados)
                    banco.arquivo.truncate()
                    banco.arquivo.flush()
                    with self.assertRaises(engine.ErroIntegridade):
                        banco.verify()
                    self.assertEqual(self.base.read_bytes(), dados)

    def test_base_corrompida_responde_erros_e_preserva_arquivo(self):
        self._inicializar()
        engine.put(self.base, 1, "seguro")
        dados = bytearray(self.base.read_bytes())
        dados[-1] ^= 1
        self.base.write_bytes(dados)
        respostas = self._executar([
            {"id": 1, "op": "verify"},
            {"id": 2, "op": "put", "key": 2, "value": "nao gravar"},
            {"id": 3, "op": "get", "key": 1},
        ])
        for resposta in respostas:
            self.assertEqual(resposta["status"], "error")
            self.assertIn("Checksum", resposta["message"])
        self.assertEqual(self.base.read_bytes(), bytes(dados))

    def test_falha_de_fsync_nao_confirma_novas_operacoes(self):
        self._inicializar()
        with mock.patch.object(engine.os, "fsync", side_effect=OSError("falha de fsync")):
            respostas = self._executar([
                {"id": 1, "op": "put", "key": 1, "value": "sem confirmacao"},
                {"id": 2, "op": "get", "key": 1},
                {"id": 3, "op": "verify"},
            ])
        self.assertTrue(all(r["status"] == "error" and r["message"] for r in respostas))
        self.assertIn("fsync", respostas[0]["message"])

    def _conferir_publicos(self, comando):
        # Processos novos, mesmo diretorio e execucao fora da pasta do projeto.
        for fase, quantidade in (("setup", 8), ("restart", 5)):
            with self.subTest(fase=fase):
                entrada = RAIZ / "workloads" / "public" / f"persistence-{fase}.jsonl"
                esperado = entrada.with_name(f"persistence-{fase}.expected.jsonl")
                saida = self.raiz / f"{fase}-results.jsonl"
                resultado = subprocess.run(
                    [*map(str, comando), "--data-dir", "base com espaços",
                     "--input", str(entrada), "--output", saida.name],
                    cwd=self.raiz, capture_output=True, text=True, encoding="utf-8",
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                )
                self.assertEqual(resultado.returncode, 0, resultado.stderr)
                self.assertEqual(resultado.stdout, "")
                verificacao = subprocess.run(
                    [sys.executable, str(RAIZ / "scripts" / "check_results.py"),
                     str(esperado), str(saida)],
                    capture_output=True, text=True, encoding="utf-8",
                )
                self.assertEqual(verificacao.returncode, 0, verificacao.stdout + verificacao.stderr)
                self.assertIn(f"PASS: {quantidade} respostas conferidas.", verificacao.stdout)

    def test_publicos_em_processos_separados_pela_cli(self):
        self._conferir_publicos([sys.executable, RAIZ / "src" / "engine.py", "run"])

    @unittest.skipUnless(os.name == "posix", "run.sh exige shell POSIX; validar no Linux")
    def test_run_sh_publicos_fora_da_pasta_do_projeto(self):
        self._conferir_publicos([RAIZ / "run.sh"])

    def test_entrada_inexistente_gera_diagnostico_e_saida_nao_zero(self):
        resultado = subprocess.run(
            [sys.executable, str(RAIZ / "engine.py"), "run", "--data-dir", str(self.base.parent),
             "--input", str(self.entrada), "--output", str(self.saida)],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("Erro:", resultado.stderr)
        self.assertFalse(self.base.exists())
        self.assertFalse(self.saida.exists())

    def test_entrada_bom_crlf_preserva_unicode_e_id(self):
        texto = '{"id":"ação","op":"put","key":1,"value":"olá"}\r\n'
        texto += '{"id":2,"op":"get","key":1}\r\n'
        self.entrada.write_bytes(b"\xef\xbb\xbf" + texto.encode("utf-8"))
        self.assertEqual(engine.executar_workload(self.base, self.entrada, self.saida), 2)
        respostas = [json.loads(linha) for linha in self.saida.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(respostas, [{"id": "ação", "status": "ok"},
                                     {"id": 2, "status": "ok", "value": "olá"}])
        self.assertNotIn(b"\r", self.saida.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)

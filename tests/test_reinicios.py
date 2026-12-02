"""Testes de integracao JSONL com oraculo independente e processos novos."""

import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest


RAIZ = Path(__file__).resolve().parents[1]


class TestOperacoesEntreReinicios(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def _processar(self, dados, nome, operacoes):
        entrada = self.pasta / f"{nome}.jsonl"
        saida = self.pasta / f"{nome}-respostas.jsonl"
        entrada.write_text("".join(json.dumps(op, ensure_ascii=False) + "\n"
                                   for op in operacoes), encoding="utf-8")
        comando = ([str(RAIZ / "run.sh")] if os.name == "posix" else
                   [sys.executable, str(RAIZ / "src" / "engine.py"), "run"])
        processo = subprocess.run(
            [*comando, "--data-dir", str(dados), "--input", str(entrada), "--output", str(saida)],
            cwd=self.pasta, capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=30,
        )
        self.assertEqual(processo.returncode, 0, processo.stdout + processo.stderr)
        self.assertEqual(processo.stdout, "")
        respostas = [json.loads(linha) for linha in saida.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(respostas), len(operacoes))
        self.assertEqual([r["id"] for r in respostas], [op["id"] for op in operacoes])
        return respostas

    def test_cargas_aleatorias_com_oraculo_apos_cada_reinicio(self):
        # O modelo usa apenas as regras chave-valor, sem importar o motor.
        chaves = [0, 1, 2**53 + 1, 2**64 - 1, *range(10, 26)]
        valores = ("", "ação", "😀" * 17, 'aspas " e barra \\',
                   "linha\nseguinte\t\x00", "漢字" * 600, "x" * 8193)
        for seed in (7, 42, 20261202):
            with self.subTest(seed=seed):
                rng = random.Random(seed)
                dados = self.pasta / f"base seed {seed}"
                estado = {}
                identificador = 0
                for rodada in range(6):
                    operacoes, esperado = [], []

                    def emitir(op, chave=None, valor=None):
                        nonlocal identificador
                        identificador += 1
                        op_id = f"{seed}:{identificador}" if identificador % 3 == 0 else identificador
                        entrada = {"id": op_id, "op": op}
                        resposta = {"id": op_id, "status": "ok"}
                        if op != "verify":
                            entrada["key"] = chave
                        if op == "put":
                            entrada["value"] = valor
                            estado[chave] = valor
                        elif op == "delete":
                            estado.pop(chave, None)
                        elif op == "get":
                            if chave in estado:
                                resposta["value"] = estado[chave]
                            else:
                                resposta["status"] = "not_found"
                        operacoes.append(entrada)
                        esperado.append(resposta)

                    # Confere todo o estado anterior logo depois de reabrir.
                    emitir("verify")
                    for chave in [*chaves, 101, 2**63 + 317]:
                        emitir("get", chave)
                    if rodada < 5:
                        # Todas as rodadas cobrem sobrescrita, exclusao e reinsercao.
                        emitir("put", 101, "antes")
                        emitir("put", 101, f"atualizado {rodada}")
                        emitir("get", 101)
                        emitir("delete", 101)
                        emitir("get", 101)
                        emitir("put", 101, "")
                        emitir("get", 101)
                        for _ in range(80):
                            op = rng.choices(("put", "get", "delete", "verify"), (40, 40, 15, 5))[0]
                            emitir(op, rng.choice(chaves), rng.choice(valores) if op == "put" else None)
                        for chave in [*chaves, 101]:
                            emitir("get", chave)
                        emitir("verify")
                    respostas = self._processar(dados, f"seed-{seed}-rodada-{rodada}", operacoes)
                    self.assertEqual(respostas, esperado, f"seed={seed}, rodada={rodada}")

    def test_operacoes_invalidas_preservam_dados_confirmados_entre_processos(self):
        dados = self.pasta / "base com erros"
        self.assertEqual(self._processar(dados, "preparo", [
            {"id": 1, "op": "put", "key": 0, "value": "confirmado"},
        ]), [{"id": 1, "status": "ok"}])
        antes = (dados / "dados.bin").read_bytes()
        invalidas = [
            {"id": 2, "op": "put", "key": 0, "value": None},
            {"id": 3, "op": "put", "key": -1, "value": "invalido"},
            {"id": 4, "op": "put", "key": 2**64, "value": "invalido"},
            {"id": 5, "op": "delete", "key": False},
            {"id": 6, "op": "put", "key": 0.0, "value": "invalido"},
            {"id": 7, "op": "put", "key": 0, "value": {"texto": "invalido"}},
            {"id": 8, "op": "delete"},
            {"id": 9, "key": 0},
            {"id": 10, "op": "scan", "key": 0},
        ]
        respostas = self._processar(dados, "erros", invalidas)
        for resposta in respostas:
            self.assertEqual(resposta["status"], "error")
            self.assertTrue(resposta["message"])
        self.assertEqual((dados / "dados.bin").read_bytes(), antes)
        self.assertEqual(self._processar(dados, "reabertura", [
            {"id": 11, "op": "get", "key": 0},
            {"id": 12, "op": "verify"},
        ]), [{"id": 11, "status": "ok", "value": "confirmado"},
             {"id": 12, "status": "ok"}])
        self.assertEqual((dados / "dados.bin").read_bytes(), antes)


if __name__ == "__main__":
    unittest.main(verbosity=2)

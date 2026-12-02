"""Confere a integracao do runner e a identificacao do fonte medido."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RAIZ = Path(__file__).resolve().parents[1]


class TestRunnerExperimentos(unittest.TestCase):
    def test_runner_fora_da_pasta_registra_hash_do_motor_em_src(self):
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "medicoes"
            processo = subprocess.run(
                [sys.executable, str(RAIZ / "experimentos.py"), "--sizes", "12",
                 "--repetitions", "1", "--value-bytes", "64", "--output-dir", str(destino)],
                cwd=pasta, capture_output=True, text=True, encoding="utf-8",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=30,
            )
            self.assertEqual(processo.returncode, 0, processo.stdout + processo.stderr)
            ambiente = json.loads((destino / "ambiente.json").read_text(encoding="utf-8"))
            self.assertEqual(ambiente["engine_arquivo"], "src/engine.py")
            self.assertEqual(ambiente["engine_sha256"],
                             hashlib.sha256((RAIZ / "src" / "engine.py").read_bytes()).hexdigest())
            resultados = json.loads((destino / "resultados.json").read_text(encoding="utf-8"))
            self.assertEqual({r["cenario"] for r in resultados}, {"insercoes", "leituras", "mista"})
            self.assertTrue(all(r["correto"] and r["respostas_conferidas"] >= 12 for r in resultados))
            relatorio = (destino / "relatorio.md").read_text(encoding="utf-8")
            self.assertIn("src/engine.py", relatorio)
            self.assertIn(ambiente["engine_sha256"], relatorio)


if __name__ == "__main__":
    unittest.main(verbosity=2)

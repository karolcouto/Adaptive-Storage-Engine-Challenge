"""Executa a campanha atual sem misturar arquivos de rodadas anteriores."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys


RAIZ = Path(__file__).resolve().parents[2]
MIB = 1024 * 1024


def executar(argumentos, log):
    with log.open("w", encoding="utf-8") as arquivo:
        processo = subprocess.Popen(
            [sys.executable, *argumentos], cwd=RAIZ,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8",
        )
        for linha in processo.stdout:
            arquivo.write(linha)
            arquivo.flush()
            print(linha, end="", flush=True)
        if processo.wait() != 0:
            raise RuntimeError(f"Execução falhou. Consulte {log}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).parent / "linux")
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        parser.error("Esta campanha exige Linux/WSL para aplicar RLIMIT_AS de 48 MiB.")
    destino = args.output_dir.resolve()
    destino.mkdir(parents=True, exist_ok=False)
    fontes = {nome: (RAIZ / nome).read_bytes() for nome in ("src/engine.py", "experimentos.py")}
    hashes = {nome: hashlib.sha256(dados).hexdigest() for nome, dados in fontes.items()}
    for nome, dados in fontes.items():
        (destino / (Path(nome).name + ".txt")).write_bytes(dados)
    inicio = datetime.now(timezone.utc).isoformat()

    executar(["-m", "unittest", "discover", "-v"], destino / "testes.log")
    executar([
        "experimentos.py", "--sizes", "200", "800", "2000", "--repetitions", "3",
        "--seed", "20261207", "--value-bytes", "128",
        "--output-dir", str(destino / "desempenho"),
    ], destino / "desempenho.log")
    executar([
        "experimentos.py", "--memory-test", "--memory-records", "14000",
        "--memory-value-bytes", "4096", "--memory-limit-mib", "48",
        "--seed", "20261207", "--output-dir", str(destino / "memoria"),
    ], destino / "memoria.log")

    desempenho = json.loads((destino / "desempenho/resultados.json").read_text(encoding="utf-8"))
    memoria = json.loads((destino / "memoria/resultados.json").read_text(encoding="utf-8"))
    todos = desempenho + memoria
    for nome, dados in fontes.items():
        if (RAIZ / nome).read_bytes() != dados:
            raise RuntimeError(f"O fonte mudou durante a campanha: {nome}")
    for cenario in ("desempenho", "memoria"):
        ambiente = json.loads((destino / cenario / "ambiente.json").read_text(encoding="utf-8"))
        if ambiente["engine_sha256"] != hashes["src/engine.py"]:
            raise RuntimeError("O motor medido difere da versão registrada.")
    if not all(r["correto"] for r in todos):
        raise RuntimeError("Há respostas incorretas.")
    m = memoria[0]
    if not (m["base_maior_que_limite_virtual"] and m["limite_virtual_bytes"] == 48 * MIB):
        raise RuntimeError("O ensaio não demonstrou base maior que o limite de 48 MiB.")
    validacao = {
        "inicio_utc": inicio, "fim_utc": datetime.now(timezone.utc).isoformat(),
        "sistema": platform.platform(), "python": platform.python_version(),
        "fontes_sha256": hashes, "fontes_inalterados_durante_campanha": True,
        "suite_exit_code": 0, "medicoes_desempenho": len(desempenho),
        "medicoes_memoria": len(memoria),
        "respostas_conferidas_incluindo_preparo": sum(r["respostas_conferidas"] for r in todos),
        "todas_respostas_corretas": True,
    }
    (destino / "validacao.json").write_text(json.dumps(validacao, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    linhas = [
        "# Experimentos da versão atual", "",
        f"Motor medido: `src/engine.py`, SHA256 `{hashes['src/engine.py']}`.",
        f"Ambiente: {platform.platform()}, Python {platform.python_version()}.", "",
        "## Desempenho", "",
        "Três repetições por cenário e tamanho, seed 20261207. N é a quantidade de operações medidas.",
        "Consultas e carga mista recebem N inserções de preparo fora do tempo medido.", "",
        "| Cenário | N | Mediana (s) | Mín–máx (s) | Mediana op/s | Pico máximo (MiB) | Base final mediana (MiB) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for n in (200, 800, 2000):
        for cenario in ("insercoes", "leituras", "mista"):
            grupo = [r for r in desempenho if r["tamanho"] == n and r["cenario"] == cenario]
            tempos = [r["segundos"] for r in grupo]
            linhas.append(
                f"| {cenario} | {n} | {statistics.median(tempos):.6f} | {min(tempos):.6f}–{max(tempos):.6f} | "
                f"{statistics.median(r['operacoes_por_segundo'] for r in grupo):.1f} | "
                f"{max(r['pico_memoria_bytes'] for r in grupo) / MIB:.2f} | "
                f"{statistics.median(r['bytes_base_depois'] for r in grupo) / MIB:.4f} |"
            )
    linhas += [
        "", "## Memória", "",
        "Uma execução: 14.000 valores de 4.096 bytes e 20 consultas de amostra.",
        f"Base: {m['bytes_base_depois'] / MIB:.2f} MiB; limite virtual aplicado: 48 MiB; "
        f"pico residente: {m['pico_memoria_bytes'] / MIB:.2f} MiB.",
        f"Tempo: {m['segundos']:.6f} s. Respostas corretas: {m['respostas_conferidas']}.", "",
        "O processo operou com base maior que seu limite de endereçamento virtual. "
        "O limite não representa toda a RAM do computador nem limita o cache global do sistema.",
        "", "## Validação e limites", "",
        f"Todas as {validacao['respostas_conferidas_incluindo_preparo']} respostas dos experimentos "
        "foram conferidas com um dicionário independente, fora do processo medido. "
        "Cada worker também verificou a integridade da base.",
        "A suíte passou antes das medições; consulte testes.log. Os fontes medidos estão preservados em arquivos .py.txt.",
        "O tempo inclui abertura e validação da base, JSONL, operações e escrita das respostas. "
        "Exclui preparo, comparação com o oráculo e verificação final de integridade.",
        "O pico de memória inclui interpretador e preparo, mas exclui o oráculo. "
        "Disco significa tamanho lógico da base, não espaço físico alocado.",
        "Valores de desempenho variam aproximadamente de 64 a 192 bytes. Leituras usam chaves uniformes, "
        "incluindo ausentes; carga mista usa probabilidades de 35% PUT, 50% GET e 15% DELETE.",
        "A ordem dos cenários é fixa; não houve limpeza de cache. WSL e arquivos em /mnt/c "
        "influenciam os tempos. Três repetições com uma seed caracterizam estas cargas; "
        "não provam complexidade assintótica nem desempenho em outros computadores.",
        "O cenário de memória tem apenas uma execução e consulta uma amostra de 20 chaves.", "",
    ]
    (destino / "RESUMO.md").write_text("\n".join(linhas), encoding="utf-8")
    print(f"Campanha concluída: {destino / 'RESUMO.md'}")


if __name__ == "__main__":
    main()

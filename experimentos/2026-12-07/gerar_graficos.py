"""Exporta gráficos PNG e SVG das medições concluídas (requer matplotlib)."""

import argparse
import json
import os
from pathlib import Path
import statistics

RAIZ = Path(__file__).resolve().parents[2]
os.environ.setdefault("MPLCONFIGDIR", str(RAIZ.parent / "tmp" / "matplotlib_experimentos"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path(__file__).parent / "linux")
    args = parser.parse_args()
    pasta = args.input_dir
    resultados = json.loads((pasta / "desempenho/resultados.json").read_text(encoding="utf-8"))
    memoria = json.loads((pasta / "memoria/resultados.json").read_text(encoding="utf-8"))[0]
    saida = pasta / "figuras"
    saida.mkdir(exist_ok=True)
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, eixos = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    cores = {"insercoes": "#2563eb", "leituras": "#d97706", "mista": "#059669"}
    nomes = {"insercoes": "Inserções", "leituras": "Consultas", "mista": "Mista"}
    for eixo, campo, titulo in zip(eixos, ("segundos", "operacoes_por_segundo"), ("Tempo total (s)", "Operações por segundo")):
        for cenario in cores:
            ns = sorted({r["tamanho"] for r in resultados if r["cenario"] == cenario})
            grupos = [[r[campo] for r in resultados if r["cenario"] == cenario and r["tamanho"] == n] for n in ns]
            medianas = [statistics.median(g) for g in grupos]
            erros = [[m - min(g) for m, g in zip(medianas, grupos)], [max(g) - m for m, g in zip(medianas, grupos)]]
            eixo.errorbar(ns, medianas, yerr=erros, marker="o", capsize=4, color=cores[cenario], label=nomes[cenario])
        eixo.set(xscale="log", yscale="log", xlabel="N: operações medidas", ylabel=titulo, title=titulo)
        eixo.set_xticks(ns, [str(n) for n in ns])
        eixo.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        eixo.grid(alpha=0.2, which="both")
        eixo.legend()
    fig.suptitle("Motor atual • Linux/WSL • mediana e mínimo–máximo de 3 repetições\nEscalas logarítmicas; seed 20261207", fontsize=13)
    for extensao in ("png", "svg"):
        fig.savefig(saida / f"desempenho.{extensao}", dpi=180)
    plt.close(fig)

    fig, eixo = plt.subplots(figsize=(8, 5), layout="constrained")
    valores = [memoria["bytes_base_depois"] / 2**20, memoria["limite_virtual_bytes"] / 2**20, memoria["pico_memoria_bytes"] / 2**20]
    barras = eixo.bar(["Arquivo da base", "Limite virtual\nRLIMIT_AS", "Pico residente\ndo processo"], valores, color=["#2563eb", "#64748b", "#059669"], width=0.6)
    eixo.bar_label(barras, labels=[f"{v:.2f} MiB" for v in valores], padding=5)
    eixo.set(ylabel="MiB", ylim=(0, max(valores) * 1.2), title="Base maior que o limite virtual aplicado • uma execução")
    eixo.text(0.5, -0.2, "14.000 valores de 4.096 bytes + 20 consultas de amostra\nArquivo, espaço virtual e RSS são grandezas distintas; cache do SO fica fora do limite.", transform=eixo.transAxes, ha="center", fontsize=10)
    for extensao in ("png", "svg"):
        fig.savefig(saida / f"memoria.{extensao}", dpi=180)
    plt.close(fig)
    print(f"Gráficos salvos em {saida}")


if __name__ == "__main__":
    main()

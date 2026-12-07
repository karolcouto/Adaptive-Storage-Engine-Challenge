# Experimentos da versão atual

> O repositório preserva métricas, ambientes, gráficos, logs e cargas/respostas pequenas. Bases binárias e a carga grande de memória são regeneradas pelo comando de reprodução do README.

Motor medido: `src/engine.py`, SHA256 `c661bf7fab6ea5027064748ff4074869b66ce4af745c9c2a2baa3994c1f1598c`.
Ambiente: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.39, Python 3.12.3.

## Desempenho

Três repetições por cenário e tamanho, seed 20261207. N é a quantidade de operações medidas.
Consultas e carga mista recebem N inserções de preparo fora do tempo medido.

| Cenário | N | Mediana (s) | Mín–máx (s) | Mediana op/s | Pico máximo (MiB) | Base final mediana (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| insercoes | 200 | 0.436726 | 0.383404–0.531062 | 458.0 | 18.75 | 0.0287 |
| leituras | 200 | 0.997025 | 0.967905–1.252027 | 200.6 | 18.75 | 0.0287 |
| mista | 200 | 0.802500 | 0.748689–0.991819 | 249.2 | 18.88 | 0.0401 |
| insercoes | 800 | 2.416840 | 1.625225–3.062081 | 331.0 | 19.00 | 0.1168 |
| leituras | 800 | 12.153950 | 11.477051–14.074315 | 65.8 | 19.00 | 0.1168 |
| mista | 800 | 7.620420 | 7.447847–7.984834 | 105.0 | 19.00 | 0.1604 |
| insercoes | 2000 | 7.005141 | 5.701238–7.137892 | 285.5 | 19.38 | 0.2917 |
| leituras | 2000 | 59.708946 | 56.318264–62.657087 | 33.5 | 19.38 | 0.2917 |
| mista | 2000 | 44.346465 | 36.480079–69.435816 | 45.1 | 19.38 | 0.4022 |

## Memória

Uma execução: 14.000 valores de 4.096 bytes e 20 consultas de amostra.
Base: 55.02 MiB; limite virtual aplicado: 48 MiB; pico residente: 18.75 MiB.
Tempo: 158.598893 s. Respostas corretas: 14020.

O processo operou com base maior que seu limite de endereçamento virtual. O limite não representa toda a RAM do computador nem limita o cache global do sistema.

## Validação e limites

Todas as 59020 respostas dos experimentos foram conferidas com um dicionário independente, fora do processo medido. Cada worker também verificou a integridade da base.
A suíte passou antes das medições; consulte testes.log. Os fontes medidos estão preservados em arquivos .py.txt.
O tempo inclui abertura e validação da base, JSONL, operações e escrita das respostas. Exclui preparo, comparação com o oráculo e verificação final de integridade.
O pico de memória inclui interpretador e preparo, mas exclui o oráculo. Disco significa tamanho lógico da base, não espaço físico alocado.
Valores de desempenho variam aproximadamente de 64 a 192 bytes. Leituras usam chaves uniformes, incluindo ausentes; carga mista usa probabilidades de 35% PUT, 50% GET e 15% DELETE.
A ordem dos cenários é fixa; não houve limpeza de cache. WSL e arquivos em /mnt/c influenciam os tempos. Três repetições com uma seed caracterizam estas cargas; não provam complexidade assintótica nem desempenho em outros computadores.
O cenário de memória tem apenas uma execução e consulta uma amostra de 20 chaves.

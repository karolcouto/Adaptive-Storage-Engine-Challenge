# Resultados dos experimentos locais

> Publicação: métricas, cargas e respostas pequenas estão no repositório. As bases binárias são regeneradas pelos scripts e não são versionadas.

Todas as respostas foram comparadas com um oráculo independente no processo coordenador.
Cada medição usa uma base nova e um processo separado. O tempo inclui abertura, recuperação,
JSONL, execução e escrita das respostas. A preparação e o oráculo ficam fora do tempo medido.

Ambiente: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.39; Python 3.12.3; 6 CPUs lógicas disponíveis.
Fonte do motor: `src/engine.py`.
SHA256 do motor: `c661bf7fab6ea5027064748ff4074869b66ce4af745c9c2a2baa3994c1f1598c`.

| Cenário | N | Repetições | Tempo mediano s | Operações/s medianas | Pico memória máximo MiB | Base final MiB | Crescimento MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| insercoes | 200 | 3 | 0.436726 | 458.0 | 18.75 | 0.0287 | 0.0287 |
| leituras | 200 | 3 | 0.997025 | 200.6 | 18.75 | 0.0287 | 0.0000 |
| mista | 200 | 3 | 0.802500 | 249.2 | 18.88 | 0.0401 | 0.0114 |
| insercoes | 800 | 3 | 2.416840 | 331.0 | 19.00 | 0.1168 | 0.1167 |
| leituras | 800 | 3 | 12.153950 | 65.8 | 19.00 | 0.1168 | 0.0000 |
| mista | 800 | 3 | 7.620420 | 105.0 | 19.00 | 0.1604 | 0.0437 |
| insercoes | 2000 | 3 | 7.005141 | 285.5 | 19.38 | 0.2917 | 0.2917 |
| leituras | 2000 | 3 | 59.708946 | 33.5 | 19.38 | 0.2917 | 0.0000 |
| mista | 2000 | 3 | 44.346465 | 45.1 | 19.38 | 0.4022 | 0.1104 |

## Memória e validade das medições

O pico inclui o interpretador e a preparação do processo medido. O oráculo usa RAM em outro processo.
No Windows, a métrica é PeakWorkingSetSize; no Unix, ru_maxrss. As métricas não incluem o cache global do SO.
A base maior que o pico observado demonstra uso de memória menor que o tamanho da base;
somente uma execução com limite aplicado e base maior que esse limite demonstra o caso sob limite imposto.

## Limitações

Os resultados são deste computador e desta execução. Não são notas nem resultados do ED2Bench oficial.
O limite Linux RLIMIT_AS limita espaço de endereçamento virtual, não somente RSS. No Windows este script mede memória, mas não impõe limite.
Não limpamos o cache do sistema operacional. As repetições de um caso usam a mesma seed e a mesma carga.
O tempo inclui a verificação inicial do arquivo; execuções curtas sofrem influência maior desse custo.
Não há comparação com outras arquiteturas; leituras sequenciais e versões antigas limitam o desempenho e o espaço.
Os JSONs e as cargas de cada execução ficam nas subpastas para reprodução e auditoria.

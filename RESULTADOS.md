# Resultados da versão atual — 7 de dezembro de 2026

Motor medido: `src/engine.py`, SHA256 `c661bf7fab6ea5027064748ff4074869b66ce4af745c9c2a2baa3994c1f1598c`. As cópias dos fontes, os hashes e o ambiente estão na [pasta da campanha](experimentos/2026-12-07/linux/validacao.json).

## Validação pública e testes

Os workloads foram executados em processos separados, preservando a mesma pasta de dados:

| Workload | Respostas corretas | Verificador |
|---|---:|---|
| `persistence-setup.jsonl` | 8 de 8 | PASS |
| `persistence-restart.jsonl` | 5 de 5 | PASS |

Após reiniciar, a chave 10 conservou `alfa-v2`, a chave 20 permaneceu ausente e sua reinserção como `beta-reinserido` funcionou. Os VERIFY retornaram `ok`. Os comandos estão no [README](README.md).

A suíte tem **39 testes aprovados no Linux/WSL**, conforme [testes.log](experimentos/2026-12-07/linux/testes.log). Cobre operações, UTF-8, uint64, corrupção, cauda incompleta, interrupção de processo, fsync, contrato e persistência. O teste aleatório de reinícios usa seeds 7, 42 e 20261202, com 2.049 respostas comparadas a um dicionário independente em 18 processos.

## Método e desempenho

Ambiente Linux/WSL, Python 3.12.3; detalhes em `ambiente.json`. Seed 20261207; processo e base novos a cada medição. Três repetições por cenário e N, totalizando **27 medições de desempenho**. Valores variam aproximadamente de 64 a 192 bytes. Consultas e carga mista recebem N inserções de preparo fora do tempo. Consultas incluem chaves ausentes; a carga mista usa probabilidades de 35% PUT, 50% GET e 15% DELETE.

O tempo inclui abertura/validação, JSONL, operações e gravação das respostas. Exclui preparo, oráculo e VERIFY final. O pico inclui interpretador e preparo, sem o dicionário do oráculo no coordenador. Disco é tamanho lógico do arquivo. A tabela usa ponto como separador decimal.

| Cenário | N | Tempo mediano (s) | Mín–máx (s) | Operações/s medianas |
|---|---:|---:|---:|---:|
| Inserções | 200 | 0.436726 | 0.383404–0.531062 | 458.0 |
| Consultas | 200 | 0.997025 | 0.967905–1.252027 | 200.6 |
| Misto | 200 | 0.802500 | 0.748689–0.991819 | 249.2 |
| Inserções | 800 | 2.416840 | 1.625225–3.062081 | 331.0 |
| Consultas | 800 | 12.153950 | 11.477051–14.074315 | 65.8 |
| Misto | 800 | 7.620420 | 7.447847–7.984834 | 105.0 |
| Inserções | 2000 | 7.005141 | 5.701238–7.137892 | 285.5 |
| Consultas | 2000 | 59.708946 | 56.318264–62.657087 | 33.5 |
| Misto | 2000 | 44.346465 | 36.480079–69.435816 | 45.1 |

As consultas perderam taxa de processamento conforme aumentaram a quantidade de operações e a base pesquisada, compatível com o percurso sequencial do histórico. Inserções tiveram menor mediana em cada escala, mas sua taxa também caiu. A faixa ampla da carga mista de N=2.000 mostra variação relevante; os tempos não comprovam uma complexidade assintótica.

## Memória sob limite imposto

Uma execução com 14.000 valores de 4.096 bytes e 20 consultas de amostra:

| Métrica | Resultado |
|---|---:|
| Base final | 55,02 MiB |
| Limite virtual Linux RLIMIT_AS | 48 MiB |
| Pico residente observado | 18,75 MiB |
| Tempo do lote | 158,598893 s |
| Respostas corretas | 14.020 |

O processo operou com base maior que o limite virtual aplicado. Isso não significa que o computador tinha apenas 48 MiB de RAM. RLIMIT_AS limita endereçamento virtual, não todo o cache do sistema. VERIFY conferiu a integridade dos registros; os GET consultaram 20 chaves de amostra.

## Evidências, reprodução e limites

Todas as **59.020 respostas dos experimentos**, incluindo o preparo, coincidiram com o oráculo. Consulte o [resumo completo](experimentos/2026-12-07/linux/RESUMO.md), o [roteiro](experimentos/2026-12-07/APRESENTACAO.md) e os [gráficos](experimentos/2026-12-07/linux/figuras/desempenho.png).

Métricas individuais, ambientes, logs e cargas/respostas pequenas estão versionados. Bases binárias e a carga grande de memória são reproduzíveis e ficam excluídas do Git. Para reproduzir tudo em destino novo:

```bash
python3 experimentos/2026-12-07/executar.py --output-dir experimentos/locais/campanha-1
```

Não houve limpeza de cache. A ordem é fixa e os arquivos ficam em `/mnt/c` no WSL. Há uma seed, três repetições de desempenho e uma execução de memória. Os resultados se restringem às cargas e ao ambiente registrados; não há comparação com outra arquitetura. A suíte não equivale a prova formal nem a teste de corte físico de energia.

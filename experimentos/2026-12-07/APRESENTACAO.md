# Roteiro dos experimentos — versão atual

Abra primeiro o [resumo com as tabelas medidas](linux/RESUMO.md). Esta campanha usa o motor atual de `src/engine.py`; os resultados de outubro ficam como histórico.

Para colocar nos slides, use o [gráfico de desempenho](linux/figuras/desempenho.png) e o [gráfico de memória](linux/figuras/memoria.png). As versões SVG na mesma pasta permitem ampliar as figuras sem perder nitidez. No gráfico de desempenho, os dois eixos são logarítmicos e as barras mostram mínimo e máximo das três repetições.

## 1. O que investigamos

Queremos observar como o motor se comporta ao aumentar a carga e verificar se consegue trabalhar com um arquivo maior que o limite de memória do processo.

| Experimento | Carga | Pergunta |
|---|---|---|
| Inserções | N operações PUT em base nova | Como o tempo de escrita varia com N? |
| Consultas | N GET após N inserções de preparo | Como consultas se comportam quando a base cresce? |
| Misto | N operações após N inserções de preparo; probabilidades de 35% PUT, 50% GET e 15% DELETE | Como leituras e mutações se comportam juntas? |
| Memória | 14.000 PUT com valores de 4.096 bytes e 20 GET de amostra | O motor opera com base maior que o limite virtual de 48 MiB? |

Nos três primeiros cenários, N assume 200, 800 e 2.000. Há três repetições de cada combinação: **27 medições de desempenho**. O ensaio de memória é separado e tem **uma execução**.

## 2. Como os experimentos foram feitos

- Ambiente Linux/WSL, usando o Python indicado nos arquivos `ambiente.json`.
- Seed fixa 20261207; as três repetições usam a mesma carga. Cada medição começa com base e processo novos.
- Valores de desempenho variam aproximadamente de 64 a 192 bytes. Os GET têm distribuição uniforme e incluem chaves ausentes.
- O preparo dos cenários de leitura e misto fica fora do tempo medido.
- O tempo inclui abertura e validação da base, leitura do JSONL, operações e gravação das respostas. A comparação com o resultado esperado e o VERIFY final ficam fora do tempo.
- Cada resposta é comparada com um dicionário independente no processo coordenador. Esse dicionário fica fora da memória atribuída ao motor.
- A identificação SHA256 do motor e uma cópia dos fontes medidos permitem conferir qual versão foi usada.

## 3. O que mostrar ao professor — aproximadamente cinco minutos

1. **Objetivo e método (1 min).** Explique a tabela de cenários acima. Diga quais tamanhos, quantas repetições e quais métricas foram usadas.
2. **Desempenho (2 min).** Abra [linux/RESUMO.md](linux/RESUMO.md). Compare N=200 e N=2.000 dentro de cada cenário. Mostre tempo mediano, faixa mínimo–máximo e operações por segundo. Observe o resultado antes de explicar sua relação com o algoritmo.
3. **Memória (1 min).** No mesmo resumo, mostre tamanho final da base, limite virtual aplicado e pico residente. Explique que RLIMIT_AS limita o espaço de endereçamento virtual do processo, e que o cache do sistema operacional fica fora desse limite.
4. **Correção e evidências (1 min).** Mostre o final de [testes.log](linux/testes.log), o [manifesto de validação](linux/validacao.json) e uma medição individual. Explique que rapidez só é útil se as respostas estiverem corretas.

## 4. Resultados que você pode citar

| Cenário | Tempo mediano com N=200 | Tempo mediano com N=2.000 | Operações/s: N=200 → N=2.000 |
|---|---:|---:|---:|
| Inserções | 0,437 s | 7,005 s | 458,0 → 285,5 |
| Consultas | 0,997 s | 59,709 s | 200,6 → 33,5 |
| Misto | 0,803 s | 44,346 s | 249,2 → 45,1 |

Uma fala possível: “Aumentamos N em dez vezes. O tempo de consultas aumentou cerca de sessenta vezes, e a taxa caiu de 200,6 para 33,5 operações por segundo. Cada rodada maior faz mais consultas sobre uma base maior. O motor percorre o histórico para buscar cada chave, o que é compatível com essa perda de desempenho.”

As inserções tiveram a menor mediana de tempo em cada escala, mas sua taxa também caiu neste ambiente. A escrita inclui sincronização em disco, e os resultados não autorizam afirmar que a taxa é constante.

Na carga mista de N=2.000, os tempos variaram de 36,480 a 69,436 segundos. Mostre essa faixa junto da mediana de 44,346 segundos: há variação relevante entre repetições.

No ensaio de memória, a base final foi de **55,02 MiB**, com limite virtual de **48 MiB** e pico residente de **18,75 MiB**. As **14.020 respostas** estavam corretas. O lote levou 158,599 segundos neste ambiente. Esse ensaio tem somente uma execução.

No total da campanha, foram conferidas **59.020 respostas**, incluindo o preparo dos cenários de desempenho, sem divergências. Os **39 testes automatizados** também passaram antes das medições.

## 5. Como ler os números

**Tempo mediano:** o tempo central das três repetições. A faixa mínimo–máximo mostra a variação observada; três repetições não sustentam uma conclusão estatística ampla.

**Operações por segundo:** quantidade de operações medidas dividida pelo tempo. Na carga mista, esse valor mistura PUT, GET e DELETE; não é o tempo individual de cada operação.

**Pico de memória:** maior RSS observado durante a vida do processo, incluindo interpretador e preparo. Não inclui o dicionário do oráculo nem todo o cache do sistema.

**Base final:** tamanho lógico do arquivo. O crescimento pode ser positivo mesmo após DELETE, pois a exclusão acrescenta um tombstone ao histórico.

**Consultas e escala:** ao mudar N, aumentam tanto o número de consultas quanto a quantidade de registros pesquisados. A queda de operações/s indica aumento do custo médio por operação nestas cargas. GET faz busca sequencial no histórico; essa implementação ajuda a explicar o comportamento, mas os tempos sozinhos não provam uma complexidade assintótica.

**Memória:** uma base maior que o limite virtual, processada corretamente, demonstra este caso sob limite imposto. Não significa que o computador tinha somente 48 MiB de RAM, nem que todos os valores do arquivo foram consultados. O VERIFY percorre a integridade de todos os registros; os GET verificam 20 chaves de amostra.

## 6. Onde estão as provas

```text
experimentos/2026-12-07/
  APRESENTACAO.md             roteiro para a apresentação
  executar.py                comando que reproduz a campanha inteira
  linux/
    RESUMO.md                tabelas e método
    validacao.json           hashes, contagens e resultado da campanha
    testes.log               suíte executada antes das medições
    engine.py.txt            cópia exata do motor medido
    experimentos.py.txt       cópia exata do runner medido
    desempenho/
      ambiente.json          ambiente, seed, parâmetros e hash
      resultados.json        27 medições individuais
      relatorio.md           tabela gerada pelo runner
      leituras_n200_r1/      exemplo de uma rodada completa
    memoria/
      ambiente.json
      resultados.json        medição de memória
      relatorio.md
      memoria_n14000_r1/     rodada completa do ensaio de memória
```

Cada rodada completa contém `preparo.jsonl`, `workload.jsonl`, respostas, `base.bin`, configuração e `metricas_worker.json`. Todos esses arquivos estão liberados no `.gitignore` para compartilhar as evidências completas com o grupo, junto dos relatórios, ambientes, gráficos e resultados agregados.

Os [experimentos históricos de desempenho](../../resultados_experimentos/relatorio.md) e o [ensaio histórico de memória](../../resultados_memoria/relatorio.md) também estão liberados para versionamento, com suas cargas, respostas e bases. Eles usam uma versão anterior do motor e devem ser identificados como histórico; para apresentar a versão atual, use os resultados da pasta `linux` desta campanha.

## 7. Como reproduzir

Dentro da pasta `Trab`, no terminal Ubuntu/WSL:

```bash
python3 experimentos/2026-12-07/executar.py --output-dir experimentos/2026-12-07/linux_repeticao
```

Ou, pelo PowerShell, também dentro de `Trab`:

```powershell
wsl --cd "$((Get-Location).Path)" -- python3 experimentos/2026-12-07/executar.py --output-dir experimentos/2026-12-07/linux_repeticao
```

A pasta de destino deve ser nova. O comando executa a suíte, desempenho e memória em sequência; recusa Windows nativo porque esta campanha exige o limite Linux RLIMIT_AS. Para outra rodada, use outro nome de pasta. Na apresentação, use os resultados já concluídos; repetir a campanha completa pode levar vários minutos.

Para uma demonstração curta de funcionamento do runner pelo Windows, sem limite de memória imposto:

```powershell
py experimentos.py --sizes 200 --repetitions 1 --seed 20261207 --output-dir resultados_demo_professor
```

Essa demonstração gera três medições pequenas e não substitui a campanha principal.

Os gráficos podem ser regenerados separadamente com `py experimentos/2026-12-07/gerar_graficos.py` dentro de `Trab`, em um Python com matplotlib instalado. A suíte e os experimentos usam apenas a biblioteca padrão e não dependem dessa ferramenta de gráficos.

## 8. Limitações que precisam acompanhar a conclusão

Não houve limpeza de cache, a ordem dos cenários é fixa, e o ambiente usa WSL com arquivos na unidade Windows. Os resultados dependem desse ambiente, do armazenamento, das sincronizações e da carga. Não compare diretamente com os números antigos como se apenas o código tivesse mudado. Não há comparação com outra arquitetura, nem ensaios com várias seeds. O cenário de memória tem uma única execução.

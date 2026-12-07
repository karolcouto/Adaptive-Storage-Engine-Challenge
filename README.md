# Adaptive Storage Engine Challenge — ED2 2026.2

Mecanismo persistente de chave e valor em Python, com PUT, GET, DELETE e VERIFY em JSONL. Usa arquivo binário próprio e valores UTF-8 de tamanho variável, sem banco de dados pronto nem índice de todas as chaves na RAM.

**Integrantes:** Gabriel Corrêa, Karoline Couto, Lívia de Paula e Lucas Gillan.

| Material | Conteúdo |
|---|---|
| [report.pdf](report.pdf) | Relatório: arquitetura, persistência, resultados e contribuições |
| [RESULTADOS.md](RESULTADOS.md) | Validação pública e resultados atuais |
| [Roteiro de apresentação](experimentos/2026-12-07/APRESENTACAO.md) | Método, gráficos, falas sugeridas e demonstração |
| [Resumo das medições](experimentos/2026-12-07/linux/RESUMO.md) | Tabelas de desempenho e memória |

## Requisitos e execução

Python 3.10 ou superior e shell POSIX para `run.sh`; ambiente de referência Linux. Motor, testes e experimentos usam apenas a biblioteca padrão, sem instalação de pacotes ou compilação. A campanha registrada usou Ubuntu/WSL com Python 3.12.3. Apenas a ferramenta opcional de gráficos exige matplotlib.

Na raiz do repositório, em Linux/WSL:

```bash
./run.sh --data-dir ./base_demo --input workload_exemplo.jsonl --output resultados.jsonl
python3 -m unittest discover -v
```

O script está versionado com permissão de execução. Se o modo não for preservado ao extrair um ZIP, execute `chmod +x run.sh`.

Contrato obrigatório:

```bash
./run.sh --data-dir CAMINHO --input CAMINHO --output CAMINHO
```

`run.sh` localiza `src/engine.py` em relação à sua pasta. Os argumentos são relativos ao diretório de execução; use aspas em caminhos com espaços. A pasta de dados e `dados.bin` são criados quando ausentes. Uma base existente é preservada e validada. O diretório de saída deve existir, salvo quando for a própria pasta de dados criada pela execução.

No Windows, o lançador Python usa a mesma implementação:

```powershell
py engine.py run --data-dir base_demo --input workload_exemplo.jsonl --output resultados.jsonl
py -m unittest discover -v
```

O ensaio com limite virtual de memória requer Linux/WSL.

## Validação pública de persistência

Os workloads e o verificador fornecidos estão em `workloads/public/` e `scripts/check_results.py`. Comece com `data-publica` ausente ou vazia. Preserve a mesma pasta entre as fases; cada chamada inicia um processo novo:

```bash
./run.sh --data-dir ./data-publica --input workloads/public/persistence-setup.jsonl --output setup-results.jsonl
python3 scripts/check_results.py workloads/public/persistence-setup.expected.jsonl setup-results.jsonl

./run.sh --data-dir ./data-publica --input workloads/public/persistence-restart.jsonl --output restart-results.jsonl
python3 scripts/check_results.py workloads/public/persistence-restart.expected.jsonl restart-results.jsonl
```

Resultados conferidos: `PASS: 8 respostas conferidas.` e `PASS: 5 respostas conferidas.` Para repetir o par completo, use outra pasta vazia em ambas as fases. Não execute `init` entre elas.

## Protocolo JSONL

Entrada e saída são arquivos UTF-8 com um objeto JSON por linha. As operações são sequenciais e a resposta preserva o `id` recebido. A unicidade dos IDs é uma precondição do workload.

```json
{"id":1,"op":"put","key":91,"value":"ação"}
{"id":2,"op":"get","key":91}
{"id":3,"op":"delete","key":91}
{"id":4,"op":"get","key":91}
{"id":5,"op":"verify"}
```

Respostas:

```json
{"id":1,"status":"ok"}
{"id":2,"status":"ok","value":"ação"}
{"id":3,"status":"ok"}
{"id":4,"status":"not_found"}
{"id":5,"status":"ok"}
```

A chave é uint64, de 0 a 18446744073709551615, sem conversão por ponto flutuante. PUT exige texto, inclusive vazio. DELETE ausente retorna `ok` e registra uma tombstone. VERIFY não exige chave e não modifica o arquivo.

Falhas por operação recebem resposta explícita, e o lote continua quando possível:

```json
{"id":6,"status":"error","message":"Descrição da falha"}
```

JSON inválido, campos repetidos, ausência de `id` ou um ID sem representação JSON UTF-8 recebem `id: null`, pois não há identificador confiável. Linhas vazias também recebem erro. Base corrompida não é recriada: o lote responde com erros. Falhas de entrada/saída que impedem ler o workload ou gravar respostas encerram o processo com código diferente de zero. Diagnósticos vão para stderr; respostas ficam em `--output`. Base, entrada e saída devem ser arquivos distintos.

## Arquitetura e formato persistente

`dados.bin` começa com os oito bytes `ED2KV002`. Cada PUT ou DELETE acrescenta um registro ao histórico; a última operação válida de uma chave define seu estado. GET percorre os cabeçalhos e recupera o último valor vigente.

| Campo do registro | Bytes | Finalidade |
|---|---:|---|
| Tipo | 1 | PUT = 1; DELETE = 2 |
| Chave | 8 | Inteiro uint64 |
| Comprimento | 8 | Tamanho do valor em bytes |
| CRC32 do cabeçalho | 4 | Protege tipo, chave e comprimento |
| Valor | N | Texto UTF-8; vazio no DELETE |
| CRC32 do registro | 4 | Protege cabeçalho e valor |

Inteiros usam little-endian. Cada registro ocupa `25 + N` bytes; a base ocupa `8 + soma(25 + N)` bytes. O CRC do cabeçalho é conferido antes do comprimento declarado. CRC32 detecta alterações acidentais, sem autenticação criptográfica.

Cada mutação executa `flush()` e `os.fsync()` antes da confirmação. Na reabertura, o motor valida o histórico e pode descartar apenas uma gravação final incompleta. Corrupção completa causa erro e preservação do arquivo. VERIFY verifica integridade sem reparo. Criação e migração usam arquivo temporário; no Linux, a publicação também sincroniza o diretório.

## Custos, memória e limitações

| Operação | Custo principal |
|---|---|
| Abertura e VERIFY | Proporcional ao tamanho da base |
| PUT | Proporcional ao tamanho do valor, mais sincronização |
| DELETE | Registro fixo de 25 bytes, mais sincronização |
| GET | Proporcional ao histórico, mais o valor retornado |

A validação lê valores em blocos de até 64 KiB. O motor não guarda toda a base nem um dicionário de todas as chaves na RAM. Um valor individual e sua linha JSONL precisam caber na memória.

GET é sequencial. O histórico cresce com atualizações e exclusões, sem compactação ou reaproveitamento. Uma única instância deve acessar a base por vez; não há concorrência, transações de várias operações ou ACID completo. Os testes incluem interrupção real de processo, mas não corte físico de energia. Recuperação de cauda incompleta não reconstrói dados corrompidos arbitrariamente.

## Testes e experimentos atuais

A suíte tem 39 testes, cobrindo armazenamento/JSONL, contrato de execução, reinícios, corrupção e integração do runner. Os arquivos são `test_engine.py` e `tests/test_*.py`. A campanha Linux registrou os 39 aprovados. No Windows, o teste exclusivo de shell POSIX é ignorado.

Os [experimentos de 7 de dezembro](experimentos/2026-12-07/linux/RESUMO.md) têm 27 medições de desempenho: inserções, consultas e carga mista com N = 200, 800 e 2.000, três repetições e seed 20261207. O ensaio separado de memória produziu base de 55,02 MiB sob limite virtual Linux de 48 MiB, com pico residente de 18,75 MiB. Foram conferidas 59.020 respostas, incluindo o preparo, sem divergências.

Para reproduzir a campanha, em Linux/WSL, use uma pasta de destino nova:

```bash
python3 experimentos/2026-12-07/executar.py --output-dir experimentos/locais/campanha-1
```

O comando executa testes, desempenho e memória em sequência. As execuções locais ficam ignoradas pelo Git. Os resultados publicados preservam métricas, ambientes, gráficos, logs e cargas/respostas pequenas. Bases binárias e a carga grande de memória são geradas novamente pelo script e não fazem parte da versão publicada.

Não houve limpeza de cache e a ordem dos cenários é fixa. Os arquivos foram medidos em `/mnt/c` no WSL. Três repetições e uma seed caracterizam essas cargas; não provam complexidade assintótica nem desempenho em outros ambientes. O ensaio de memória tem uma execução e consulta 20 chaves de amostra.

## Organização e entrega

`src/engine.py` contém o motor; `run.sh` é a entrada de avaliação; `engine.py` permite a execução pelo Python. `experimentos.py` gera cargas e mede o motor. `tests/`, `test_engine.py`, `workloads/` e `scripts/check_results.py` permitem validar a implementação. `experimentos/2026-12-07/` contém a campanha apresentada pelo grupo.

O guia fornecido pede um ZIP no Moodle com `README.md`, `run.sh`, `src/`, `tests/` e `report.pdf` na raiz. Preserve também os arquivos auxiliares usados pelos testes. Exclua do ZIP resultados gerados, datasets grandes, caches e diretórios de IDE. O link do GitHub deve ser enviado conforme a orientação da disciplina.

## AI-Assisted Engineering

Ferramentas de IA generativa apoiaram implementação, depuração, elaboração e revisão de testes, auditoria e organização dos experimentos e da documentação. As contribuições dos integrantes estão em [report.pdf](report.pdf).

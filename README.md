# Mecanismo de armazenamento persistente de ED2 — entrega única

Este projeto implementa um mecanismo persistente de chave e valor em Python. O núcleo usa um histórico de operações em arquivo binário, sem banco de dados pronto e sem carregar todas as chaves na RAM. Inclui PUT, GET, DELETE e VERIFY em JSONL, valores de tamanho variável, verificação com CRC32 e recuperação de cauda incompleta.

A execução segue o guia de submissão do Adaptive Storage Engine Challenge: Linux, script `run.sh` e uma resposta JSON por operação. A edição atual tem uma entrega única; SCAN, índices adicionais, compactação, adaptação e recuperação após crash não são requisitos.

Identificação pendente antes da entrega: preencher o número do grupo e os nomes dos quatro integrantes. Entrega indicada no guia: 7 de dezembro de 2026, às 23h59 de Brasília; apresentação em 8 de dezembro.

## Execução

Requer Python 3.10 ou superior e shell POSIX para `run.sh`. Todas as dependências Python fazem parte da biblioteca padrão; não há pacotes para instalar nem compilação. A versão atual foi validada com Python 3.12.3 no Ubuntu/WSL e Python 3.14.4 no Windows. No Ubuntu, se necessário, instale o interpretador com `sudo apt install python3`.

No Linux, dentro da pasta do projeto:

```bash
chmod +x run.sh
./run.sh --data-dir ./base_demo --input workload_exemplo.jsonl --output resultados.jsonl
python3 -m unittest discover -v
```

Contrato obrigatório:

```bash
./run.sh --data-dir CAMINHO --input CAMINHO --output CAMINHO
```

O script localiza `src/engine.py` em relação à própria pasta e aceita caminhos com espaços quando entre aspas. Caminhos dos argumentos são relativos ao diretório de onde o comando é executado. A pasta de dados e `dados.bin` são criados automaticamente quando ausentes. Uma base existente é aberta e preservada; não execute `init` entre as duas fases de persistência. A saída pode ficar diretamente na pasta de dados criada pela execução; outros diretórios usados para a saída devem existir.

No Windows, dentro da pasta do projeto:

```powershell
py engine.py run --data-dir base_demo --input workload_exemplo.jsonl --output resultados.jsonl
py engine.py verify --data-dir base_demo
py engine.py describe
py -m unittest discover -v
```

O comando opcional `init` cria explicitamente uma base vazia e recusa substituir uma base existente. Para outro teste independente, escolha outro diretório.

Os lançadores auxiliares `engine.py` e `engine`, na raiz do projeto, encaminham para a mesma implementação em `src/engine.py`. Os comandos Windows anteriores continuam válidos. O launcher `engine` também está disponível no Linux:

```bash
chmod +x engine
./engine run --data-dir base_demo_linux --input workload_exemplo.jsonl --output resultados_linux.jsonl
./engine verify --data-dir base_demo_linux
./engine describe
```

A avaliação usa `run.sh`. Docker não é necessário.

## Validação pública de persistência

Os workloads e o verificador originais estão em `workloads/public/` e `scripts/check_results.py`. Use uma pasta de dados nova para a primeira fase e preserve-a para a segunda. Cada chamada de `run.sh` inicia um processo novo:

```bash
./run.sh --data-dir ./data-publica --input workloads/public/persistence-setup.jsonl --output setup-results.jsonl
python3 scripts/check_results.py workloads/public/persistence-setup.expected.jsonl setup-results.jsonl

./run.sh --data-dir ./data-publica --input workloads/public/persistence-restart.jsonl --output restart-results.jsonl
python3 scripts/check_results.py workloads/public/persistence-restart.expected.jsonl restart-results.jsonl
```

Resultado validado: `PASS: 8 respostas conferidas.` e `PASS: 5 respostas conferidas.` Para repetir o par completo, escolha outra pasta vazia em ambos os comandos; o setup presume estado inicial vazio.

## Usar um arquivo diretamente

```powershell
py engine.py put dados_v2.bin 91 "Karoline"
py engine.py get dados_v2.bin 91
py engine.py delete dados_v2.bin 91
py engine.py verify dados_v2.bin
py engine.py recover dados_v2.bin
py engine.py run --file dados_v2.bin --input workload_exemplo.jsonl --output resultados.jsonl
```

O cabeçalho determina a versão, não o nome do arquivo. Em `--data-dir`, o arquivo interno se chama `dados.bin`, mas usa o formato v2. O antigo arquivo dos primeiros passos só precisa de migração se ainda usar v1:

```powershell
py engine.py migrate dados.bin dados_v2.bin
```

A migração conserva a origem e recusa substituir um destino existente. Uma base v2 não precisa ser migrada novamente.

## Protocolo JSONL

Um objeto JSON UTF-8 por linha. Operações são processadas na ordem e respostas copiam o `id` recebido. A unicidade dos IDs é uma precondição do workload, conforme o enunciado; o engine não mantém um conjunto de todos os IDs na RAM.

```json
{"id":1,"op":"put","key":91,"value":"Karoline"}
{"id":2,"op":"get","key":91}
{"id":3,"op":"delete","key":91}
{"id":4,"op":"get","key":91}
{"id":5,"op":"verify"}
```

Respostas correspondentes:

```json
{"id":1,"status":"ok"}
{"id":2,"status":"ok","value":"Karoline"}
{"id":3,"status":"ok"}
{"id":4,"status":"not_found"}
{"id":5,"status":"ok"}
```

A chave é um inteiro entre 0 e 18446744073709551615, sem conversão por ponto flutuante. PUT exige texto UTF-8 de tamanho variável; valor vazio é válido. VERIFY não exige `key` e confere identificação, cabeçalhos, comprimentos, CRCs e UTF-8, sem acrescentar ou reparar registros.

DELETE ausente retorna `ok` e grava uma tombstone: a exclusão é idempotente. O pacote público fornecido não cobre DELETE ausente; confira essa convenção e o tipo dos valores com o protocolo formal disponível no Moodle. SCAN não é suportado nem exigido nesta edição.

O lote lê uma linha e escreve uma resposta por vez. Uma única instância do engine permanece aberta durante o lote. Respostas ficam em `--output`; diagnósticos de `run` vão para stderr. Base, entrada e saída devem ser arquivos distintos. A saída de uma execução anterior pode ser substituída.

Erros de uma operação produzem resposta explícita, preservando o `id`, e o processamento segue para a próxima linha:

```json
{"id":6,"status":"error","message":"Linha 6: A chave deve ser um inteiro entre 0 e 2**64 - 1."}
```

Uma linha com JSON inválido, campos repetidos, ausência de `id` ou um `id` sem representação JSON UTF-8 recebe `id: null`, pois não há identificador confiável para copiar. Linhas vazias também recebem resposta de erro. Essa é a convenção defensiva local para entradas fora do protocolo. IDs presentes em operações JSON válidas são copiados sem conversão.

Falha ao abrir ou validar a base gera erro para cada operação, sem recriar uma base corrompida. Após falha de escrita ou integridade, novas operações não recebem sucesso usando a mesma instância. Erros de entrada e saída que impedem ler o workload ou gravar respostas encerram o programa com código diferente de zero e diagnóstico em stderr. Um lote cujas respostas foram todas gravadas termina com código zero, mesmo que haja respostas `error`; o resultado de cada operação está no JSONL.

## Organização do arquivo

Cada mutação acrescenta um registro ao final. A última operação válida da chave determina seu estado: PUT define seu valor e DELETE a torna ausente. Versões antigas continuam no histórico.

| Elemento do formato v2 | Bytes | Função |
|---|---:|---|
| Identificação `ED2KV002`, uma vez por arquivo | 8 | Reconhecer o formato |
| Tipo, por registro | 1 | PUT = 1; DELETE = 2 |
| Chave | 8 | uint64 sem sinal |
| Tamanho do valor | 8 | Quantidade de bytes UTF-8 |
| CRC32 do cabeçalho | 4 | Proteger tipo, chave e tamanho |
| Valor | N | Conteúdo variável; DELETE tem N = 0 |
| CRC32 do cabeçalho e valor | 4 | Detectar alteração no registro |

Inteiros usam little-endian. Cada registro ocupa `25 + N` bytes; a base ocupa `8 + soma(25 + N)` bytes. O cabeçalho de registro usa `struct.Struct("<BQQ")` e os CRCs usam `struct.Struct("<I")`.

CRC32 fornece integridade básica, sem autenticação criptográfica. O CRC do cabeçalho é conferido antes de confiar no comprimento declarado. Isso ajuda a distinguir tamanho danificado de gravação final incompleta.

## Algoritmos e memória

| Operação | Estratégia e custo principal |
|---|---|
| Abertura | Valida todo o histórico; custo proporcional ao tamanho da base |
| PUT | Acrescenta um registro; custo proporcional ao valor, mais fsync |
| DELETE | Acrescenta registro fixo de 25 bytes, mais fsync |
| GET | Percorre cabeçalhos e lê o último valor; custo proporcional ao histórico, mais valor retornado |
| verify | Confere cabeçalhos, CRCs e UTF-8; custo proporcional ao tamanho da base |

A validação lê valores em blocos de até 64 KiB. GET não constrói um dicionário ou índice de todas as chaves. O consumo depende de buffers e do valor corrente, não de toda a base. Um valor individual e sua linha JSONL ainda precisam caber na memória disponível.

A classe `Engine` abre e recupera uma vez para várias operações. Os atalhos Python `put(caminho, ...)`, `get(caminho, ...)` e `delete(caminho, ...)` abrem uma instância por chamada. O benchmark usa `run` e reutiliza a instância durante cada lote.

A organização foi escolhida por simplificar valores variáveis, atualizações e recuperação. Seus custos são consultas sequenciais e crescimento do histórico. Não há compactação ou reaproveitamento de registros antigos nesta entrega.

## Persistência e recuperação

Cada mutação executa `flush()` e `os.fsync()` antes da resposta de sucesso. Uma operação interrompida antes de ser confirmada pode sobreviver integralmente ou ser descartada se estiver incompleta.

Na abertura, o engine valida a identificação e os registros. Se o último estiver incompleto, trunca somente a partir do fim do último registro válido e sincroniza. Checksum incorreto, tipo inválido ou UTF-8 inválido causam erro e preservação do arquivo. Valores danificados arbitrariamente não são reconstruídos.

`verify` apenas examina e falha diante de cauda incompleta. `recover` executa explicitamente o mesmo reparo de cauda usado na abertura. Após falha de escrita, a instância recusa novas operações; deve ser fechada e reaberta para recuperar.

Criação e migração montam uma base temporária antes da publicação. No Linux a publicação também sincroniza o diretório. Os testes cobrem interrupção abrupta de processo; não foi realizado corte de energia ou teste de falha física do dispositivo. Não há ACID completo.

Uma única instância deve acessar cada base por vez. Não há coordenação entre processos concorrentes, múltiplos escritores ou transações com várias operações.

## Testes

```powershell
py -m unittest discover -v
```

São 39 testes: 26 de armazenamento/JSONL em `test_engine.py`, dez do contrato em `tests/test_contrato.py`, dois de reinicialização em `tests/test_reinicios.py` e um de integração dos experimentos em `tests/test_experimentos.py`. Cobrem atualizações, exclusões, reinserções, valores vazios e UTF-8, extremos uint64, corrupção, fsync, migração, erros por operação, criação automática e persistência em processos separados. O teste público usa o verificador original. Outro teste executa `run.sh` fora da pasta do projeto, com caminhos contendo espaços.

No Linux, os 39 testes passaram. No Windows, 38 passaram e o teste exclusivo de shell POSIX foi ignorado; ele foi validado no Ubuntu/WSL. Para executar apenas os testes do contrato: `py -m unittest -v tests.test_contrato` (ou `python3` no Linux).

O teste aleatório usa seeds 7, 42 e 20261202. Cada seed executa seis processos novos sobre a mesma base e compara todas as respostas com um dicionário independente, incluindo o estado completo após cada reinício. São 2.049 respostas conferidas em 18 execuções. Outro cenário confirma que operações inválidas não modificam os dados já confirmados.

A recuperação é testada cortando o último PUT e o último DELETE em cada byte possível. Outro teste encerra um processo filho durante escrita parcial. Os testes usam diretórios temporários próprios.

## Experimentos reproduzíveis

```powershell
py experimentos.py
```

Gera inserções, leituras e operações mistas em N = 200 e N = 800, com três repetições e seed 20261015. Repetições de um caso têm a mesma carga; cada medição usa processo e base novos. Valores variam aproximadamente entre 64 e 192 bytes. A pasta padrão `resultados_experimentos` não pode existir previamente.

```powershell
py experimentos.py --output-dir resultados_experimentos_2
py experimentos.py --sizes 500 2000 --repetitions 3 --seed 42 --output-dir outro_cenario
```

O runner gera JSONL e executa o engine em outro processo. Um oráculo de dicionário no coordenador confere todas as respostas, fora da memória atribuída ao engine. O tempo inclui abertura e validação inicial, JSONL, operações e respostas; exclui preparação inicial e conferência pelo oráculo.

A métrica de disco é o tamanho lógico da base. Cada pasta contém `ambiente.json`, `resultados.json`, `relatorio.md` e subpastas com cargas, bases, respostas e métricas. O relatório usa medianas; o JSON preserva cada repetição. `engine_arquivo` identifica `src/engine.py`, e `engine_sha256` é calculado sobre esse fonte real. O teste do runner confere essas informações executando-o a partir de outra pasta.

## Experimento de memória

```powershell
py experimentos.py --memory-test
```

Grava 14.000 valores de 4.096 bytes e consulta 20 chaves de amostra, produzindo base de aproximadamente 55 MiB. Usa a pasta separada `resultados_memoria`.

No Linux, o processo medido recebe limite de 48 MiB de espaço de endereçamento com RLIMIT_AS. No Windows, o script mede PeakWorkingSetSize por GetProcessMemoryInfo, mas não impõe esse limite. O relatório registra se houve limite e se a base excedeu o limite e o pico observado.

Na execução Windows completa salva em `resultados_memoria`, a base de 55,02 MiB foi processada com pico de 22,03 MiB e tempo de 15,305441 s. Um resumo separado registra outra rodada de 10,593645 s e 22,04 MiB; as rodadas não devem ser misturadas. O ensaio Linux de referência operou com limite virtual imposto de 48 MiB. Esses experimentos são históricos, anteriores à atualização do protocolo; seus hashes e condições estão em RESULTADOS.md.

O oráculo pode usar mais RAM em outro processo. Picos incluem interpretador e preparação do processo medido; não incluem todo o cache global do SO. Execução sem limite aplicado não deve ser apresentada como prova sob limite imposto.

## Resultados e limites

Consulte [RESULTADOS.md](RESULTADOS.md). O repositório contém ambiente e métricas históricas Linux em `resultados_referencia`, resumos Windows e arquivos completos nas pastas locais `resultados_experimentos` e `resultados_memoria`. As medições registram o hash do motor anterior; execute novamente os experimentos em outra pasta para medir a versão atual. Conserve evidências e bases geradas fora do ZIP de submissão.

Não houve limpeza de cache do SO e as cargas de desempenho são pequenas. Throughput maior em uma escala de inserção não comprova melhora assintótica: custos fixos, cache e variação influenciam medições curtas. A avaliação desta edição prioriza correção e persistência.

## Cobertura da entrega única

| Requisito | Evidência |
|---|---|
| PUT, GET, DELETE e VERIFY | Implementação, testes, oráculo e workloads públicos |
| Persistência após reinício | Arquivo binário, fsync e processos distintos |
| Valores variáveis | Tamanho em bytes, testes de comprimentos e UTF-8 |
| Integridade básica | CRCs, UTF-8, comando verify e operação JSONL sem chave |
| Recuperação básica | Reparo de cauda e testes de interrupção |
| Base maior que memória do engine | Experimentos históricos: Linux sob limite virtual de 48 MiB; Windows com base de 55,02 MiB e pico de 22,03 MiB, sem limite imposto |
| Contrato de execução | run.sh, criação automática, erros JSONL e duas fases públicas com PASS |
| Documentação e experimentos | README, RESULTADOS, runner e métricas |

O código-fonte principal está em `src/engine.py`, importável com `from src import engine`. `run.sh` executa esse arquivo diretamente. `engine.py` e `engine` na raiz são lançadores auxiliares; `experimentos.py` é o runner de medições. `test_engine.py` mantém os testes anteriores; `tests/` contém os testes do contrato, reinicialização e integração dos experimentos; `workloads/public/` e `scripts/` contêm os materiais públicos fornecidos.

Ainda é necessário preencher integrantes/número do grupo, preparar `report.pdf` de 2 a 4 páginas, conferir o protocolo formal e montar `ED2_2026_2_grupo-XX.zip`. O PDF deve apresentar arquitetura, formato dos arquivos, persistência, limitações, resultados de dois workloads, contribuições individuais e nota sobre IA. O ZIP deve abrir diretamente nos arquivos exigidos, sem pasta externa `Trab/`, `.git/`, caches, bases ou saídas geradas. O guia Word em `Roadmap/` é material de estudo e não substitui o relatório.

## AI-Assisted Engineering

Implementação, testes e documentação foram desenvolvidos com assistência de IA durante o estudo. A integrante executou e conferiu os testes e o workload no Windows. Compreensão, revisão e defesa são responsabilidade do grupo. Os números Linux foram medidos no ambiente do assistente e estão identificados como tal.

## Referências

- Enunciado e guia de submissão da disciplina: Adaptive Storage Engine Challenge, entrega única.
- Slides fornecidos: manipulação de arquivos e busca sequencial.
- [Python resource e RLIMIT_AS](https://docs.python.org/pt-br/3/library/resource.html).
- [Microsoft PROCESS_MEMORY_COUNTERS](https://learn.microsoft.com/pt-br/windows/win32/api/psapi/ns-psapi-process_memory_counters).

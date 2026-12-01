# Mentoria - estagiário de dados

## Para estudar
| Tema | Motivo | Fonte |
|---|---|---|
| Idempotência / UPSERT em tasks | Retry e reexecução duplicam dados com INSERT puro (tarefa 001) | https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html |
| PRIMARY KEY / UNIQUE no PostgreSQL | A garantia de não duplicar deve ficar no banco | https://www.postgresql.org/docs/current/ddl-constraints.html |
| INSERT ... ON CONFLICT | Base da carga da ADR 001 | https://www.postgresql.org/docs/current/sql-insert.html |
| pandas to_sql (if_exists, index) e staging | Tabela de staging com replace | https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.to_sql.html |
| Transações no SQLAlchemy (engine.begin) | Staging + insert atômicos, rowcount | https://docs.sqlalchemy.org/en/20/core/connections.html |
| requests: timeout, raise_for_status, params= | Extract que falha de verdade e sem vazar API_KEY | https://requests.readthedocs.io/en/latest/user/quickstart/ |
| Airflow: estados da task, retries, AirflowFailException | Retry só dispara se a task lançar exceção | https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html |

## Em andamento
- Tarefa 001 (carga idempotente + extract que falha de verdade). Estagiário disse que entendeu quase nada da ADR/task; recebeu decomposição em blocos e roteiro (2026-11-18).

- (2026-11-18, 2a leitura: arquivo sem alterações, mesmo conteúdo de 5 linhas; possível falta de salvar) Anotações sobre a ADR 001 (docs/tasks/001-carga-idempotente-anotacoes.md): opções 1 e 4 bem entendidas; 2 e 3 precisam de precisão. Ainda não respondeu: DO NOTHING vs DO UPDATE, papel da staging, dedupe antes da PK. Dica atual: nível 2 (conceito) em race condition / check-then-act.

## Dominado
- 2026-11-30: ON CONFLICT DO NOTHING vs DO UPDATE (definição + critério de uso).
- 2026-11-30: falha silenciosa vs ruidosa (generalizou: key expirada, API fora, formato mudou; retries só disparam com exceção).
- 2026-11-30: race condition check-then-act (filtrar no DataFrame/SELECT não protege; garantia é a PK no banco).

## Padrões de erro recorrentes
(nenhum registrado ainda)
- 2026-11-18: ao justificar a opção 2 da ADR, falou em "atomicidade" sem nomear a race condition check-then-act (SELECT e INSERT em passos separados). Se repetir imprecisão em conceitos de concorrência, subir a exigência.
Observações do código atual que viram checklist de review: sem timeout no requests, json() antes de checar status, retorno [] em erro, engine criado no import, append sem chave, except que engole exceção no main.py, API_KEY na URL.

- (2026-11-18, 3a leitura) Anotações ainda com 5 linhas / mesmo conteúdo (mtime 17:52, sem git para comparar). Sem novidade sobre DO NOTHING vs DO UPDATE, staging e dedupe. Cobrar essas 3 perguntas antes de avançar para o código.

- (2026-11-18 18:47, 4a leitura, arquivo salvo) Evolução real: opção 2 agora descreve a race condition (SELECT antes do INSERT, INSERT duplo) e o custo de ler a tabela toda; opção 3 cita janela em que outra pessoa vê a tabela vazia e perda de histórico; definiu DO NOTHING vs DO UPDATE corretamente. Pendente: QUANDO usar cada um (por que DO NOTHING aqui), papel da staging, dedupe antes da PK, chave nula, extract falho relendo JSON antigo. Candidato a Dominado: opções 1-3 e definição de ON CONFLICT (aguardar aplicação no código).

- (2026-11-18 19:54, 5a leitura) Pergunta 1 respondida corretamente (DO NOTHING porque observação é fato imutável; falta citar quando DO UPDATE serve). Sobre to_sql append + PK: afirmou que a linha falha "sem erro" e as outras entram. Provável equívoco (o driver levanta IntegrityError e a carga inteira falha). Pedir para ele testar empiricamente. Staging (pergunta 2) e dedupe antes da PK (3), chave nula (4) e JSON antigo (5) seguem sem resposta.

- (2026-11-18 20:19, 6a leitura) Pergunta 1 completa (DO UPDATE para dado corrigido na origem). Fez o experimento do to_sql e corrigiu a hipótese: houve erro e nenhuma linha entrou (bom hábito: testar e registrar). Imprecisão: chunksize "muda linhas por tentativa" (é por INSERT/lote, e a atomicidade depende da transação), nome do erro (IntegrityError/DatabaseError?) e não deixou a hipótese antiga marcada como errada. Candidato a Dominado: ON CONFLICT DO NOTHING vs DO UPDATE. Pendentes: staging (2), dedupe antes da PK (3), chave nula (4), JSON antigo (5).

- (2026-11-18 20:32, 7a leitura) Separou hipótese/observação (bom). Teste de chunksize=1 mostrou carga parcial (10 e 11 entraram, 3 falhou, 12 não foi tentado): evidência de que sem transação única a carga fica parcial. Imprecisões: interpretou a lista [1,2,3] como "PKs anteriores" (provavelmente parâmetros/DETAIL da mensagem, ele deve ler a mensagem inteira); "loop eterno" no retry (retries são finitos, o problema é falha determinística + estado parcial); nome da exceção ainda DatabaseError sem distinguir pandas/SQLAlchemy/driver. Pendentes: staging (2), dedupe antes da PK (3), chave nula (4), JSON antigo (5).

- (2026-11-18 20:37, 8a leitura) Arquivo NÃO mudou (mtime 20:31:51, 14 linhas). Estudante diz que salvou o que tinha e que as perguntas 2, 3 e 4 ficam para amanhã (combinado, não cobrar hoje).
  RETOMAR AMANHÃ, nesta ordem:
  1. Corrigir 4 imprecisões nas anotações do to_sql: (a) ler a mensagem de erro completa (constraint, DETAIL, parâmetros; [1,2,3] provavelmente não são "PKs anteriores"); (b) nome exato da exceção (pandas/SQLAlchemy/driver, atributo orig); (c) o que chunksize=1 provou (carga parcial, sem transação única) e consequência para idempotência; (d) "loop eterno" não existe: retries são finitos, o problema é falha determinística + estado parcial.
  2. Pergunta 2 (staging: onde o conflito é resolvido, em qual unidade), 3 (dedupe antes da PK, testar em cópia da tabela), 4 (chave nula), 5 (JSON antigo no extract falho).
  3. Só depois: DDL + carga no código e abrir PR.
  Já sólido: opções 1-3 da ADR, DO NOTHING vs DO UPDATE (com critério), hábito de testar hipótese em banco local.

- (2026-11-18 20:38, 9a leitura, 15 linhas) Resolvido: item (d) retry (agora correto: falha determinística + estado parcial). Parcial: (a) mensagem de erro (disse que só viu a lista, mas manteve a leitura "PKs anteriores"); (c) concluiu que o pior caso é chunksize padrão por ser mais difícil de diagnosticar, o que contradiz sua própria frase sobre estado parcial: confunde diagnosticabilidade com integridade dos dados (all-or-nothing vs parcial). Não resolvido: (b) nome exato da exceção.
  PLANO DE AMANHÃ atualizado: 1) (a) ler mensagem completa/DETAIL e capturar a exceção para ver tipo e orig; 2) (b); 3) (c) reconciliar linha 14 com linha 15 (qual é pior para idempotência: tudo-ou-nada ou parcial?); 4) perguntas 2, 3, 4, 5; 5) DDL + carga + PR.

- (2026-11-30, 10a leitura; teste em docs/tasks/testes.py, NÃO é notebook) Resolvido: (a) leu a mensagem completa (pymysql IntegrityError, Duplicate entry '3', parâmetros = linhas do lote; corrigiu sozinho que [1,2,3] era o SELECT). (c) reconciliado: parcial é pior para integridade (bom). Linha 14 "nada será adicionado" vale para o caso sem chunksize; falta deixar explícito.
  Parcial: (b) disse que o erro é do SQLAlchemy, mas o código imprime e.__cause__ e não registrou o que saiu. Com pandas 3.1.0 local, o "Execution failed" sugere pandas.errors.DatabaseError embrulhando a exceção do SQLAlchemy, que embrulha a do pymysql (cadeia de 3 camadas). Ele precisa rodar e anotar a cadeia.
  ATENÇÃO metodológica: teste em MySQL/pymysql, mas o destino do projeto é PostgreSQL (ADR usa ON CONFLICT, que não existe no MySQL). Resultado sobre transação/chunksize não transfere automaticamente; repetir no Postgres do pg-teste. Pedir também o resultado do teste atual (chunksize=2, [12,14,3]): 12 e 14 ficaram?
  Operacional: DAG youtube_weather_pipeline com load falhando nas 3 tentativas (30/11 23h): psycopg2 OperationalError, host pg-teste-postgres-1 não resolve (container parado ou fora da rede do Airflow).
  Próximo: fechar (b), repetir no Postgres, depois perguntas 2-5, depois DDL + carga + PR.

- (2026-11-30 20:39, 11a leitura) (b) quase resolvido: identificou camada externa = pandas (type(e).__module__) e que __cause__ é IntegrityError do SQLAlchemy com o texto do pymysql. Falta nomear as 3 camadas pelo TIPO/módulo (pandas.errors.DatabaseError -> sqlalchemy.exc.IntegrityError -> pymysql.err.IntegrityError via .orig); ele ainda raciocina pelo texto da mensagem, não pelo tipo. Linha 13: confunde "lote" com "chunk" (o que define o que entra é a posição do chunk que falha). Ele passou a declarar ENGINE=InnoDB e removeu o chunksize do script: perguntar se o teste de carga parcial foi refeito com InnoDB (o resultado antigo pode ter vindo de tabela sem transação). Ainda pendente: repetir em Postgres, resultado do caso [12,14,3].

- (2026-11-30 ~20:45) Estagiário relatou sobrecarga ("muita pergunta", "não faço ideia do que estou fazendo" no e.__cause__). Diagnóstico do mentor: ERRO MEU, abri frentes demais ao mesmo tempo e insisti num tema (cadeia de exceções) que é pré-requisito de Python, não o núcleo da tarefa. Quando falta base, a escada socrática não funciona: expliquei o conceito direto.
  (b) ENCERRADO com explicação dada (pandas -> SQLAlchemy -> pymysql, raise from / __cause__ / .orig). Fonte: https://docs.python.org/3/tutorial/errors.html#exception-chaining
  Arquivado por ora (não cobrar agora): storage engine MySQL, perguntas de chunk, teste no Postgres, DAG quebrada por host.
  REGRA para as próximas sessões: no máximo UMA pergunta/frente aberta por vez. Próximo passo único: pergunta 2 (staging).

- (2026-11-30 20:59) Pergunta 2 (staging), 1a tentativa: disse que staging evita conflito com carga concorrente. Parcialmente certo (intuição de "resolver no banco"), mas quem protege contra concorrência é a PK + ON CONFLICT, não a staging. Motivo real ainda não visto: to_sql só gera INSERT simples (não sabe escrever ON CONFLICT), então os dados precisam entrar no banco antes para o SQL resolver o conflito num único comando. Pergunta guia enviada: "que SQL o to_sql gera? dá para pedir ON CONFLICT a ele?" (nível 1). Pegadinha futura (não agora): staging com nome fixo + replace é ruim para execuções concorrentes.

- (2026-11-30 ~21:05) Conectou sozinho: filtrar no DataFrame = check-then-act, não elimina a race condition; só a garantia no banco resolve. Correto. Ajuste de precisão dado: quem garante é a PK/UNIQUE; o ON CONFLICT só decide o que fazer quando ela dispara (pular em vez de erro). Isso fecha o padrão de 18/11 (nomear race condition check-then-act). Próximo: a mesma pergunta-ponte para staging ("se precisa de ON CONFLICT e o to_sql não escreve ON CONFLICT, como o DataFrame chega até ele?").

- (2026-11-30 ~21:15) Propôs criar função com insert do SQLAlchemy (to_sql com method=callable + on_conflict_do_nothing). Caminho VÁLIDO (exemplo oficial na doc do pandas), mas diferente do que a ADR 001 escolheu (staging + INSERT ... SELECT ... ON CONFLICT em SQL puro). Pedido: comparar os dois caminhos e decidir; se escolher o callable, registrar como alteração/adendo na ADR (falar com o arquiteto). Fonte: https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.to_sql.html (parâmetro method, exemplo insert_on_conflict_nothing).

- (2026-11-30 ~21:25) Pergunta 2 (staging) RESOLVIDA: escolheu seguir a ADR; entendeu que a staging põe os dados no banco para o ON CONFLICT rodar em SQL (INSERT ... SELECT). Pediu-se registrar nas anotações. Próximo (uma pergunta só): pergunta 3, dedupe da tabela atual antes de criar a PK.

- (2026-11-30 ~21:35) Pergunta 3: conclusão certa (dedupe antes de criar a PK / antes de novas cargas). Duas imprecisões: (1) achou que o ADD PRIMARY KEY pode "só adicionar sem erro" e que o erro viria em cargas futuras; no Postgres a PK valida as linhas existentes e o ALTER falha na hora se houver duplicata; (2) falou em "mesma city_id", mas a chave é composta (city_id, datetime): o que conflita é o par. Alerta de operação perigosa dado: dedupe = DELETE em dado real; backup/cópia + transação + conferir contagens antes do COMMIT. Próximo (uma pergunta): como achar as duplicatas e qual linha manter.

- (2026-11-30 ~21:45) Disse que escreveu a resposta 3, mas o arquivo não mudou desde 20:59 (nem a atualização da 2). Padrão recorrente: esquecer de salvar (já visto em 18/11). Pediu a pergunta 4 (chave nula); enviada.

- (2026-11-30 21:44, salvo) Pergunta 2 registrada corretamente (fechada). Pergunta 3: testou e confirmou que o ADD PK falha na hora; incluiu backup + contagem de linhas (bom). Ainda falta "qual linha manter" no dedupe; cobrar na implementação/PR, não agora. Pergunta 4: certo que a PK rejeita NULL; imprecisões: (1) não é só "a linha" rejeitada, o INSERT ... SELECT inteiro falha (tudo-ou-nada, ligar com o teste do to_sql); (2) justificativa com "ids incrementais" não procede; motivo real: linha nula entra calada e ninguém percebe, falha ruidosa deixa a task vermelha, alguém olha, corrige, e como a carga é idempotente basta reprocessar. Fato extra dado: UNIQUE sozinho aceita vários NULL no Postgres (NULL ≠ NULL); a PK impede porque implica NOT NULL. Pergunta 5 (extract falho retorna [] e transform relê JSON antigo) enviada.

- (2026-11-30 ~21:55) Pergunta 5: respondeu com exemplo concreto certo (API key expirada passaria despercebida). Falta generalizar: qualquer falha (key, API fora, rate limit) vira "tabela parou de receber dado novo com tudo verde" = problema de freshness; e retries: 2 nunca disparam sem exceção. Pergunta de generalização enviada (retries). Depois: fase de implementação (DDL + dedupe + staging/ON CONFLICT + extract que falha) e PR; antes disso reativar pendências arquivadas: gh CLI e DAG com host pg-teste-postgres-1 não resolvendo (necessária para o teste manual da tarefa).

- (2026-11-30 21:52) Pergunta 5 FECHADA: generalizou certo e explicou que os retries não disparam porque a task não falha. AS 5 PERGUNTAS DA ADR ESTÃO FECHADAS. Fase de entendimento concluída.
  Diagnóstico de ambiente: o container pg-teste-postgres-1 (banco de destino) NÃO está rodando (docker ps só mostra o Airflow, o Postgres de metadados do Airflow e mysql-playground). Isso explica o load falhando. Próximo passo único: subir o banco do pg-teste e ver se o load da DAG passa; se o erro de host continuar com ele de pé, aí é rede Docker (compose diferentes).
  Depois: implementação na ordem DDL + migração (dedupe) -> carga staging/ON CONFLICT -> extract -> PR (instalar gh).

- (2026-11-30 ~22:00) Sessão encerrada pelo estagiário. RETOMAR: subir o banco do pg-teste e testar o load da DAG; depois implementação (DDL + dedupe -> staging/ON CONFLICT -> extract -> PR com gh). Lembrar: uma frente por vez; pendente na implementação: critério de "qual linha manter" no dedupe; teste do to_sql foi em MySQL (refazer em Postgres se o comportamento de transação importar).

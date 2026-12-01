# Tarefa 001 - Carga idempotente e extract que falha de verdade

Estimativa: 1 a 2 dias (4 a 10 h)
Decisão associada: `docs/adr/001-estrategia-de-carga-idempotente.md` (leia antes de codar)

## Contexto e motivação de negócio

O objetivo do projeto (não estava escrito; registrado aqui como premissa): construir uma série histórica confiável do clima de São José dos Campos, base para análises futuras (sazonalidade, correlação com demanda, previsões). Série histórica com duplicatas ou lacunas silenciosas não serve para nada: média, contagem e tendência saem erradas.

Diagnóstico do estado atual:

1. `load_data.py` faz `append` sem chave única. A API repete a mesma observação (`dt` igual) em execuções consecutivas; retries e execuções manuais também duplicam.
2. `extract_data.py` retorna `[]` em erro HTTP, sem levantar exceção. A task do Airflow fica verde, os retries configurados (`retries: 2`) nunca disparam, e o transform relê o JSON antigo, recarregando dado velho. Falha silenciosa é o pior tipo de falha em pipeline.
3. Além disso, `response.json()` é chamado antes de checar o status, e a URL com `appid` é montada fora do extract (cuidado para a chave nunca ir parar em log).

## Objetivo

Fazer com que reexecutar o pipeline (DAG ou `main.py`), quantas vezes for, nunca altere o resultado final além de adicionar observações novas, e que uma falha da API derrube a task visivelmente.

## Critérios de aceite (verificáveis)

Carga:
- [ ] Existe DDL versionado no repo (ex.: `sql/001_create_sjc_weather.sql` ou string em `load_data.py`) com `CREATE TABLE IF NOT EXISTS sjc_weather`, tipos explícitos (`timestamptz` para datetime/sunrise/sunset, `double precision`/`integer` onde couber) e `PRIMARY KEY (city_id, datetime)`.
- [ ] A tabela atual foi migrada: duplicatas removidas mantendo uma linha por `(city_id, datetime)` e PK criada. Registre no PR o `SELECT count(*)` antes e depois e a query usada.
- [ ] Rodar `load_weather_data` duas vezes seguidas com o mesmo DataFrame mantém o `count(*)` igual (prove com query no PR).
- [ ] Rodar com um DataFrame de 1 linha nova aumenta o `count(*)` em exatamente 1.
- [ ] A carga usa staging + `INSERT ... ON CONFLICT DO NOTHING`, e a tabela de staging não polui o schema entre runs (replace ou drop).
- [ ] O log de load informa quantas linhas foram inseridas e quantas ignoradas (use `rowcount`). O `SELECT *` completo após a carga é removido (não escala).
- [ ] A conexão não é mais criada em tempo de import (`engine = get_engine()` no topo do módulo); passa a ser criada dentro da função de load.

Extract:
- [ ] Resposta não-200 levanta exceção (`raise_for_status()` ou exceção própria) em vez de retornar `[]`; também timeout explícito em `requests.get` (ex.: 10 s).
- [ ] Teste manual documentado no PR: com `API_KEY` inválida, `main.py` termina com código de saída diferente de 0 e, na DAG, a task `extract` fica `failed`/`up_for_retry` (print da UI ou log).
- [ ] Nenhum log contém o valor da `API_KEY` (passe a chave via `params=` do requests e confira os logs do Airflow).

Geral:
- [ ] O `main.py` deixa de engolir a exceção (relevantar após logar) para que o código de saída reflita a falha.
- [ ] README: marque os itens "Criar a tabela com CREATE TABLE IF NOT EXISTS" e "Evitar duplicatas" como concluídos e acrescente a decisão em "Decisões de projeto" apontando para o ADR.

## Fora de escopo

- Trocar JSON por Parquet na camada raw, migrar para Polars.
- Testes automatizados (será a tarefa 002; aqui a prova é manual, via queries no PR).
- Particionar o arquivo raw por execução (hoje é sobrescrito; fica para depois, junto com o uso de `logical_date`).
- Alterar a frequência do schedule ou o `catchup`.
- Connections/Variables do Airflow (tarefa futura sobre segredos).

## Riscos

- A migração da tabela existente pode apagar linhas erradas se o dedupe for mal escrito: faça backup (`CREATE TABLE sjc_weather_bkp AS SELECT * FROM sjc_weather`) antes.
- Tipos explícitos podem conflitar com o que o `to_sql` tentou inferir (ex.: datetime com timezone); compare `\d sjc_weather` antes e depois.
- Dentro do Airflow, o worker usa `WEATHER_DB_HOST` e a rede externa do Docker; teste na DAG e não só no `main.py`.
- Mudar `extract` para levantar exceção expõe o resto do pipeline a falhas que antes ficavam escondidas; é o objetivo, mas espere ver vermelho.

## O que você aprende

Idempotência de verdade (garantida no banco, não no código), `ON CONFLICT`, DDL versionado como contrato, a diferença entre falha silenciosa e falha ruidosa, e como retries do Airflow só funcionam se a task levantar exceção. Tema recorrente em entrevista de engenharia de dados.

## Observação lateral (não faz parte desta tarefa, mas anote)

`pyproject.toml` exige Python `>=3.14` enquanto o README fala em 3.12 e a imagem do Airflow traz sua própria versão; alinhe o README em algum momento. A DAG também usa `airflow.decorators`, que em Airflow 3 está depreciado em favor de `airflow.sdk`.

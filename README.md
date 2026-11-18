# Weather ETL com Airflow

Pipeline de dados de ponta a ponta que coleta dados meteorológicos da API OpenWeather, transforma com Pandas e carrega em um banco PostgreSQL, orquestrado pelo Apache Airflow rodando em Docker.

Projeto de estudo em Engenharia de Dados, desenvolvido em ambiente Linux (WSL2 + Ubuntu).

## Fluxo

```
OpenWeather API  →  extract  →  transform  →  load  →  PostgreSQL (sjc_weather)
                                  (Pandas)
        └──────────── orquestrado pelo Airflow (DAG) ────────────┘
```

| Etapa | Arquivo | O que faz |
|---|---|---|
| Extract | `src/extract.py` | Consulta a API Current Weather para São José dos Campos e salva a resposta em JSON em `data/` |
| Transform | `src/transform_data.py` | Achata o JSON em um DataFrame, converte tipos e datas e garante sempre o mesmo conjunto de colunas |
| Load | `src/load_data.py` | Grava o DataFrame na tabela `sjc_weather` do PostgreSQL |
| Orquestração | `dags/weather_dag.py` | DAG do Airflow que encadeia as três etapas com `@task` |

O `main.py` roda as três etapas à mão, sem Airflow, e serve para testar as funções.

## Tecnologias

- Python 3.12, gerenciado com [uv](https://docs.astral.sh/uv/)
- Pandas, SQLAlchemy, psycopg2
- PostgreSQL 16
- Apache Airflow 3.1.7 (CeleryExecutor, Redis) via Docker Compose
- Docker Engine no WSL2 (Ubuntu)

## Estrutura

```
.
├── config/          # configurações locais (o .env fica fora do Git)
├── dags/            # DAGs do Airflow
├── data/            # arquivos gerados pelo pipeline (fora do Git)
├── logs/            # logs do Airflow (fora do Git)
├── src/             # extract, transform e load
├── main.py          # execução manual do ETL
├── docker-compose.yaml
└── pyproject.toml
```

## Como rodar

### Pré-requisitos

- Docker com Docker Compose
- [uv](https://docs.astral.sh/uv/)
- Chave gratuita da [API OpenWeather](https://openweathermap.org/api)
- Um PostgreSQL de destino acessível (neste projeto, um container separado)

### 1. Configurar variáveis de ambiente

Crie o arquivo `config/.env` com a chave da API e os dados de conexão do banco. Esse arquivo **não deve ser versionado**.

Na raiz, crie um `.env` com o UID do seu usuário Linux, para que os arquivos gerados pelo Airflow não fiquem com dono errado:

```bash
echo "AIRFLOW_UID=$(id -u)" > .env
```

### 2. Rodar o ETL sem Airflow (teste)

```bash
uv sync
uv run python main.py
```

### 3. Subir o Airflow

```bash
docker compose up -d
```

A interface fica em `http://localhost:8080`. Despause a DAG e acione para testar. Ela está configurada para rodar de hora em hora.

## Decisões de projeto

- **Banco de destino separado do banco do Airflow.** O Airflow tem o próprio Postgres para metadados. Os dados do pipeline vão para outro container, ligado ao Airflow por uma rede Docker externa.
- **Nome próprio para o banco do Airflow na rede (`airflow-db`).** Como os dois bancos são serviços chamados `postgres`, usar o mesmo nome em redes compartilhadas fazia o DNS do Docker resolver para o banco errado.
- **Variável `WEATHER_DB_HOST` em vez de `DB_HOST`.** A imagem do Airflow usa `DB_HOST` internamente no script de inicialização, e sobrescrevê-la quebrava o scheduler e o worker.
- **Schema estável.** A API omite campos opcionais (como `wind.gust`). O `transform` usa `reindex` para manter sempre as mesmas colunas e evitar que o `to_sql` crie a tabela incompleta.
- **Usuário do pipeline sem superusuário.** O usuário é dono do banco de destino, o que basta para criar tabelas.

## Próximos passos

- [ ] Salvar em Parquet em vez de JSON
- [ ] Trocar Pandas por Polars para praticar
- [ ] Criar a tabela com `CREATE TABLE IF NOT EXISTS` e tipos explícitos
- [ ] Evitar duplicatas na carga (chave única ou `upsert`)
- [ ] Testes para as funções de transformação

## O que aprendi

- Configurar Docker e Docker Compose, incluindo redes entre projetos
- Ambiente de desenvolvimento Linux no Windows com WSL2
- Organização de funções de extração, transformação e carga
- Subir e administrar um PostgreSQL em container
- Orquestrar tarefas com Airflow e diagnosticar falhas de scheduler, worker e conexão
- Boas práticas com segredos: `.env` fora do Git e rotação de credenciais

## Créditos

Projeto baseado no trabalho da Luiza Vieira (vbluuiza), adaptado para o meu ambiente (WSL2/Linux) e com código próprio.

- LinkedIn: https://www.linkedin.com/in/vbluuiza/
- YouTube: https://www.youtube.com/@vbluuiza

# ADR 001 - Estratégia de carga idempotente na tabela sjc_weather

Status: Aceita
Data: 2026-11-18

## Contexto

`src/load_data.py` usa `df.to_sql(if_exists='append')`. A DAG roda de hora em hora, mas a API Current Weather devolve a última observação da estação, e o campo `dt` só muda a cada ~10 a 60 minutos. Resultado: reexecuções (retry, clear de task, execução manual junto com a DAG) e leituras repetidas da mesma observação geram linhas duplicadas. Pior: se o extract falha, ele retorna `[]` sem erro e o transform relê o `data/weather_data.json` antigo, que é carregado de novo.

Não há constraint, PK nem tipos explícitos: a tabela é criada implicitamente pelo `to_sql` no primeiro append.

Chave natural do dado: `(city_id, datetime)`, ou seja, uma observação de uma cidade em um instante.

## Opções consideradas

1. Manter append e deduplicar na leitura (view com `DISTINCT ON`).
   - Prós: zero mudança no load.
   - Contras: a tabela suja cresce sem limite, cada consumidor precisa lembrar da view, o problema só é escondido. Não é idempotência.
2. Filtrar no Python antes do append (ler chaves existentes e remover do DataFrame).
   - Prós: simples de entender.
   - Contras: race condition entre o SELECT e o INSERT (duas execuções simultâneas duplicam), lê a tabela inteira a cada run, não protege contra outros escritores.
3. DELETE + INSERT por chave/partição, em transação.
   - Prós: sobrescreve com o dado mais recente, comum em cargas por partição de data.
   - Contras: janela de inconsistência se não houver transação, mais caro, exagero para 1 linha por run.
4. PK/UNIQUE `(city_id, datetime)` + `INSERT ... ON CONFLICT DO NOTHING` (ou `DO UPDATE`) via tabela de staging.
   - Prós: a garantia fica no banco (vale para qualquer escritor), atômico, barato, padrão de mercado, e é a resposta esperada em entrevista.
   - Contras: exige DDL explícito (`CREATE TABLE IF NOT EXISTS`), staging ou SQL manual no lugar do `to_sql` direto, e uma migração da tabela existente (que já tem duplicatas).

## Decisão

Opção 4. `CREATE TABLE IF NOT EXISTS` com tipos explícitos e `PRIMARY KEY (city_id, datetime)`. Carga: `to_sql` em tabela de staging (`if_exists='replace'`) e depois `INSERT INTO sjc_weather SELECT ... FROM staging ON CONFLICT (city_id, datetime) DO NOTHING`.

`DO NOTHING` em vez de `DO UPDATE`: observações da API são fatos imutáveis para um dado `dt`; reprocessar não deve alterar histórico. O estagiário deve registrar no PR por que a escolha vale aqui e quando `DO UPDATE` seria correto (ex.: dado corrigível na origem).

## Consequências

- Mais trabalho agora: DDL, migração da tabela atual (dedupe antes de criar a PK), staging.
- Reexecutar qualquer run é seguro; o `catchup` e backfills futuros ficam viáveis.
- Mudar o schema passa a exigir DDL consciente, o que é bom (contrato explícito), mas o `reindex` do transform deve ficar alinhado com o DDL.
- Erros de dado (chave nula) viram falha ruidosa no banco, em vez de lixo silencioso.
- Fica aberto: se for rastrear múltiplas cidades, a PK já comporta; sem mudança.

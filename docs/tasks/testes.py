import os
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from dotenv import load_dotenv

load_dotenv()

engine = create_engine(URL.create(
    "mysql+pymysql",
    username="root",
    password=os.environ["MYSQL_PWD"],
    host="localhost",
    port=3306,
    database="playground",
))

with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS pedidos"))
    conn.execute(text("""
        CREATE TABLE pedidos (
            id_pedido INT PRIMARY KEY,
            valor  DECIMAL(10,2) NOT NULL
        ) ENGINE=InnoDB
    """))
    conn.execute(text("INSERT INTO pedidos VALUES (1, 100), (1, 100), (3, 300)"))

# lote com o id 3 (já existente) no meio
df = pd.DataFrame({"id_pedido": [1, 1, 2], "valor": [100, 200, 3]})
try:
    df.to_sql("pedidos", engine, if_exists="append", index=False)
except Exception as e:
    print("Erro:", type(e).__name__)
    print("Tipo Causa:", type(e).__cause__)
    print("Tipo Causa original:", type(e).__module__)
    print("Mensagem:", e)                 # texto completo do erro
    print("Causa original:", repr(e.__cause__.orig.args))
    print("Módulo:", type(e).__module__)
    # traceback.print_exc()               # descomente para a pilha completa
with engine.connect() as conn:
    print([r[0] for r in conn.execute(text("SELECT id_pedido, valor FROM pedidos ORDER BY 1"))])
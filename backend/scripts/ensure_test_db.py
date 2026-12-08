"""Create `{database}_test` if missing. Used by CI before pytest."""

import os

import psycopg
from sqlalchemy.engine import make_url

url = make_url(os.environ["DATABASE_URL"])
test_name = f"{url.database}_test"
conn = psycopg.connect(
    host=url.host,
    port=url.port or 5432,
    user=url.username,
    password=url.password,
    dbname="postgres",
    autocommit=True,
)
with conn.cursor() as cur:
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (test_name,))
    if cur.fetchone() is None:
        cur.execute(f'CREATE DATABASE "{test_name}"')
        print(f"created {test_name}")
    else:
        print(f"{test_name} already exists")
conn.close()

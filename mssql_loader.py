# mssql_loader.py
import os
import pyodbc
import pandas as pd
from pandas.api.types import is_integer_dtype, is_float_dtype, is_bool_dtype, is_datetime64_any_dtype

def _q(name: str) -> str:
    return f"[{name}]"

def _sql_type(s: pd.Series) -> str:
    if is_integer_dtype(s): return "BIGINT"
    if is_float_dtype(s): return "FLOAT"
    if is_bool_dtype(s): return "BIT"
    if is_datetime64_any_dtype(s): return "DATETIME2(3)"
    # strings
    maxlen = int(s.dropna().astype(str).map(len).max()) if len(s) else 0
    return f"NVARCHAR({max(50, min(maxlen or 50, 4000))})"

def _ensure_schema(cur, schema: str):
    cur.execute("IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = ?) EXEC('CREATE SCHEMA " + _q(schema) + "');", (schema,))

def _table_exists(cur, schema: str, table: str) -> bool:
    cur.execute("""
        SELECT 1 FROM INFORMATION_SCHEMA.TABLES
         WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
    """, (schema, table))
    return cur.fetchone() is not None

def _existing_cols(cur, schema: str, table: str) -> set[str]:
    cur.execute("""
        SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
         WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
    """, (schema, table))
    return {r[0].lower() for r in cur.fetchall()}

def _ensure_table(cur, schema: str, table: str, df: pd.DataFrame):
    _ensure_schema(cur, schema)
    if not _table_exists(cur, schema, table):
        cols_sql = ", ".join(f"{_q(c)} {_sql_type(df[c])}" for c in df.columns)
        cur.execute(f"CREATE TABLE {_q(schema)}.{_q(table)} ({cols_sql});")
    else:
        have = _existing_cols(cur, schema, table)
        for c in df.columns:
            if c.lower() not in have:
                cur.execute(f"ALTER TABLE {_q(schema)}.{_q(table)} ADD {_q(c)} {_sql_type(df[c])};")

def _delete_then_insert(cur, schema: str, table: str, df: pd.DataFrame, key_cols: list[str]):
    # simple upsert for small batches (newest 10)
    if key_cols:
        where = " AND ".join(f"{_q(k)} = ?" for k in key_cols)
        for _, row in df.iterrows():
            params = []
            for k in key_cols:
                v = row[k]
                if pd.isna(v):
                    params.append(None)
                elif isinstance(v, pd.Timestamp):
                    params.append(v.to_pydatetime())
                else:
                    params.append(v)
            cur.execute(f"DELETE FROM {_q(schema)}.{_q(table)} WHERE {where}", params)

    cols = list(df.columns)
    colnames = ", ".join(_q(c) for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    sql = f"INSERT INTO {_q(schema)}.{_q(table)} ({colnames}) VALUES ({placeholders})"

    data = []
    for _, row in df.iterrows():
        vals = []
        for c in cols:
            v = row[c]
            if pd.isna(v):
                vals.append(None)
            elif isinstance(v, pd.Timestamp):
                vals.append(v.to_pydatetime())
            else:
                vals.append(v)
        data.append(tuple(vals))
    if data:
        cur.fast_executemany = True
        cur.executemany(sql, data)

def build_conn_str_from_env() -> str:
    server   = os.getenv("MSSQL_SERVER", "localhost")
    database = os.getenv("MSSQL_DATABASE", "staging")
    trust    = os.getenv("MSSQL_TRUSTSERVERCERT", "yes")
    windows  = os.getenv("MSSQL_WINDOWS_AUTH", "0") == "1"

    driver = "{ODBC Driver 18 for SQL Server}"
    base = f"DRIVER={driver};SERVER={server};DATABASE={database};Encrypt=yes;TrustServerCertificate={trust};"
    if windows:
        return base + "Trusted_Connection=yes;"
    else:
        uid = os.getenv("MSSQL_USERNAME")
        pwd = os.getenv("MSSQL_PASSWORD")
        return base + f"UID={uid};PWD={pwd};"

def save_df_to_mssql(conn_str: str, schema: str, table: str, df: pd.DataFrame, key_cols: list[str] | None = None):
    if df is None or df.empty:
        return
    with pyodbc.connect(conn_str, autocommit=False) as conn:
        cur = conn.cursor()
        _ensure_table(cur, schema, table, df)
        _delete_then_insert(cur, schema, table, df, key_cols or [])
        conn.commit()

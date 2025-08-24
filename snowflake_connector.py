# snowflake_connector.py
import os
from dotenv import load_dotenv
import snowflake.connector as sf
import pandas as pd

load_dotenv()

class SnowflakeConnector:
    def __init__(self):
        self.user = os.getenv("SNOW_USER")
        self.password = os.getenv("SNOW_PASSWORD")
        self.account = os.getenv("SNOW_ACCOUNT")
        self.warehouse = os.getenv("SNOW_WAREHOUSE")
        self.database = os.getenv("SNOW_DATABASE", "PACIFICCANBRIAM_PV30")
        self.schema = os.getenv("SNOW_SCHEMA", "UNITSMETRIC")
        # Do NOT force a role at connect; we’ll set it after.
        self.target_role = os.getenv("SNOW_ROLE", "").strip() or None
        self.conn = None

    def connect(self):
        if self.conn is None or self.conn.is_closed():
            self.conn = sf.connect(
                user=self.user,
                password=self.password,
                account=self.account,
                warehouse=self.warehouse,
                database=self.database,
                schema=self.schema,
                # role omitted on purpose
            )
            # Try to switch role only if provided
            if self.target_role:
                try:
                    with self.conn.cursor() as cur:
                        cur.execute(f"USE ROLE {self.target_role}")
                except Exception as e:
                    print(f"[WARN] Could not set role '{self.target_role}': {e}")
        return self.conn

    def query(self, sql: str) -> pd.DataFrame:
        conn = self.connect()
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
            cols = [c[0] for c in cur.description]
        return pd.DataFrame(rows, columns=cols)

    def context(self) -> dict:
        conn = self.connect()
        with conn.cursor() as cur:
            cur.execute("SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE(), CURRENT_SCHEMA()")
            role, wh, db, sch = cur.fetchone()
        return {"role": role, "warehouse": wh, "database": db, "schema": sch}

    def close(self):
        if self.conn and not self.conn.is_closed():
            self.conn.close()

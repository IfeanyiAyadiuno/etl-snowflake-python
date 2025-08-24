from snowflake_connector import SnowflakeConnector
from queries import QUERIES

def fetch_table(name: str):
    """Fetch one of the predefined queries by name"""
    sf = SnowflakeConnector()
    try:
        return sf.query(QUERIES[name])
    finally:
        sf.close()

def fetch_all():
    """Fetch all queries and return results in a dict of DataFrames"""
    sf = SnowflakeConnector()
    results = {}
    try:
        for name, sql in QUERIES.items():
            try:
                df = sf.query(sql)
                results[name] = df
                print(f"[OK] {name} → {len(df)} rows")
            except Exception as e:
                print(f"[ERROR] {name}: {e}")
    finally:
        sf.close()
    return results

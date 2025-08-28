# oneoff.py — paste any SQL into QUERY and run it
from snowflake_connector import SnowflakeConnector

QUERY = """
Select * from PACIFICCANBRIAM_PV30.UNITSMETRIC.pvUnitMeterOrifice where year(syscreatedate) = 2025 
"""

if __name__ == "__main__":
    sf = SnowflakeConnector()
    try:
        sql = QUERY.strip().rstrip(";")  # tolerate trailing semicolons
        df = sf.query(sql)
        print(df)
        print(f"\nRows returned: {len(df)}")
    except Exception as e:
        print(f"[ERROR] {e}")
    finally:
        sf.close()

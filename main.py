"""
from extract import fetch_all

def main():
    results = fetch_all()
    for name, df in results.items():
        print(f"\n===== {name} =====")
        if df.empty:
            print("(no rows returned)")
        else:
            print(df.to_string(index=False))

if __name__ == "__main__":
    main()
"""

# main.py
# Run: python main.py
# Requires:
#   - extract.py  (fetch_all)
#   - mssql_loader.py (save_df_to_mssql, build_conn_str_from_env)
#   - .env with MSSQL_* settings (see comments below)

import os
from extract import fetch_all
from mssql_loader import save_df_to_mssql, build_conn_str_from_env

# Which schema to write into (DB comes from MSSQL_DATABASE in .env)
SCHEMA = os.getenv("MSSQL_SCHEMA", "stg")

# Natural keys per table for idempotent upsert (delete-then-insert for newest 10)
KEYS = {
    "meter_orifice_entries": ["IDRECPARENT", "DTTM"],
    "unit_comp_params": ["IDRECPARENT", "DTTM"],
    "well_ratios": ["IDRECPARENT", "DTTM"],
    "meter_orifice_ecf": ["IDRECPARENT", "DTTM"],
    "well_daily_gathered": ["IDRECPARENT", "DTTM"],
    "unit_alloc_monthday": ["IDRECCOMP", "DTTM"],
    "comp_gath_monthday_calc": ["IDRECCOMP", "DTTM"],
}

def main():
    # Build SQL Server connection string from environment
    # .env examples:
    #   Windows Auth:
    #     MSSQL_SERVER=.\SQLEXPRESS
    #     MSSQL_DATABASE=staging
    #     MSSQL_SCHEMA=stg
    #     MSSQL_WINDOWS_AUTH=1
    #     MSSQL_TRUSTSERVERCERT=yes
    #
    #   SQL Auth:
    #     MSSQL_SERVER=.\SQLEXPRESS
    #     MSSQL_DATABASE=staging
    #     MSSQL_SCHEMA=stg
    #     MSSQL_USERNAME=etl_user
    #     MSSQL_PASSWORD=Strong!Passw0rd123
    #     MSSQL_TRUSTSERVERCERT=yes
    conn_str = build_conn_str_from_env()

    # 1) pull newest rows from Snowflake (dict[str, DataFrame])
    results = fetch_all()

    # 2) load each DataFrame into SQL Server
    for name, df in results.items():
        # Drop rows with null DTTM to keep keys clean
        if "DTTM" in df.columns:
            df = df[df["DTTM"].notna()]
        print(f"[LOAD→MSSQL] {name}: {len(df)} rows")
        try:
            save_df_to_mssql(conn_str, SCHEMA, name, df, key_cols=KEYS.get(name, []))
            print(f"[OK] {name} → {SCHEMA}.{name}")
        except Exception as e:
            print(f"[ERROR] {name}: {e}")

    print("Done.")

if __name__ == "__main__":
    main()

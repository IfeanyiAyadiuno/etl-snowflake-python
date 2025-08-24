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

import sys
from pathlib import Path
import pandas as pd
from tableauhyperapi import HyperProcess, Telemetry, Connection, CreateMode, TableDefinition, SqlType, Inserter, TableName

src = Path(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(exist_ok=True)
DATES = {"purchased_at", "purchase_month", "cohort", "month", "signup_date", "last_purchase"}
with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
    for f in sorted(src.glob("kaimo_*.csv")):
        df = pd.read_csv(f)
        cols = []
        for c in df.columns:
            if c in DATES:
                df[c] = pd.to_datetime(df[c]).dt.date; t = SqlType.date()
            elif df[c].dtype == bool: t = SqlType.bool()
            elif pd.api.types.is_integer_dtype(df[c]): t = SqlType.big_int()
            elif pd.api.types.is_float_dtype(df[c]): t = SqlType.double()
            else:
                df[c] = df[c].astype(object); t = SqlType.text()
            cols.append(TableDefinition.Column(c, t))
        table = TableDefinition(TableName("Extract", "Extract"), cols)
        path = out / (f.stem + ".hyper")
        with Connection(hp.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as con:
            con.catalog.create_schema("Extract")
            con.catalog.create_table(table)
            rows = [[None if (v is None or (not isinstance(v, str) and pd.isna(v))) else (v.item() if hasattr(v, "item") else v) for v in r] for r in df.itertuples(index=False)]
            with Inserter(con, table) as ins:
                ins.add_rows(rows); ins.execute()
        print(path.name, len(df))

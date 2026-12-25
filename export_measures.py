"""Writes the five measures to measures_output.csv for Power BI.
This file does NOT calculate anything: every number comes from measures.py."""
import os
import duckdb
import pandas as pd
import measures

folder = os.path.dirname(os.path.abspath(__file__))
con = duckdb.connect(os.path.join(folder, "kjsl.duckdb"), read_only=True)
df = measures.prepare(con.execute("SELECT * FROM complaints").df())
targets = pd.read_csv(os.path.join(folder, "KJSL_complaints_targets.csv"))

rows = []
groups = [("ALL", df)] + [(t, g) for t, g in df.groupby("comp_type")]
for name, g in groups:
    rows += [
        (name, "volume", measures.volume(g)),
        (name, "median_hours_to_close", measures.median_time_to_close(g)),
        (name, "p90_hours_to_close", measures.p90_time_to_close(g)),
        (name, "open_backlog", measures.open_backlog(g)),
        (name, "share_closed_within_allowed_pct",
         measures.share_closed_within_allowed_time(g, targets)),
    ]

out = pd.DataFrame(rows, columns=["comp_type", "measure", "value"]).round(2)
out.to_csv(os.path.join(folder, "measures_output.csv"), index=False)
print(out.to_string(index=False))

# Summer preparedness (needs the tanker log CSV in this folder, name starting with "tanker")
import glob
logs = glob.glob(os.path.join(folder, "tanker*.csv"))
if logs:
    summer = measures.summer_preparedness(df, pd.read_csv(logs[0]))
    summer.to_csv(os.path.join(folder, "summer_preparedness.csv"), index=False)
    print()
    print(summer.to_string(index=False))
else:
    print("Tanker log not found yet (tanker*.csv), summer table skipped.")

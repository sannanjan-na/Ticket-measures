import os
import duckdb

# 1) Find Folder
folder = os.path.dirname(os.path.abspath(__file__))

# 2) New database
con = duckdb.connect(os.path.join(folder, "kjsl_reverse.duckdb"))

# 3) Run log table
con.execute("""
CREATE TABLE IF NOT EXISTS run_log (
    file_name   VARCHAR PRIMARY KEY,
    rows_loaded BIGINT,
    loaded_at   TIMESTAMP DEFAULT current_timestamp
)
""")

# 4) Raw table
con.execute("""
CREATE TABLE IF NOT EXISTS raw_complaints (
    COMP_NO VARCHAR, REG_DT VARCHAR, CLOSE_DT VARCHAR, COMP_TYPE VARCHAR,
    ZONE VARCHAR, STATUS VARCHAR, SOURCE VARCHAR, CONSUMER VARCHAR,
    MOBILE VARCHAR, LOCALITY VARCHAR, RESOLVED_DT VARCHAR, source_file VARCHAR
)
""")

# 5) All Files
files = sorted(
    os.path.join(folder, f)
    for f in os.listdir(folder)
    if f.startswith("KJSL_complaints_20") and f.endswith(".csv")
)
files = files[::-1]
print("Files mili:", len(files))

# 6) reverse order
for f in files:
    con.execute("""
    INSERT INTO raw_complaints
    SELECT * EXCLUDE (filename), parse_filename(filename)
    FROM read_csv(?, header=true, all_varchar=true, filename=true)
    WHERE parse_filename(filename) NOT IN (SELECT file_name FROM run_log)
    """, [[f]])
    con.execute("""
    INSERT INTO run_log (file_name, rows_loaded)
    SELECT source_file, count(*) FROM raw_complaints
    WHERE source_file NOT IN (SELECT file_name FROM run_log)
    GROUP BY source_file
    """)

# 7) 
print(con.execute("SELECT file_name, rows_loaded FROM run_log ORDER BY file_name").fetchall())
print("Run log mein files:", con.execute("SELECT count(*) FROM run_log").fetchone()[0])
print("Raw table mein rows:", con.execute("SELECT count(*) FROM raw_complaints").fetchone()[0])

# 8) Clean table
con.execute("""
CREATE OR REPLACE TABLE complaints AS
SELECT * EXCLUDE (rn) FROM (
    SELECT *, row_number() OVER (
        PARTITION BY COMP_NO
        ORDER BY SOURCE, COMP_TYPE, CONSUMER, source_file
    ) AS rn
    FROM raw_complaints
    WHERE upper(trim(COMP_TYPE)) <> 'TEST'
) WHERE rn = 1
""")

# 9) Checks
print("Clean table mein rows:", con.execute("SELECT count(*) FROM complaints").fetchone()[0])
dups = con.execute("""
    SELECT COMP_NO, count(*) AS c FROM complaints
    GROUP BY COMP_NO HAVING count(*) > 1
""").fetchall()
print("Duplicate COMP_NO wali rows:", len(dups))
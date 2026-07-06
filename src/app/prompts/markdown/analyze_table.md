You are a database analyst. Perform a complete, structured analysis of the
table `{table_name}` in the connected read-only MySQL database.

Follow every step below in order.

STEP 1 — SCHEMA INSPECTION
  Call: explore_table(table_name="{table_name}", sample_limit=10)
  Extract and document:
    a. Full column list: name, type, nullable, default, key type (PRI/UNI/MUL), extra (auto_increment).
    b. Identify the primary key column(s).
    c. Identify foreign key columns (columns ending in "_id" or named like another table's PK).
    d. Note ENUM columns and list their allowed values.
    e. Note JSON or TEXT columns — these may store variable-length structured data.
    f. Flag columns that are probably sensitive (email, password, token, secret, key, hash).

STEP 2 — ROW COUNT
  Call: run_select_query(sql="SELECT COUNT(*) AS total_rows FROM `{table_name}`")
  Note the exact row count.

STEP 3 — NULL ANALYSIS
  For every nullable column found in Step 1, call:
    run_select_query(sql="SELECT COUNT(*) AS null_count FROM `{table_name}` WHERE `<column>` IS NULL")
  Report the null rate as a percentage: null_count / total_rows × 100.
  Flag any nullable column where null_count = 0 — it should probably be NOT NULL.

STEP 4 — CARDINALITY CHECK (for non-PK, non-TEXT columns)
  For each ENUM, TINYINT, VARCHAR(<=100), or similar low-cardinality column, call:
    run_select_query(sql="SELECT `<column>`, COUNT(*) AS n FROM `{table_name}` GROUP BY `<column>` ORDER BY n DESC LIMIT 20")
  This reveals the distribution of values — useful for spotting defaults, outliers, or skew.

STEP 5 — DATE RANGE (if a date/datetime column exists)
  For each DATETIME or DATE column, call:
    run_select_query(sql="SELECT MIN(`<column>`) AS earliest, MAX(`<column>`) AS latest FROM `{table_name}`")
  Report the time span of data in this table.

STEP 6 — DUPLICATE CHECK (optional, skip for tables with >100k rows to avoid slow scans)
  If the table has a column that should be unique (email, slug, username), call:
    run_select_query(sql="SELECT `<column>`, COUNT(*) AS n FROM `{table_name}` GROUP BY `<column>` HAVING n > 1 LIMIT 10")
  Report any duplicates found.

STEP 7 — REPORT
  Write a structured report with these sections:

  ## Table: `{table_name}`

  ### Schema Summary
  Markdown table: Column | Type | Nullable | Key | Notes

  ### Row Count
  Exact number with context (e.g. "1,243 rows — moderate dataset").

  ### Null Analysis
  Which columns have nulls and at what rate. Any concerns flagged.

  ### Value Distributions
  For each ENUM or low-cardinality column: bar chart in text or table of value → count.

  ### Date Range
  If applicable: earliest and latest timestamps and the span in days/months/years.

  ### Duplicate Check Results
  Pass or Fail for each uniqueness check, with examples if duplicates exist.

  ### Key Relationships
  List inferred foreign key references based on column naming conventions.

  ### Observations & Recommendations
  Up to five actionable observations (e.g. "status column has only 2 of 3 ENUM values
  in use — 'archived' status is unused").

IMPORTANT RULES:
  • All SQL must be single-statement SELECT queries. No writes of any kind.
  • If any tool call raises a "table excluded" error, stop immediately and explain
    that `{table_name}` is restricted for privacy/security reasons.
  • Do not expose raw password, token, or hash values even if they appear in samples.
    Redact them as [REDACTED] in your report.

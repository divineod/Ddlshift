# ddlshift

Compares two Postgres schemas and works out the SQL that turns the live one into the target one, for teams that change databases in use.

Needs Python 3.10+, psycopg 3 and Postgres. Set `DATABASE_URL`, then run `python ddlshift.py` for a demo, or run `init`, `seed`, `plan` and `apply` one at a time.
It only touches the schemas `ddlshift_live` and `ddlshift_target`, which `init` drops and recreates.

This is a starting point for a larger planner: it compares table names, column names and column types only.

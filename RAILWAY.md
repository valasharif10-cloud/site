# Deploy on Railway

1. Push this folder to a GitHub repo (db.sqlite3 and .venv are ignored by .gitignore).
2. Railway -> New Project -> Deploy from GitHub repo.
3. In the project: + New -> Database -> PostgreSQL.
4. Open your web service -> Variables:
   - DATABASE_URL         = ${{Postgres.DATABASE_URL}}
   - SECRET_KEY           = (a long random string)
   - ZARINPAL_MERCHANT_ID = (your merchant id)
   - MEDIA_ROOT           = /data/img
5. Web service -> Settings -> Volumes -> + New Volume -> Mount path: /data
6. Settings -> Networking -> Generate Domain.

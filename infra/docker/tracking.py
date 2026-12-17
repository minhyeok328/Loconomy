import os
import sys

from sqlalchemy import URL

# Pass the database URI to MLflow via its environment, not the command line.
os.environ["MLFLOW_BACKEND_STORE_URI"] = URL.create(
    "postgresql+psycopg2",
    username="loconomy_tracking",
    password=os.environ["LOCONOMY_MLFLOW_DB_PASSWORD"],
    host=os.environ.get("LOCONOMY_MLFLOW_DB_HOST", "db"),
    database="loconomy_mlflow",
).render_as_string(hide_password=False)
os.environ.pop("LOCONOMY_MLFLOW_DB_PASSWORD")
os.execv(sys.executable, [
    sys.executable, "-m", "mlflow", "server", "--host", "0.0.0.0", "--port", "5000",
    "--workers", "1", "--serve-artifacts", "--artifacts-destination", "/artifacts",
    "--allowed-hosts", "localhost:*,127.0.0.1:*,mlflow:5000",
])

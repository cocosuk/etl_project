from datetime import datetime, timedelta
import os

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

PROJECT_ROOT = os.environ.get(
    "ETL_PROJECT_ROOT",
    "/opt/airflow/etl_project"
)

default_args = {
    "owner": "etl-student",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="block3_etl",
    default_args=default_args,
    description="Минимальный DAG для ETL pipeline (Extract → Transform → Load)",
    schedule=None,
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=["etl", "homework"],
) as dag:

    run_etl_bash = BashOperator(
        task_id="run_etl_pipeline",
        bash_command=f'cd {PROJECT_ROOT} && PYTHONPATH={PROJECT_ROOT} python -m src.load',
    )

    run_etl_bash
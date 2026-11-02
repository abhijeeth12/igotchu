from datetime import datetime

import pandas as pd
from airflow import DAG
from airflow.operators.python import PythonOperator


def load_orders(ds, **_):
    df = pd.read_csv(f"s3://raw/orders/{ds}.csv")
    df.to_parquet(f"s3://warehouse/orders/dt={ds}/part.parquet")


with DAG("daily_orders", start_date=datetime(2024, 1, 1), schedule="@daily", catchup=False) as dag:
    PythonOperator(task_id="load", python_callable=load_orders)

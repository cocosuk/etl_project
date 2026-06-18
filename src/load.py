import pandas as pd
from sqlalchemy import text
from src.database import engine

def ensure_tables():
    """
    Создаёт таблицы DWH в стиле Star Schema.

    Модель:
    - Dimension tables (dim): customers, products
    - Fact tables (fact): orders, payments, events

    Использованы суррогатные ключи (*_key) как PRIMARY KEY.
    Бизнес-ключи (оригинальные ID) сохранены для traceability.
    """
    print("🛠 Проверяем/создаём таблицы DWH (Star Schema)...")
    with engine.begin() as conn:
        conn.execute(text("""
            -- =====================
            -- DIMENSIONS
            -- =====================
            CREATE TABLE IF NOT EXISTS dim_customers (
                customer_key    SERIAL PRIMARY KEY,           -- surrogate key
                customer_id     INTEGER UNIQUE NOT NULL,      -- business key
                full_name       TEXT,
                full_name_clean TEXT,
                email           TEXT,
                phone           TEXT,
                phone_normalized TEXT,
                city            TEXT,
                created_at      TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS dim_products (
                product_key  SERIAL PRIMARY KEY,
                product_id   INTEGER UNIQUE NOT NULL,
                product_name TEXT,
                category     TEXT,
                price        NUMERIC(12,2),
                currency     TEXT,
                is_active    BOOLEAN
            );

            -- =====================
            -- FACTS
            -- =====================
            CREATE TABLE IF NOT EXISTS fact_orders (
                order_key       SERIAL PRIMARY KEY,
                order_id        INTEGER UNIQUE NOT NULL,
                customer_id     INTEGER REFERENCES dim_customers(customer_id),  -- business key ref for simplicity
                product_id      INTEGER REFERENCES dim_products(product_id),
                quantity        INTEGER,
                unit_price      NUMERIC(12,2),
                currency        TEXT,
                order_timestamp TIMESTAMP,
                status          TEXT
            );

            CREATE TABLE IF NOT EXISTS fact_payments (
                payment_key       SERIAL PRIMARY KEY,
                payment_id        INTEGER UNIQUE NOT NULL,
                order_id          INTEGER REFERENCES fact_orders(order_id),
                payment_method    TEXT,
                amount            NUMERIC(12,2),
                currency          TEXT,
                payment_timestamp TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS fact_events (
                event_key       SERIAL PRIMARY KEY,
                event_id        INTEGER UNIQUE NOT NULL,
                customer_id     INTEGER REFERENCES dim_customers(customer_id),
                event_type      TEXT,
                event_timestamp TIMESTAMP,
                product_id      INTEGER
            );
        """))
    print("✅ DWH таблицы (Star Schema) готовы!\n")


def get_existing_ids(table: str, id_col: str):
    """Возвращает множество уже существующих ID в таблице."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text(f"SELECT {id_col} FROM {table}"))
            return {row[0] for row in result}
    except Exception:
        return set()


def get_max_timestamp(table: str, ts_col: str):
    """Возвращает максимальную метку времени в таблице (для инкрементальной загрузки)."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text(f"SELECT MAX({ts_col}) FROM {table}"))
            return result.scalar()
    except Exception:
        return None


def load_data_to_db(cleaned_data):
    print("\n Загрузка данных В DWH n")

    import pandas as pd
    from pathlib import Path

    rejected_dir = Path("rejected")
    rejected_dir.mkdir(exist_ok=True)

    # 1. dim_customers (идемпотентная загрузка — только новые)
    cust = cleaned_data['customers'].copy()
    existing_cust = get_existing_ids('dim_customers', 'customer_id')
    cust = cust[~cust['customer_id'].isin(existing_cust)]
    if len(cust) > 0:
        cust.to_sql('dim_customers', engine, if_exists='append', index=False)
    print(f"✅ dim_customers → {len(cust)} новых строк (всего в источнике: {len(cleaned_data['customers'])})")

    # После загрузки покупателей берём актуальный список из БД (для инкрементальности)
    valid_customers = get_existing_ids('dim_customers', 'customer_id')

    # 2. dim_products (идемпотентная загрузка — только новые)
    prod = cleaned_data['products'].copy()
    existing_prod = get_existing_ids('dim_products', 'product_id')
    prod = prod[~prod['product_id'].isin(existing_prod)]
    if len(prod) > 0:
        prod.to_sql('dim_products', engine, if_exists='append', index=False)
    print(f"✅ dim_products → {len(prod)} новых строк (всего в источнике: {len(cleaned_data['products'])})\n")

    # 3. fact_orders — инкрементально по timestamp + защита от дубликатов PK
    orders = cleaned_data['orders'].copy()
    # Берём актуальные ID из БД (включая только что загруженные на этом запуске)
    valid_products = get_existing_ids('dim_products', 'product_id')
    valid_customers = get_existing_ids('dim_customers', 'customer_id')

    # Фильтрация по ссылочной целостности
    bad_product_orders = orders[~orders['product_id'].isin(valid_products)]
    bad_customer_orders = orders[orders['customer_id'].notna() & ~orders['customer_id'].isin(valid_customers)]

    if len(bad_product_orders) > 0:
        bad_product_orders.to_csv(rejected_dir / "rejected_orders_bad_product.csv", index=False)
        print(f"   orders: {len(bad_product_orders)} записей с несуществующим product_id → сохранено в rejected/")

    if len(bad_customer_orders) > 0:
        bad_customer_orders.to_csv(rejected_dir / "rejected_orders_bad_customer.csv", index=False)
        print(f"   orders: {len(bad_customer_orders)} записей с несуществующим customer_id → сохранено в rejected/")

    # Оставляем только валидные по FK
    orders = orders[orders['product_id'].isin(valid_products) & 
                    (orders['customer_id'].isna() | orders['customer_id'].isin(valid_customers))]

    # === Инкрементальная фильтрация ===
    max_order_ts = get_max_timestamp('fact_orders', 'order_timestamp')
    existing_order_ids = get_existing_ids('fact_orders', 'order_id')

    if max_order_ts is not None:
        orders = orders[orders['order_timestamp'] > max_order_ts]
    orders = orders[~orders['order_id'].isin(existing_order_ids)]

    if len(orders) > 0:
        orders.to_sql('fact_orders', engine, if_exists='append', index=False)
    print(f"✅ fact_orders → {len(orders)} новых строк\n")

    # После загрузки заказов обновляем список валидных order_id из БД (для инкрементальности)
    valid_orders = get_existing_ids('fact_orders', 'order_id')

    # 4. fact_payments — инкрементально
    payments = cleaned_data['payments'].copy()
    bad_payments = payments[~payments['order_id'].isin(valid_orders)]

    if len(bad_payments) > 0:
        bad_payments.to_csv(rejected_dir / "rejected_payments_bad_order.csv", index=False)
        print(f"   payments: {len(bad_payments)} записей с несуществующим order_id → сохранено в rejected/")

    payments = payments[payments['order_id'].isin(valid_orders)]

    # Инкрементальная фильтрация
    max_pay_ts = get_max_timestamp('fact_payments', 'payment_timestamp')
    existing_pay_ids = get_existing_ids('fact_payments', 'payment_id')

    if max_pay_ts is not None:
        payments = payments[payments['payment_timestamp'] > max_pay_ts]
    payments = payments[~payments['payment_id'].isin(existing_pay_ids)]

    if len(payments) > 0:
        payments.to_sql('fact_payments', engine, if_exists='append', index=False)
    print(f"✅ fact_payments → {len(payments)} новых строк\n")

    # 5. fact_events — инкрементально
    events = cleaned_data['events'].copy()
    events['customer_id'] = pd.to_numeric(events['customer_id'], errors='coerce').astype('Int64')
    
    # Актуальный список клиентов из БД
    valid_customers = get_existing_ids('dim_customers', 'customer_id')
    bad_events = events[events['customer_id'].notna() & ~events['customer_id'].isin(valid_customers)]

    if len(bad_events) > 0:
        bad_events.to_csv(rejected_dir / "rejected_events_bad_customer.csv", index=False)
        print(f"   events: {len(bad_events)} записей с несуществующим customer_id → сохранено в rejected/")

    events = events[events['customer_id'].isna() | events['customer_id'].isin(valid_customers)]

    # Инкрементальная фильтрация
    max_event_ts = get_max_timestamp('fact_events', 'event_timestamp')
    existing_event_ids = get_existing_ids('fact_events', 'event_id')

    if max_event_ts is not None:
        events = events[events['event_timestamp'] > max_event_ts]
    events = events[~events['event_id'].isin(existing_event_ids)]

    if len(events) > 0:
        events.to_sql('fact_events', engine, if_exists='append', index=False)
    print(f"✅ fact_events → {len(events)} новых строк\n")

    print(f"Rejected файлы сохранены в папку: {rejected_dir.resolve()}")
    print("Data Quality отчёт сформирован. Загрузка завершена")


if __name__ == "__main__":
    from src.extract import load_all_data
    from src.transform import transform_all_data

    raw_data = load_all_data()
    cleaned_data = transform_all_data(raw_data)
    
    ensure_tables()
    load_data_to_db(cleaned_data)
    
    print("\n✅ Полный ETL-пайплайн завершён!")
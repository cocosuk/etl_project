# block3_etl

ETL-пайплайн для загрузки разнородных данных интернет-магазина в PostgreSQL Data Warehouse (DWH).

Проект является частью домашнего задания (Блок 3 — ETL).

## Описание

Пайплайн извлекает данные из 5 источников разных форматов, выполняет очистку и нормализацию, загружает их в реляционную БД с контролем ссылочной целостности. Некачественные записи сохраняются в директорию `rejected/`.

## Структура проекта

```
block3_etl/
├── data/                  # Исходные данные
│   ├── customers.csv
│   ├── orders.json
│   ├── products.xlsx
│   ├── payments.csv       # разделитель ^
│   └── events.xml
├── rejected/              # Отбракованные записи (Data Quality)
├── dags/                  # Airflow DAG (минимальная оркестрация)
├── bridge/                # Kubernetes-манифесты (kustomize, сгенерированы)
│   ├── base/
│   └── overlays/desktop/
├── src/
│   ├── extract.py         # Извлечение данных
│   ├── transform.py       # Очистка и трансформации
│   ├── load.py            # Загрузка + создание таблиц + валидация FK
│   ├── database.py        # Подключение к Postgres (SQLAlchemy)
│   ├── queries.sql        # Аналитические запросы
│   └── test_transform.py  # Быстрая проверка трансформаций
├── docker-compose.yml     # Postgres 17
├── requirements.txt
└── README.md
```

## Технологии

- **Python 3**: pandas, openpyxl, sqlalchemy, psycopg2-binary, python-dotenv
- **PostgreSQL 17**
- **Docker Compose**
- **Kubernetes** (опционально, kustomize)

## Источники данных

| Файл            | Формат | Строк (примерно) | Особенности                  |
|-----------------|--------|------------------|------------------------------|
| customers.csv   | CSV    | 715              | Имена, телефоны, города      |
| orders.json     | JSON   | 1 220            | Заказы с timestamp и статусом|
| products.xlsx   | Excel  | 610              | Товары, категории, цены      |
| payments.csv    | CSV    | 1 012            | Разделитель `^`, ошибки в суммах |
| events.xml      | XML    | ~1 500           | События пользователей        |

## Этапы ETL

### 1. Extract (`src/extract.py`)

- Загрузка из всех источников
- Дедупликация по `*_id`
- Фильтрация некорректных `event_id` в XML

### 2. Transform (`src/transform.py`)

- Приведение имён колонок к snake_case
- Очистка строк (`strip`, замена пустых/unknown на NULL)
- Нормализация ФИО (удаление обращений, капитализация)
- Нормализация телефонов (→ формат `+7...`)
- Парсинг дат, приведение типов (`numeric`, `boolean`, `timestamp`)
- Обработка специальных значений (`error_amount`, "ИСТИНА"/"ЛОЖЬ")

### 3. Load (`src/load.py`)

1. Полное пересоздание таблиц (`create_tables`)
2. Загрузка `customers` и `products`
3. Загрузка `orders` с проверкой FK на `product_id` и `customer_id`
4. Загрузка `payments` с проверкой `order_id`
5. Загрузка `events` с проверкой `customer_id`
6. Сохранение rejected-записей в `rejected/`

## DWH Model (Star Schema)

Мы реализовали упрощённую **Star Schema**.

### Структура модели

**Dimension Tables (измерения):**
- `dim_customers` — клиенты (с суррогатным ключом `customer_key`)
- `dim_products` — товары (с суррогатным ключом `product_key`)

**Fact Tables (факты):**
- `fact_orders` — заказы
- `fact_payments` — платежи
- `fact_events` — события пользователей

### Ключевые решения

- **Суррогатные ключи** (`*_key`) используются как PRIMARY KEY в dimension-таблицах.
- Бизнес-ключи (`customer_id`, `product_id` и т.д.) сохранены как UNIQUE для связи с источниками и traceability.
- В fact-таблицах для простоты мы используем бизнес-ключи для связи с dimensions (в реальной DWH чаще используются суррогатные).
- Таблицы названы по конвенции `dim_*` / `fact_*` — это явно показывает Star Schema.
- Для событий (`fact_events`) связь по продукту оставлена упрощённой (только `product_id`).

Это позволяет удобно строить аналитику, сохраняя при этом возможность инкрементальной загрузки.

### Текущая схема

```sql
dim_customers (customer_key SERIAL PK, customer_id INTEGER UNIQUE, ...)
dim_products  (product_key SERIAL PK, product_id INTEGER UNIQUE, ...)

fact_orders   (order_key SERIAL PK, order_id UNIQUE, customer_id → dim_customers, ...)
fact_payments (payment_key SERIAL PK, ...)
fact_events   (event_key SERIAL PK, ...)
```

## Аналитические запросы

Готовые запросы лежат в [src/queries.sql](src/queries.sql):

1. Топ-10 клиентов по сумме покупок
2. Выручка по месяцам
3. Самые популярные товары (по количеству проданных единиц)
4. Последняя активность топ-5 самых активных покупателей
5. Пользователи без заказов

## Как запускать проект

### Вариант A — Только ETL (локально)

```bash
docker compose up -d          # только Postgres
pip install -r requirements.txt
python3 -m src.load
```

### Вариант B — Полный запуск через Airflow (рекомендуется)

```bash
docker compose up -d --build
```

Затем зайди в UI: http://localhost:8081

Подробная инструкция ниже в разделе **Airflow**.

### Полезные команды

```bash
# Посмотреть логи Airflow
docker compose logs -f airflow-webserver

# Остановить всё
docker compose down

# Полная очистка (включая данные Airflow)
docker compose down -v
```

## Как воспроизвести результат

### Быстрый способ (через Airflow в Docker)

```bash
docker compose up -d --build
```

Затем в браузере:
- Открой http://localhost:8081
- Залогинься admin / admin
- Trigger DAG `block3_etl`

### Локальный способ (без Airflow)

```bash
docker compose up -d
python3 -m src.load
```

Пайплайн:
- создаст таблицы (если их ещё нет),
- загрузит **только новые** записи (инкрементально),
- запишет проблемные записи в директорию `rejected/`.

После этого можно выполнить запросы:

```bash
docker exec -i mos_etl_postgres psql -U postgres -d etl_db < src/queries.sql
```

## Тесты

В проекте есть минимальные unit-тесты на трансформации:

```bash
# Установка (pytest уже в requirements)
pip install -r requirements.txt

# Запуск тестов
python3 -m pytest src/test_transform.py -v
```

Тесты проверяют:
- Нормализацию телефонов и имён
- Преобразование булевых значений и цен
- Обработку ошибочных значений (`error_amount`)

## Airflow (через Docker)

Теперь Airflow запускается через Docker Compose вместе с PostgreSQL. Это более стабильный и изолированный вариант.

### Запуск

1. Убедись, что старые контейнеры остановлены:

   ```bash
   docker compose down
   ```

2. (Опционально, но рекомендуется на mac) Укажи свой UID:

   ```bash
   echo "AIRFLOW_UID=$(id -u)" > .env
   ```

3. Запусти все сервисы (первый раз долго — сборка образа + инициализация):

   ```bash
   docker compose up -d --build
   ```

4. Следи за инициализацией (здесь происходит `airflow db init`, который создаёт все таблицы, включая "log"):

   ```bash
   docker compose logs -f airflow-init
   ```

   Дождись строки `=== Airflow initialization complete ===`

   Если там ошибка про "db init" — это именно то, что сейчас исправлено в compose.

4. Открой браузер:

   **http://localhost:8081**

### Логин в Airflow UI

- **Username:** `admin`
- **Password:** `admin`

### Что делать в UI (http://localhost:8081)

1. Залогинься под `admin` / `admin`.
2. Перейди на вкладку **DAGs**.
3. Найди DAG с именем **`block3_etl`**.
4. Включи переключатель **On** (если он выключен).
5. Нажми на название DAG `block3_etl`, чтобы зайти внутрь.
6. Нажми большую кнопку **Trigger DAG** (или "Запустить").
7. Перейди на вкладку **Graph** или **Grid**, чтобы следить за выполнением.
8. **Важно**: таблица с "failed" — это только журнал событий. Чтобы увидеть настоящую ошибку:
   - В **Grid** кликни **прямо по красному прямоугольнику** задачи `run_etl_pipeline`
   - Справа перейди на вкладку **Logs**
   - Пролистай до конца — там будет полный вывод и traceback.

После успешного выполнения задачи:
- Данные загрузятся в PostgreSQL (инкрементально).
- Проверить можно командой:

   ```bash
   docker exec -it mos_etl_postgres psql -U postgres -d etl_db -c "SELECT COUNT(*) FROM orders;"
   ```

**Быстрый способ увидеть ошибку без UI** (рекомендую):

```bash
docker compose exec airflow-webserver bash -c '
  cd /opt/airflow/etl_project &&
  PYTHONPATH=/opt/airflow/etl_project python -m src.load
'
```

Эта команда делает ровно то же самое, что BashOperator в DAG'е.

### Остановка

```bash
docker compose down
```

Чтобы полностью очистить данные Airflow (метаданные):

```bash
docker compose down -v
```

### Если Airflow всё равно ругается на "db init"

Выполни вручную в контейнере (временная отладка):

```bash
docker compose exec airflow-webserver airflow db migrate
```

Но в нормальном случае это должна делать `airflow-init`.

## Архитектурные решения

### DWH Model
- Выбрана **Star Schema** как наиболее подходящая для аналитики.
- Dimension таблицы: `dim_customers`, `dim_products`
- Fact таблицы: `fact_orders`, `fact_payments`, `fact_events`
- Добавлены суррогатные ключи для лучшей масштабируемости DWH.

- **Модульная структура ETL** — логика разделена на три файла (`extract.py`, `transform.py`, `load.py`). Каждый этап можно запускать и тестировать независимо.
- **Pandas-centric подход** — все источники данных унифицируются в pandas DataFrame. Это позволяет использовать один и тот же набор операций очистки независимо от исходного формата.
- **Инкрементальная загрузка** (минимальная реализация) — таблицы создаются один раз (`ensure_tables()` + `CREATE TABLE IF NOT EXISTS`). При повторных запусках загружаются только новые записи (по `max(timestamp)` для фактов + дедупликация по PK).
- **Data Quality через rejected-файлы** — при нарушении внешних ключей строки не отбрасываются молча и не ломают весь процесс. Они сохраняются в `rejected/` для последующего анализа.
- **Поддержка разнородных форматов** — один пайплайн обрабатывает CSV (в т.ч. с разделителем `^`), JSON, Excel и XML.
- **Простота локального окружения** — Docker Compose используется только для PostgreSQL. Все параметры подключения заданы по умолчанию и совпадают с `docker-compose.yml`.
- **Разделение кода и инфраструктуры** — Kubernetes-манифесты вынесены в `bridge/` (сгенерированы автоматически).

## Инфраструктура

### Docker Compose

Файл [docker-compose.yml](docker-compose.yml) поднимает:
- PostgreSQL (порт 5433)
- Airflow (webserver на порту **8081**, scheduler, triggerer, init)

Используется кастомный образ на базе `apache/airflow:2.9.3` с установленными зависимостями проекта.

### Kubernetes (bridge/)

В папке `bridge/` находятся сгенерированные манифесты kustomize для развёртывания в namespace `block3-etl`.

```bash
# Пример применения (при наличии кластера)
kubectl apply -k bridge/overlays/desktop
```

> ⚠️ Файлы в `bridge/` помечены как **Generated code, do not edit**.

## Data Quality

Все записи, нарушающие ссылочную целостность, сохраняются в `rejected/`:

- `rejected_orders_bad_product.csv`
- `rejected_orders_bad_customer.csv`
- `rejected_payments_bad_order.csv`
- `rejected_events_bad_customer.csv`

## Полезные команды

```bash
# Полный запуск ETL-пайплайна
python3 -m src.load

# Подключиться к базе и посмотреть таблицы
docker exec -it mos_etl_postgres psql -U postgres -d etl_db

# Выполнить все аналитические запросы из файла
docker exec -i mos_etl_postgres psql -U postgres -d etl_db < src/queries.sql

# Остановить и удалить контейнер PostgreSQL
docker compose down -v
```

## Контакты / Автор

Домашнее задание по курсу аналитики (Блок 3 — ETL).
Карсаков Михаил Андреевич

---

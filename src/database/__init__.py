# src/database/__init__.py
import sqlite3
import os

# Логгер (с запасным вариантом, чтобы модуль работал и при прямом запуске)
try:
    from logger import logger
except ImportError:  # прямой запуск файла: python src/database/__init__.py
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("CarWashAdmin")

try:
    from utils.money import KOPECKS_PER_RUBLE
except ImportError:  # прямой запуск файла
    KOPECKS_PER_RUBLE = 100

# Определяем путь к базе данных
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.path.join(BASE_DIR, 'data', 'carwash.db')

def get_connection():
    """Возвращает соединение с БД"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # Включаем контроль внешних ключей (в SQLite он по умолчанию выключен).
    # Теперь БД не даст оставить сирот: order_items/consumable_usage без заказа и т.п.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    """Создаёт таблицы, если их нет"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    # Таблица услуг. ДЕНЬГИ ХРАНЯТСЯ В КОПЕЙКАХ (INTEGER) — цена 500 ₽ = 50000.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            duration_min INTEGER DEFAULT 60
        )
    """)
    
    # Таблица заказов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP,
            car_number TEXT NOT NULL,
            car_model TEXT,
            client_phone TEXT,
            client_id INTEGER,
            car_class_id INTEGER,
            status TEXT DEFAULT 'queue',
            total_price INTEGER,
            payment_method TEXT,
            comment TEXT,
            shift_id INTEGER
        )
    """)
    
    # Таблица элементов заказа
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            service_id INTEGER,
            base_price INTEGER,
            final_price INTEGER,
            quantity INTEGER DEFAULT 1,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (service_id) REFERENCES services(id)
        )
    """)
    
    # Таблица клиентов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            car_number TEXT,
            car_model TEXT,
            phone TEXT,
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Таблица настроек
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    
    # Таблица пользователей
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'admin',
            is_active INTEGER DEFAULT 1,
            last_login TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Таблица смен
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shifts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            closed_at TIMESTAMP,
            revenue INTEGER DEFAULT 0
        )
    """)
    
    # Таблица классов авто
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS car_classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            coefficient REAL DEFAULT 1.0
        )
    """)
    
    # Пользователь по умолчанию
    cursor.execute("SELECT count(*) FROM users")
    if cursor.fetchone()[0] == 0:
        import bcrypt
        default_password = bcrypt.hashpw("admin123".encode(), bcrypt.gensalt())
        cursor.execute("""
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
        """, ("admin", default_password.decode(), "admin"))
        logger.info("Пользователь по умолчанию создан: admin / admin123")
    
    # Классы авто по умолчанию
    cursor.execute("SELECT count(*) FROM car_classes")
    if cursor.fetchone()[0] == 0:
        car_classes = [
            ('Мото / Квадро', 0.5),
            ('Малый класс (A, B)', 1.0),
            ('Средний класс (C, D)', 1.2),
            ('Бизнес класс (E, F)', 1.5),
            ('Внедорожник / Джип', 1.7),
            ('Минивэн / Фургон', 1.8),
            ('Грузовой / Микроавтобус', 2.0)
        ]
        cursor.executemany(
            "INSERT INTO car_classes (name, coefficient) VALUES (?, ?)",
            car_classes
        )
        logger.info("Классы автомобилей добавлены.")
    
    # Услуги по умолчанию (цены в копейках: 500 ₽ = 50000)
    cursor.execute("SELECT count(*) FROM services")
    if cursor.fetchone()[0] == 0:
        services = [
            ('Мойка кузова', 500 * KOPECKS_PER_RUBLE, 30),
            ('Мойка салона', 1500 * KOPECKS_PER_RUBLE, 60),
            ('Комплексная мойка автомобиля', 2500 * KOPECKS_PER_RUBLE, 90),
            ('Только коврики', 200 * KOPECKS_PER_RUBLE, 10),
            ('Антидождь', 1500 * KOPECKS_PER_RUBLE, 45),
            ('Чернение резины', 500 * KOPECKS_PER_RUBLE, 20),
            ('Покрытие воском', 2000 * KOPECKS_PER_RUBLE, 60),
            ('Покрытие кварцом', 5000 * KOPECKS_PER_RUBLE, 120)
        ]
        cursor.executemany(
            "INSERT INTO services (name, price, duration_min) VALUES (?, ?, ?)",
            services
        )
        logger.info("Базовые услуги добавлены.")

        # Таблица расходных материалов
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS consumables (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            unit TEXT DEFAULT 'шт',
            current_stock REAL DEFAULT 0,
            min_stock REAL DEFAULT 0,
            cost_per_unit INTEGER DEFAULT 0,
            last_restock DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Таблица списания расходников
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS consumable_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            consumable_id INTEGER NOT NULL,
            order_id INTEGER,
            quantity REAL NOT NULL,
            used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            notes TEXT,
            FOREIGN KEY (consumable_id) REFERENCES consumables(id),
            FOREIGN KEY (order_id) REFERENCES orders(id)
        )
    """)
    
    # Базовые расходники (если таблица пуста). Цены за единицу — в копейках.
    cursor.execute("SELECT count(*) FROM consumables")
    if cursor.fetchone()[0] == 0:
        default_consumables = [
            ('Шампунь для бесконтактной мойки', 'литр', 50, 10, 500 * KOPECKS_PER_RUBLE),
            ('Шампунь для ручной мойки', 'литр', 30, 5, 600 * KOPECKS_PER_RUBLE),
            ('Воск жидкий', 'литр', 20, 5, 800 * KOPECKS_PER_RUBLE),
            ('Антидождь', 'литр', 10, 2, 1500 * KOPECKS_PER_RUBLE),
            ('Чернитель резины', 'литр', 15, 3, 400 * KOPECKS_PER_RUBLE),
            ('Очиститель дисков', 'литр', 25, 5, 350 * KOPECKS_PER_RUBLE),
            ('Салфетки микрофибра', 'шт', 100, 20, 50 * KOPECKS_PER_RUBLE),
            ('Губки', 'шт', 50, 10, 30 * KOPECKS_PER_RUBLE),
        ]
        cursor.executemany("""
            INSERT INTO consumables (name, unit, current_stock, min_stock, cost_per_unit)
            VALUES (?, ?, ?, ?, ?)
        """, default_consumables)
        logger.info("Базовые расходники добавлены.")

    cursor.execute("""
        INSERT OR IGNORE INTO settings (key, value)
        VALUES ('language', 'ru')
    """)

    # Триггер: при удалении заказа автоматически чистим дочерние записи.
    # Страховка для всех путей удаления (FK включён — иначе будет IntegrityError).
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_orders_delete_children
        BEFORE DELETE ON orders
        BEGIN
            DELETE FROM order_items WHERE order_id = OLD.id;
            DELETE FROM consumable_usage WHERE order_id = OLD.id;
        END
    """)

    # Однократная миграция: деньги REAL (рубли) -> INTEGER (копейки).
    # Пересобирает таблицы со старой REAL-схемой, умножая значения на 100.
    migrate_money_to_kopecks(conn)

    conn.commit()
    conn.close()
    logger.info(f"База данных готова: {DB_PATH}")

def migrate_money_to_kopecks(conn):
    """
    Однократная миграция: денежные колонки REAL (рубли) -> INTEGER (копейки).

    SQLite не умеет ALTER COLUMN TYPE, поэтому таблицы пересобираются:
    создаётся копия с INTEGER-колонкой, данные переносятся с ROUND(x*100),
    старая таблица удаляется, новая переименовывается.
    Пересборка выполняется только если колонка ещё имеет тип REAL,
    поэтому повторный запуск безопасен.
    """
    cursor = conn.cursor()

    def column_type(table, column):
        cursor.execute(f"PRAGMA table_info({table})")
        for col in cursor.fetchall():
            if col['name'] == column:
                return (col['type'] or '').upper()
        return None

    # (таблица, колонка, DDL новой таблицы, SELECT-перенос данных)
    K = KOPECKS_PER_RUBLE
    rebuilds = [
        (
            "services", "price",
            """CREATE TABLE services_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price INTEGER NOT NULL,
                duration_min INTEGER DEFAULT 60
            )""",
            f"INSERT INTO services_new SELECT id, name, CAST(ROUND(price * {K}) AS INTEGER), duration_min FROM services"
        ),
        (
            "orders", "total_price",
            """CREATE TABLE orders_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP,
                car_number TEXT NOT NULL,
                car_model TEXT,
                client_phone TEXT,
                client_id INTEGER,
                car_class_id INTEGER,
                status TEXT DEFAULT 'queue',
                total_price INTEGER,
                payment_method TEXT,
                comment TEXT,
                shift_id INTEGER
            )""",
            f"""INSERT INTO orders_new
                SELECT id, created_at, updated_at, car_number, car_model,
                       client_phone, client_id, car_class_id, status,
                       CAST(ROUND(total_price * {K}) AS INTEGER),
                       payment_method, comment, shift_id
                FROM orders"""
        ),
        (
            "order_items", "final_price",
            """CREATE TABLE order_items_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER,
                service_id INTEGER,
                base_price INTEGER,
                final_price INTEGER,
                quantity INTEGER DEFAULT 1,
                FOREIGN KEY (order_id) REFERENCES orders(id),
                FOREIGN KEY (service_id) REFERENCES services(id)
            )""",
            f"INSERT INTO order_items_new SELECT id, order_id, service_id, CAST(ROUND(base_price * {K}) AS INTEGER), CAST(ROUND(final_price * {K}) AS INTEGER), quantity FROM order_items"
        ),
        (
            "shifts", "revenue",
            """CREATE TABLE shifts_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                closed_at TIMESTAMP,
                revenue INTEGER DEFAULT 0
            )""",
            f"INSERT INTO shifts_new SELECT id, username, opened_at, closed_at, CAST(ROUND(revenue * {K}) AS INTEGER) FROM shifts"
        ),
        (
            "consumables", "cost_per_unit",
            """CREATE TABLE consumables_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                unit TEXT DEFAULT 'шт',
                current_stock REAL DEFAULT 0,
                min_stock REAL DEFAULT 0,
                cost_per_unit INTEGER DEFAULT 0,
                last_restock DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
            f"INSERT INTO consumables_new SELECT id, name, unit, current_stock, min_stock, CAST(ROUND(cost_per_unit * {K}) AS INTEGER), last_restock, created_at, updated_at FROM consumables"
        ),
    ]

    to_rebuild = [
        (table, ddl, insert)
        for table, column, ddl, insert in rebuilds
        if column_type(table, column) == 'REAL'
    ]

    if not to_rebuild:
        return

    logger.info(f"Миграция денег REAL -> INTEGER (копейки): таблицы {[t for t, _, _ in to_rebuild]}")

    # Внешние ключи отключаем на время пересборки: DROP TABLE родителя
    # при включённых FK вызвал бы неявный DELETE и нарушение ссылочности.
    # ВАЖНО: PRAGMA foreign_keys не действует внутри открытой транзакции,
    # поэтому сначала закрываем возможную неявную транзакцию соединения.
    conn.commit()
    old_fk = cursor.execute("PRAGMA foreign_keys").fetchone()[0]
    cursor.execute("PRAGMA foreign_keys = OFF")
    conn.isolation_level = None  # ручное управление транзакцией
    cursor.execute("BEGIN")

    try:
        for table, ddl, insert in to_rebuild:
            cursor.execute(ddl)
            cursor.execute(insert)
            cursor.execute(f"DROP TABLE {table}")
            cursor.execute(f"ALTER TABLE {table}_new RENAME TO {table}")

        # Триггер удаляется вместе с таблицей orders — пересоздаём.
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_orders_delete_children
            BEFORE DELETE ON orders
            BEGIN
                DELETE FROM order_items WHERE order_id = OLD.id;
                DELETE FROM consumable_usage WHERE order_id = OLD.id;
            END
        """)

        cursor.execute("COMMIT")
        logger.info("Миграция денег завершена: суммы переведены в копейки")
    except Exception as e:
        cursor.execute("ROLLBACK")
        logger.error(f"Ошибка миграции денег, изменения откатены: {e}")
        raise
    finally:
        conn.isolation_level = ""
        cursor.execute(f"PRAGMA foreign_keys = {old_fk}")
        # Индексы пересобранных таблиц удалены вместе с ними — восстанавливаем.
        for sql in (
            "CREATE INDEX IF NOT EXISTS idx_orders_car_number ON orders(car_number)",
            "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status)",
            "CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at)",
            "CREATE INDEX IF NOT EXISTS idx_orders_client_id ON orders(client_id)",
            "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id)",
        ):
            try:
                cursor.execute(sql)
            except Exception as e:
                logger.warning(f"Индекс не восстановлен: {e}")


def create_indexes():
    """Создаёт индексы для оптимизации"""
    conn = get_connection()
    cursor = conn.cursor()
    
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_orders_car_number ON orders(car_number)",
        "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status)",
        "CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at)",
        "CREATE INDEX IF NOT EXISTS idx_orders_client_id ON orders(client_id)",
        "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_clients_car_number ON clients(car_number)",
        "CREATE INDEX IF NOT EXISTS idx_clients_phone ON clients(phone)",
    ]
    
    created = 0
    for sql in indexes:
        try:
            cursor.execute(sql)
            created += 1
        except Exception as e:
            logger.warning(f"Индекс не создан: {e}")
    
    conn.commit()
    conn.close()
    logger.info(f"Создано индексов: {created}")

if __name__ == "__main__":
    init_db()
    create_indexes()

# src/database/db.py

import sqlite3
import logging
from pathlib import Path
from src.config import config

logger = logging.getLogger(__name__)


def init_db(db_path: str = None) -> None:
    """Инициализирует базу данных, создаёт все необходимые таблицы."""
    if db_path is None:
        db_path = config.DB_PATH
    
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # ----- Таблица записей -----
    cur.execute('''
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            phone TEXT NOT NULL,
            service TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT DEFAULT 'active',
            created_at TEXT NOT NULL
        )
    ''')
    
    # ----- Таблица слотов -----
    cur.execute('''
        CREATE TABLE IF NOT EXISTS slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            is_available INTEGER DEFAULT 1,
            is_active INTEGER DEFAULT 1,
            is_confirmed INTEGER DEFAULT 0,
            generated_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    ''')
    
    # ----- Таблица партий слотов -----
    cur.execute('''
        CREATE TABLE IF NOT EXISTS slot_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            generated_at TEXT NOT NULL,
            confirmed_at TEXT,
            status TEXT DEFAULT 'pending'
        )
    ''')
    
    # ----- Индексы -----
    cur.execute('CREATE INDEX IF NOT EXISTS idx_bookings_user_id ON bookings(user_id)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_bookings_date ON bookings(date)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_bookings_status ON bookings(status)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_slots_date_time ON slots(date, time)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_slots_available ON slots(is_available)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_slots_confirmed ON slots(is_confirmed)')
    
    conn.commit()
    conn.close()
    
    logger.info(f"База данных инициализирована: {db_path}")


def get_connection() -> sqlite3.Connection:
    """Возвращает соединение с базой данных."""
    return sqlite3.connect(config.DB_PATH)
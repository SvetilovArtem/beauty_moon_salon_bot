# src/database/queries.py (дополняем)

import sqlite3
import logging
from datetime import datetime, timedelta
from src.config import config

logger = logging.getLogger(__name__)


def get_connection() -> sqlite3.Connection:
    return sqlite3.connect(config.DB_PATH)


# ============================================================
# ФУНКЦИИ ДЛЯ РАБОТЫ СО СЛОТАМИ
# ============================================================

def get_available_slots(date_str: str) -> list[str]:
    """Возвращает список доступных слотов на дату.
    
    Слот считается доступным ТОЛЬКО если:
    - is_confirmed = 1 (подтверждён)
    - is_active = 1 (не отключён админом)
    - is_available = 1 (нет записи клиента)
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('''
        SELECT time FROM slots
        WHERE date = ? 
            AND is_confirmed = 1 
            AND is_active = 1 
            AND is_available = 1
        ORDER BY time
    ''', (date_str,))
    rows = cur.fetchall()
    conn.close()
    return [row[0] for row in rows]


def get_all_slots_for_date(date_str: str) -> list[dict]:
    """Возвращает все слоты на дату с информацией о записях."""
    conn = get_connection()
    cur = conn.cursor()
    
    cur.execute('''
        SELECT 
            s.time, 
            s.is_available, 
            s.is_active,
            s.is_confirmed,
            b.id as booking_id,
            b.username as booking_username
        FROM slots s
        LEFT JOIN bookings b ON b.date = s.date AND b.time = s.time AND b.status = 'active'
        WHERE s.date = ?
        ORDER BY s.time
    ''', (date_str,))
    
    rows = cur.fetchall()
    conn.close()
    
    result = []
    for row in rows:
        result.append({
            'time': row[0],
            'is_available': bool(row[1]),
            'is_active': bool(row[2]),
            'is_confirmed': bool(row[3]),
            'booking_id': row[4],
            'booking_username': row[5]
        })
    return result


def toggle_slot_status(date_str: str, time_str: str, field: str, value: int) -> bool:
    """Изменяет статус слота (для админа)."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f'''
        UPDATE slots 
        SET {field} = ?, updated_at = ?
        WHERE date = ? AND time = ?
    ''', (value, datetime.now().isoformat(), date_str, time_str))
    updated = cur.rowcount > 0
    conn.commit()
    conn.close()
    
    if updated:
        logger.info(f"🔄 Слот {date_str} {time_str}: {field} = {value}")
    return updated


def has_booking_on_slot(date_str: str, time_str: str) -> dict | None:
    """Проверяет, есть ли активная запись на слот."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('''
        SELECT id, username, phone, service
        FROM bookings
        WHERE date = ? AND time = ? AND status = 'active'
        LIMIT 1
    ''', (date_str, time_str))
    row = cur.fetchone()
    conn.close()
    
    if row:
        return {
            'id': row[0],
            'username': row[1] or 'Не указан',
            'phone': row[2],
            'service': row[3]
        }
    return None


def mark_slot_as_booked(date_str: str, time_str: str) -> None:
    """Отмечает слот как занятый."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('''
        UPDATE slots 
        SET is_available = 0, updated_at = ?
        WHERE date = ? AND time = ?
    ''', (datetime.now().isoformat(), date_str, time_str))
    conn.commit()
    conn.close()


def mark_slot_as_free(date_str: str, time_str: str) -> None:
    """Отмечает слот как свободный."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('''
        UPDATE slots 
        SET is_available = 1, updated_at = ?
        WHERE date = ? AND time = ?
    ''', (datetime.now().isoformat(), date_str, time_str))
    conn.commit()
    conn.close()



def save_booking(user_id, username, phone, service, date, time):
    """Сохраняет запись и отмечает слот как занятый."""
    conn = get_connection()
    cur = conn.cursor()
    
    cur.execute('''
        INSERT INTO bookings (user_id, username, phone, service, date, time, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'active', ?)
    ''', (user_id, username, phone, service, date, time, datetime.now().isoformat()))
    booking_id = cur.lastrowid
    conn.commit()
    conn.close()
    
    mark_slot_as_booked(date, time)
    logger.info(f"✅ Создана запись #{booking_id} на {date} {time}")
    return booking_id


def cancel_booking(booking_id, user_id):
    """Отменяет запись и освобождает слот."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('SELECT date, time FROM bookings WHERE id = ? AND user_id = ?', (booking_id, user_id))
    row = cur.fetchone()
    
    if not row:
        conn.close()
        return False
    
    date_str, time_str = row
    
    cur.execute('''
        UPDATE bookings SET status = 'cancelled'
        WHERE id = ? AND user_id = ? AND status = 'active'
    ''', (booking_id, user_id))
    updated = cur.rowcount > 0
    conn.commit()
    conn.close()
    
    if updated:
        mark_slot_as_free(date_str, time_str)
        logger.info(f"❌ Отменена запись #{booking_id}, слот {date_str} {time_str} освобождён")
    
    return updated


def get_user_bookings(user_id, limit=5):
    """Получает последние активные записи пользователя."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('''
        SELECT id, service, date, time FROM bookings
        WHERE user_id = ? AND status = 'active'
        ORDER BY id DESC LIMIT ?
    ''', (user_id, limit))
    rows = cur.fetchall()
    conn.close()
    return rows


def get_all_bookings(status=None, limit=50):
    """Получает все записи с фильтром по статусу."""
    conn = get_connection()
    cur = conn.cursor()
    
    if status:
        cur.execute('''
            SELECT id, user_id, username, phone, service, date, time, status, created_at
            FROM bookings
            WHERE status = ?
            ORDER BY id DESC LIMIT ?
        ''', (status, limit))
    else:
        cur.execute('''
            SELECT id, user_id, username, phone, service, date, time, status, created_at
            FROM bookings
            ORDER BY id DESC LIMIT ?
        ''', (limit,))
    
    rows = cur.fetchall()
    conn.close()
    return rows


def get_today_bookings():
    """Получает активные записи на сегодня."""
    today = datetime.now().strftime("%d.%m.%Y")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute('''
        SELECT id, user_id, username, phone, service, time, status
        FROM bookings
        WHERE date = ? AND status = 'active'
        ORDER BY time
    ''', (today,))
    rows = cur.fetchall()
    conn.close()
    return rows


def get_statistics():
    """Получает статистику по записям."""
    conn = get_connection()
    cur = conn.cursor()
    
    total = cur.execute('SELECT COUNT(*) FROM bookings').fetchone()[0]
    active = cur.execute('SELECT COUNT(*) FROM bookings WHERE status = "active"').fetchone()[0]
    cancelled = cur.execute('SELECT COUNT(*) FROM bookings WHERE status = "cancelled"').fetchone()[0]
    today = cur.execute(
        'SELECT COUNT(*) FROM bookings WHERE date = ? AND status = "active"',
        (datetime.now().strftime("%d.%m.%Y"),)
    ).fetchone()[0]
    
    conn.close()
    return {
        'total': total,
        'active': active,
        'cancelled': cancelled,
        'today': today
    }
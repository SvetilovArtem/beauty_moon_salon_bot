import logging
from datetime import datetime, timedelta
from src.database.queries import get_connection
from src.config import config

logger = logging.getLogger(__name__)


class SlotService:
    """Сервис для управления слотами."""
    
    DEFAULT_TIMES = [
        "10:00", "11:00", "12:00", "13:00",
        "14:00", "15:00", "16:00", "17:00",
        "18:00", "19:00"
    ]
    
    GENERATE_DAYS = 14
    CONFIRMATION_HOURS = 1
    
    @classmethod
    def needs_generation(cls) -> bool:
        """Проверяет, нужно ли генерировать новые слоты."""
        conn = get_connection()
        cur = conn.cursor()
        
        today = datetime.now().strftime("%d.%m.%Y")
        future_date = (datetime.now() + timedelta(days=cls.GENERATE_DAYS - 1)).strftime("%d.%m.%Y")
        
        cur.execute('''
            SELECT COUNT(*) FROM slots
            WHERE date >= ? AND date <= ?
        ''', (today, future_date))
        
        count = cur.fetchone()[0]
        conn.close()
        
        return count == 0
    
    @classmethod
    def generate_slots_for_period(cls) -> dict | None:
        """Генерирует слоты на 14 дней вперёд."""
        conn = get_connection()
        cur = conn.cursor()
        
        today = datetime.now().strftime("%d.%m.%Y")
        future_date = (datetime.now() + timedelta(days=cls.GENERATE_DAYS - 1)).strftime("%d.%m.%Y")
        
        # Проверяем, есть ли уже слоты
        cur.execute('''
            SELECT COUNT(*) FROM slots
            WHERE date >= ? AND date <= ?
        ''', (today, future_date))
        
        if cur.fetchone()[0] > 0:
            conn.close()
            logger.info("Слоты на этот период уже существуют, генерация пропущена")
            return None
        
        start_date = datetime.now()
        end_date = start_date + timedelta(days=cls.GENERATE_DAYS - 1)
        
        start_str = start_date.strftime("%d.%m.%Y")
        end_str = end_date.strftime("%d.%m.%Y")
        now_iso = datetime.now().isoformat()
        
        # Создаём партию
        cur.execute('''
            INSERT INTO slot_batches (start_date, end_date, generated_at, status)
            VALUES (?, ?, ?, 'pending')
        ''', (start_str, end_str, now_iso))
        batch_id = cur.lastrowid
        
        # Генерируем слоты
        total_slots = 0
        for i in range(cls.GENERATE_DAYS):
            date = start_date + timedelta(days=i)
            date_str = date.strftime("%d.%m.%Y")
            
            for time_str in cls.DEFAULT_TIMES:
                cur.execute('''
                    INSERT INTO slots 
                    (date, time, is_available, is_active, is_confirmed, generated_at, updated_at)
                    VALUES (?, ?, 1, 1, 0, ?, ?)
                ''', (date_str, time_str, now_iso, now_iso))
                total_slots += 1
        
        conn.commit()
        conn.close()
        
        logger.info(f"✅ Сгенерировано {total_slots} слотов на период {start_str} - {end_str}")
        
        return {
            'start_date': start_str,
            'end_date': end_str,
            'total_slots': total_slots,
            'batch_id': batch_id,
            'days': cls.GENERATE_DAYS
        }
    
    @classmethod
    def get_pending_dates(cls) -> list[str]:
        """Возвращает список дат с неподтверждёнными слотами."""
        conn = get_connection()
        cur = conn.cursor()
        cur.execute('''
            SELECT DISTINCT date FROM slots
            WHERE is_confirmed = 0
            ORDER BY date
        ''')
        rows = cur.fetchall()
        conn.close()
        return [row[0] for row in rows]
    
    @classmethod
    def get_confirmation_deadline(cls, batch_id: int) -> datetime | None:
        """Возвращает время подтверждения."""
        conn = get_connection()
        cur = conn.cursor()
        cur.execute('''
            SELECT generated_at FROM slot_batches WHERE id = ?
        ''', (batch_id,))
        row = cur.fetchone()
        conn.close()
        
        if row:
            generated_at = datetime.fromisoformat(row[0])
            return generated_at + timedelta(hours=cls.CONFIRMATION_HOURS)
        return None
    
    @classmethod
    def confirm_slots(cls, batch_id: int = None) -> dict:
        """Подтверждает слоты."""
        conn = get_connection()
        cur = conn.cursor()
        
        now_iso = datetime.now().isoformat()
        
        if batch_id:
            cur.execute('''
                UPDATE slots 
                SET is_confirmed = 1, updated_at = ?
                WHERE id IN (
                    SELECT id FROM slots 
                    WHERE date IN (SELECT date FROM slot_batches WHERE id = ?)
                    AND is_confirmed = 0
                )
            ''', (now_iso, batch_id))
        else:
            cur.execute('''
                UPDATE slots 
                SET is_confirmed = 1, updated_at = ?
                WHERE is_confirmed = 0
            ''', (now_iso,))
        
        confirmed = cur.rowcount
        
        cur.execute('''
            UPDATE slot_batches 
            SET status = 'confirmed', confirmed_at = ?
            WHERE status = 'pending'
        ''', (now_iso,))
        
        conn.commit()
        conn.close()
        
        logger.info(f"✅ Подтверждено {confirmed} слотов")
        
        total = cls.get_total_slots()
        active = cls.get_active_slots()
        disabled = total - active
        
        return {
            'confirmed_slots': active,
            'disabled_slots': disabled,
            'total_slots': total
        }
    
    @classmethod
    def get_total_slots(cls) -> int:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute('SELECT COUNT(*) FROM slots')
        count = cur.fetchone()[0]
        conn.close()
        return count
    
    @classmethod
    def get_active_slots(cls) -> int:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute('''
            SELECT COUNT(*) FROM slots 
            WHERE is_active = 1 AND is_confirmed = 1
        ''')
        count = cur.fetchone()[0]
        conn.close()
        return count
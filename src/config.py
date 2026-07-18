import os
from dotenv import load_dotenv

load_dotenv()


class Config:

    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    
    ADMIN_IDS: list[int] = [
        int(id.strip()) 
        for id in os.getenv("ADMIN_IDS", "").split(",") 
        if id.strip()
    ]
    
    SALON_NAME: str = os.getenv("SALON_NAME", "Салон красоты")
    SALON_ADDRESS: str = os.getenv("SALON_ADDRESS", "Адрес не указан")
    SALON_PHONE: str = os.getenv("SALON_PHONE", "Телефон не указан")
    SALON_WORK_HOURS: str = os.getenv("SALON_WORK_HOURS", "10:00 - 20:00")
    
    DB_PATH: str = os.getenv("DB_PATH", "data/bookings.db")
    
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    @classmethod
    def ensure_dirs(cls) -> None:

        db_dir = os.path.dirname(cls.DB_PATH)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        
        logs_dir = "logs"
        if not os.path.exists(logs_dir):
            os.makedirs(logs_dir, exist_ok=True)
    
    @classmethod
    def validate(cls) -> bool:
        if not cls.BOT_TOKEN:
            raise ValueError("BOT_TOKEN не задан! Проверьте файл .env")
        if not cls.ADMIN_IDS:
            raise ValueError("ADMIN_IDS не задан! Укажите хотя бы один Telegram ID")
        return True


config = Config()
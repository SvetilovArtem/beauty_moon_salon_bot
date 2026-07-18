import logging
import sys
from datetime import datetime
from pathlib import Path


def setup_logging(log_level: str = "INFO") -> None:

    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    level = getattr(logging, log_level.upper(), logging.INFO)
    
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    file_handler = logging.FileHandler(
        log_dir / "bot.log",
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)
    

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)
    

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    

    root_logger.handlers.clear()
    
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    

    logging.getLogger("aiogram").setLevel(logging.WARNING)
    logging.getLogger("aiohttp").setLevel(logging.WARNING)
    
    logging.info(f"📋 Логирование настроено (уровень: {log_level})")


def format_booking_for_display(
    booking_id: int,
    service: str,
    date: str,
    time: str,
    status: str = "active"
) -> str:

    status_emoji = {
        'active': '✅',
        'cancelled': '❌',
        'completed': '✔️'
    }.get(status, '❓')
    
    status_text = {
        'active': 'Активна',
        'cancelled': 'Отменена',
        'completed': 'Выполнена'
    }.get(status, 'Неизвестно')
    
    return (
        f"🆔 #{booking_id}\n"
        f"✂️ {service}\n"
        f"📅 {date} в {time}\n"
        f"{status_emoji} {status_text}"
    )


def get_date_range(days: int = 5) -> list[dict]:

    result = []
    for i in range(days):
        date = datetime.now() + timedelta(days=i)
        result.append({
            'label': date.strftime("%d.%m (%a)"),  # "25.12 (Ср)"
            'callback': f"date_{i}",
            'date_str': date.strftime("%d.%m.%Y")   # "25.12.2024"
        })
    return result


from datetime import timedelta
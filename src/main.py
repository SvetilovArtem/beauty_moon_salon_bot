import asyncio
import logging
from datetime import datetime, timedelta
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand
from dotenv import load_dotenv

# Добавляем путь к src в sys.path, чтобы можно было импортировать модули
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config
from src.database.db import init_db
from src.handlers import common, client, admin
from src.services.slot_service import SlotService
from src.keyboards.admin import get_slots_confirmation_kb
from src.utils.helpers import setup_logging

logger = logging.getLogger(__name__)


# ============================================================
# НАСТРОЙКА КОМАНД ДЛЯ МЕНЮ БОТА
# ============================================================

async def set_commands(bot: Bot) -> None:
    """Устанавливает команды для меню бота (отображаются при вводе /)."""
    commands = [
        BotCommand(command="start", description="🚀 Запустить бота"),
        BotCommand(command="help", description="❓ Помощь"),
        BotCommand(command="bookings", description="📊 Все записи (админ)"),
        BotCommand(command="stats", description="📈 Статистика (админ)"),
    ]
    await bot.set_my_commands(commands)
    logger.info("✅ Команды бота установлены")


# ============================================================
# ФОНОВАЯ ЗАДАЧА: ГЕНЕРАЦИЯ СЛОТОВ
# ============================================================

async def check_and_generate_slots(bot: Bot) -> None:
    """Фоновая задача: проверяет каждую ночь, нужно ли генерировать слоты.
    
    Генерация происходит только если на ближайшие 14 дней
    нет ни одного подтверждённого слота.
    """
    while True:
        now = datetime.now()
        
        # Ждём до следующей полуночи + 1 минута
        next_run = now.replace(hour=0, minute=1, second=0, microsecond=0)
        if now > next_run:
            next_run = next_run + timedelta(days=1)
        
        wait_seconds = (next_run - now).total_seconds()
        logger.info(f"⏳ Следующая проверка слотов через {wait_seconds/3600:.1f} часов")
        await asyncio.sleep(wait_seconds)
        
        # Проверяем, нужно ли генерировать слоты
        logger.info("🔄 Проверка необходимости генерации слотов...")
        
        try:
            if SlotService.needs_generation():
                logger.info("🆕 Нет слотов на ближайшие 14 дней. Запуск генерации...")
                
                result = SlotService.generate_slots_for_period()
                
                if result:
                    deadline = SlotService.get_confirmation_deadline(result['batch_id'])
                    deadline_str = deadline.strftime("%H:%M") if deadline else "через час"
                    
                    # Уведомляем всех админов
                    for admin_id in config.ADMIN_IDS:
                        await bot.send_message(
                            admin_id,
                            f"🆕 **Созданы новые слоты!**\n\n"
                            f"📅 Период: {result['start_date']} - {result['end_date']}\n"
                            f"📊 Всего слотов: {result['total_slots']}\n"
                            f"📆 Дней: {result['days']}\n\n"
                            f"⏰ У вас есть **{SlotService.CONFIRMATION_HOURS} час** (до {deadline_str}), "
                            f"чтобы отключить ненужные слоты.\n"
                            f"Для управления перейдите в меню: **🕐 Управление слотами**\n\n"
                            f"⚠️ Слоты, которые вы не отключите, станут доступны клиентам.",
                            reply_markup=get_slots_confirmation_kb(result['batch_id'])
                        )
                    
                    # Запускаем таймер автоматического подтверждения
                    if deadline:
                        asyncio.create_task(auto_confirm_slots_after_delay(
                            bot,
                            result['batch_id'],
                            deadline
                        ))
                    
                    logger.info(f"✅ Сгенерировано {result['total_slots']} слотов")
                else:
                    logger.warning("⚠️ Генерация слотов не удалась")
            else:
                logger.info("✅ Слоты на ближайшие 14 дней уже существуют")
        except Exception as e:
            logger.error(f"❌ Ошибка при генерации слотов: {e}")


# ============================================================
# АВТОМАТИЧЕСКОЕ ПОДТВЕРЖДЕНИЕ СЛОТОВ
# ============================================================

async def auto_confirm_slots_after_delay(bot: Bot, batch_id: int, deadline: datetime) -> None:
    """Автоматически подтверждает слоты через час после создания."""
    now = datetime.now()
    wait_seconds = (deadline - now).total_seconds()
    
    if wait_seconds > 0:
        logger.info(f"⏳ Автоподтверждение слотов через {wait_seconds:.0f} секунд")
        await asyncio.sleep(wait_seconds)
    
    try:
        # Подтверждаем слоты
        result = SlotService.confirm_slots(batch_id)
        
        if result:
            for admin_id in config.ADMIN_IDS:
                await bot.send_message(
                    admin_id,
                    f"✅ **Слоты автоматически подтверждены!**\n\n"
                    f"📊 Доступно для записи: {result['confirmed_slots']} слотов\n"
                    f"🚫 Отключено: {result['disabled_slots']} слотов\n"
                    f"📌 Всего: {result['total_slots']} слотов\n\n"
                    f"Клиенты теперь могут записываться на эти слоты."
                )
            logger.info("✅ Слоты автоматически подтверждены")
    except Exception as e:
        logger.error(f"❌ Ошибка при автоматическом подтверждении слотов: {e}")


# ============================================================
# ПЕРВИЧНАЯ ГЕНЕРАЦИЯ СЛОТОВ ПРИ ЗАПУСКЕ
# ============================================================

async def initial_slot_generation(bot: Bot) -> None:
    """Генерирует слоты при первом запуске, если их нет."""
    try:
        if SlotService.needs_generation():
            logger.info("🆕 Первичная генерация слотов...")
            result = SlotService.generate_slots_for_period()
            
            if result:
                deadline = SlotService.get_confirmation_deadline(result['batch_id'])
                deadline_str = deadline.strftime("%H:%M") if deadline else "через час"
                
                for admin_id in config.ADMIN_IDS:
                    await bot.send_message(
                        admin_id,
                        f"🆕 **Созданы новые слоты!**\n\n"
                        f"📅 Период: {result['start_date']} - {result['end_date']}\n"
                        f"📊 Всего слотов: {result['total_slots']}\n"
                        f"📆 Дней: {result['days']}\n\n"
                        f"⏰ У вас есть **{SlotService.CONFIRMATION_HOURS} час** (до {deadline_str}), "
                        f"чтобы отключить ненужные слоты.\n"
                        f"Для управления перейдите в меню: **🕐 Управление слотами**",
                        reply_markup=get_slots_confirmation_kb(result['batch_id'])
                    )
                
                if deadline:
                    asyncio.create_task(auto_confirm_slots_after_delay(
                        bot,
                        result['batch_id'],
                        deadline
                    ))
                
                logger.info(f"✅ Первичная генерация: {result['total_slots']} слотов")
        else:
            logger.info("✅ Слоты уже существуют, первичная генерация не требуется")
    except Exception as e:
        logger.error(f"❌ Ошибка при первичной генерации слотов: {e}")


# ============================================================
# ГЛАВНАЯ ФУНКЦИЯ
# ============================================================

async def main() -> None:
    """Главная функция запуска бота."""
    # Создаём необходимые директории
    config.ensure_dirs()
    
    # Настраиваем логирование
    setup_logging(config.LOG_LEVEL)
    
    # Инициализация базы данных
    init_db()
    logger.info("✅ База данных инициализирована")
    
    # Создаём бота и диспетчер
    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher()
    
    # Подключаем все роутеры
    dp.include_router(admin.router)    # Админ-меню, управление слотами
    dp.include_router(client.router)   # Запись, мои записи
    dp.include_router(common.router)   # /start, /help, отмена

    
    # Устанавливаем команды
    await set_commands(bot)
    
    # Запускаем первичную генерацию слотов (если нужно)
    await initial_slot_generation(bot)
    
    # Запускаем фоновую задачу по генерации слотов
    asyncio.create_task(check_and_generate_slots(bot))
    
    logger.info("🤖 Бот запущен и готов к работе!")
    
    # Запуск поллинга
    try:
        await dp.start_polling(bot)
    except KeyboardInterrupt:
        logger.info("🛑 Бот остановлен вручную")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
    finally:
        await bot.session.close()
        logger.info("👋 Сессия бота закрыта")


# ============================================================
# ТОЧКА ВХОДА
# ============================================================

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Бот остановлен")
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
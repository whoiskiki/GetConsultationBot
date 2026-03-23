from apscheduler.schedulers.background import BackgroundScheduler
from database import db
from utils.helpers import format_date_russian, get_admin_week_dates
from config import Config
from bot import bot
import logging


def weekly_reset():
    """Еженедельный сброс: очищает расписание, но сохраняет пользователей"""
    db.admin_slots.clear()
    db.booked_slots.clear()
    db.slot_locations.clear()

    # Сбрасываем состояния пользователей
    for chat_id in db.user_states:
        db.user_states[chat_id] = 'registered'

    db.save_schedule()
    logging.info("🔄 Еженедельный сброс: расписание очищено")

    # Уведомляем админов
    next_week = get_admin_week_dates()
    next_monday = format_date_russian(next_week[0])
    next_sunday = format_date_russian(next_week[6])

    for admin_id in Config.get_admin_ids():
        try:
            bot.send_message(
                admin_id,
                f"🔄 <b>Еженедельный сброс выполнен</b>\n\n"
                f"✅ Расписание на неделю ({next_monday} — {next_sunday}) очищено\n"
                f"✅ Данные пользователей сохранены\n"
                f"➕ Добавьте новые слоты через админ-панель",
                parse_mode='HTML'
            )
        except:
            pass


def init_scheduler():
    """Инициализация планировщика"""
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        weekly_reset,
        trigger='cron',
        day_of_week='sun',
        hour=0,
        minute=0,
        timezone=Config.TIMEZONE
    )
    scheduler.start()
    logging.info(f"📅 Планировщик запущен (сброс каждое воскресенье в 00:00 {Config.TIMEZONE})")
    return scheduler
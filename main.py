import logging
from bot import bot
from database import db
from utils.scheduler import init_scheduler
import handlers.user_handlers
import handlers.admin_handlers

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    # Запуск планировщика
    scheduler = init_scheduler()

    logging.info(f"🤖 Бот запущен. Админы: {__import__('config').Config.get_admin_ids()}")

    try:
        bot.polling(none_stop=True, interval=0)
    except KeyboardInterrupt:
        logging.info("🛑 Остановка бота...")
        scheduler.shutdown()
        db.save_schedule()

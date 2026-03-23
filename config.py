import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
    ADMIN_IDS_RAW = os.getenv('ADMIN_IDS', '')
    TIMEZONE = os.getenv('TIMEZONE', 'Europe/Moscow')

    @staticmethod
    def get_admin_ids():
        """Возвращает множество chat_id администраторов"""
        if not Config.ADMIN_IDS_RAW:
            return set()
        try:
            return set(int(x.strip()) for x in Config.ADMIN_IDS_RAW.split(',') if x.strip())
        except ValueError:
            return set()
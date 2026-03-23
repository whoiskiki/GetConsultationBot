import telebot
from config import Config

bot = telebot.TeleBot(Config.BOT_TOKEN)

def get_bot():
    """Возвращает экземпляр бота"""
    return bot


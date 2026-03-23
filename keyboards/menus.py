from telebot import types
from utils.helpers import is_admin


def get_main_menu(chat_id, university_id, return_markup=False):
    """Главное меню бота"""
    sendMess = (
        f'Добрый день! 👋\n'
        f'Ваш идентификатор: <code>{university_id}</code>\n\n'
        f'Я помощник для записи на консультацию к Кочевадову В.А.\n'
        f'Чем могу помочь?'
    )

    markup = types.InlineKeyboardMarkup()
    markup.row_width = 2
    markup.add(
        types.InlineKeyboardButton("Запись на консультацию", callback_data='signUp'),
        types.InlineKeyboardButton("Отмена записи", callback_data='cansel')
    )

    admin_buttons = [types.InlineKeyboardButton("Доступное расписание", callback_data='timetable')]
    if is_admin(chat_id):
        admin_buttons.append(types.InlineKeyboardButton("⚙️ Админ-панель", callback_data='admin_panel'))

    markup.add(*admin_buttons)

    if return_markup:
        return markup
    else:
        from bot import bot
        bot.send_message(chat_id, sendMess, parse_mode='HTML', reply_markup=markup)


def get_back_button(callback_data='back_to_main'):
    """Кнопка «Назад»"""
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔙 Назад", callback_data=callback_data))
    return markup


def get_refresh_button():
    """Кнопка обновления расписания"""
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🔄 Обновить", callback_data='refresh_timetable'),
        types.InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')
    )
    return markup
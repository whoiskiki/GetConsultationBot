from datetime import datetime, timedelta
from database import db


def format_date_russian(date_str):
    """Форматирование даты в русский вид: '15 марта (Пн)'"""
    date_obj = datetime.strptime(date_str, '%Y-%m-%d')
    weekdays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
    months = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
              'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
    return f"{date_obj.day} {months[date_obj.month - 1]} ({weekdays[date_obj.weekday()]})"


def is_admin(chat_id):
    """Проверка, является ли пользователь администратором"""
    from config import Config
    return chat_id in Config.get_admin_ids()


def get_week_dates(for_admin=False):
    """Возвращает список дат недели (Пн-Вс)"""
    today = datetime.now().date()
    monday = today - timedelta(days=today.weekday())

    if for_admin and today.weekday() == 6:  # Воскресенье для админа
        monday = monday + timedelta(days=7)

    return [(monday + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(7)]


def get_current_week_dates():
    """Даты текущей недели для пользователей"""
    return get_week_dates(for_admin=False)


def get_admin_week_dates():
    """Даты недели для админа (в воскресенье — следующая неделя)"""
    return get_week_dates(for_admin=True)


def get_user_visible_dates():
    """Даты, которые видит пользователь для записи"""
    today = datetime.now().date()
    current_monday = today - timedelta(days=today.weekday())

    # Всегда показываем текущую неделю
    dates = [(current_monday + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(7)]

    # Проверяем следующую неделю
    next_monday = current_monday + timedelta(days=7)
    for i in range(7):
        date_str = (next_monday + timedelta(days=i)).strftime('%Y-%m-%d')
        if today.weekday() == 6 or (date_str in db.admin_slots and db.admin_slots[date_str]):
            dates.append(date_str)

    return dates
from bot import bot
from telebot import types
from database import db
from keyboards.menus import get_main_menu
from utils.helpers import format_date_russian, get_admin_week_dates, is_admin


@bot.callback_query_handler(func=lambda call: call.data == 'admin_panel')
def show_admin_panel(call):
    """Показ админ-панели"""
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)

    if not is_admin(chat_id):
        bot.send_message(chat_id, "🔐 Доступ запрещён")
        return

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("📋 Все записи", callback_data='admin_view_bookings'),
        types.InlineKeyboardButton("🗓️ Управление слотами", callback_data='admin_manage_slots'),
        types.InlineKeyboardButton("👥 Список пользователей", callback_data='admin_view_users'),
        types.InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')
    )
    bot.send_message(chat_id, "⚙️ <b>Админ-панель</b>\n\nВыберите действие:", parse_mode='HTML', reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == 'back_to_main')
def back_to_main(call):
    """Возврат в главное меню"""
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)

    if db.is_user_registered(chat_id):
        university_id = db.get_user_university_id(chat_id)
        db.user_states[chat_id] = 'registered'
        get_main_menu(chat_id, university_id)
    else:
        bot.send_message(chat_id, "Пожалуйста, пройдите регистрацию через /start", parse_mode='HTML')


@bot.callback_query_handler(func=lambda call: call.data == 'admin_view_bookings')
def admin_view_bookings(call):
    """Просмотр всех записей"""
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)

    week_dates = get_admin_week_dates()
    week_bookings = {k: v for k, v in db.booked_slots.items() if k in week_dates}

    if not week_bookings:
        bot.send_message(chat_id, "📭 Нет активных записей на эту неделю")
        return

    msg = "📋 <b>Все записи на неделю:</b>\n\n"
    for date_str in sorted(week_bookings.keys()):
        slots = week_bookings[date_str]
        if slots:
            date_display = format_date_russian(date_str)
            msg += f"📅 {date_display}:\n"

            for time, user_info in sorted(slots.items()):
                university_id = user_info.get('university_id', '?')
                user_chat_id = user_info.get('chat_id', '?')
                username = user_info.get('username', 'нет')
                booked_at = user_info.get('booked_at', '?')
                location = db.slot_locations.get(date_str, {}).get(time, 'Адрес не указан')

                msg += f"  ⏰ {time} — {university_id}\n"
                msg += f"     👤 ID: <code>{user_chat_id}</code>"
                if username != 'нет':
                    msg += f", @{username}"
                msg += f"\n     📍 {location}\n"
                msg += f"     📝 Записан: {booked_at}\n\n"

    bot.send_message(chat_id, msg, parse_mode='HTML')


@bot.callback_query_handler(func=lambda call: call.data == 'admin_manage_slots')
def admin_manage_slots(call):
    """Управление слотами: выбор даты"""
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)

    week_dates = get_admin_week_dates()
    today = __import__('datetime').datetime.now().date()

    week_label = "📅 <b>Расписание на СЛЕДУЮЩУЮ неделю:</b>" if today.weekday() == 6 else "📅 <b>Расписание на текущую неделю:</b>"

    markup = types.InlineKeyboardMarkup(row_width=1)

    for date_str in week_dates:
        date_obj = __import__('datetime').datetime.strptime(date_str, '%Y-%m-%d').date()
        if date_obj < today or date_obj.weekday() == 6:  # Пропускаем прошедшие и воскресенья
            continue

        date_display = format_date_russian(date_str)
        existing = db.admin_slots.get(date_str, [])
        markup.add(
            types.InlineKeyboardButton(
                f"{date_display} • слотов: {len(existing)}",
                callback_data=f'admin_date_{date_str}'
            )
        )

    if not markup.keyboard:
        bot.send_message(chat_id,
                         "✅ Все даты на этой неделе уже прошли.\nНовое расписание будет доступно в понедельник.",
                         parse_mode='HTML')
        return

    markup.add(types.InlineKeyboardButton("🔙 Назад", callback_data='admin_panel'))
    bot.send_message(chat_id, f"{week_label}\n\nВыберите дату для добавления/удаления времени:", parse_mode='HTML',
                     reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith('admin_date_'))
def admin_select_date(call):
    """Выбор даты → редактор слотов"""
    chat_id = call.message.chat.id
    date_str = call.data.replace('admin_date_', '')
    bot.answer_callback_query(call.id)
    _render_admin_date_editor(chat_id, date_str)


def _render_admin_date_editor(chat_id, date_str):
    """Внутренняя функция: интерфейс редактирования слотов"""
    today = __import__('datetime').datetime.now().date()
    date_obj = __import__('datetime').datetime.strptime(date_str, '%Y-%m-%d').date()

    if date_obj < today:
        bot.send_message(chat_id,
                         f"⚠️ Нельзя редактировать слоты на {format_date_russian(date_str)} — эта дата уже прошла.",
                         parse_mode='HTML')
        return

    existing = db.admin_slots.get(date_str, [])
    booked = db.booked_slots.get(date_str, {})
    date_display = format_date_russian(date_str)

    msg = f"🗓️ <b>{date_display}</b>\n\n"

    if existing:
        msg += "<b>Текущие слоты:</b>\n\n"
        for slot_time in sorted(existing):
            is_booked = slot_time in booked
            if is_booked:
                user_info = booked[slot_time]
                msg += f"⏰ <b>{slot_time}</b> — 🔴 ЗАНЯТ ({user_info.get('university_id', '?')})\n"
            else:
                msg += f"⏰ <b>{slot_time}</b> — 🟢 Свободен\n"
        msg += "\n"
    else:
        msg += "Слоты не добавлены.\n\n"

    msg += (
        "➕ <b>Добавить новый слот:</b>\n"
        "Напишите <b>время и адрес</b> через запятую или пробел:\n\n"
        "<code>ВРЕМЯ, АДРЕС</code>\n\n"
        "Примеры:\n"
        "<code>14:30, г. Санкт-Петербург, ул. Пушкина, 15, 305</code>\n"
        "<code>14:30 Спб ул. Колотушкина 15 305</code>"
    )

    markup = types.InlineKeyboardMarkup(row_width=2)

    for slot_time in sorted(existing):
        if slot_time not in booked:
            markup.add(types.InlineKeyboardButton(f"❌ Удалить {slot_time}",
                                                  callback_data=f'admin_delete_slot_{date_str}_{slot_time}'))

    if existing:
        markup.add(types.InlineKeyboardButton("🗑️ Удалить ВСЕ слоты", callback_data=f'admin_clear_{date_str}'))

    markup.add(types.InlineKeyboardButton("🔙 Назад", callback_data='admin_manage_slots'))

    bot.send_message(chat_id, msg, parse_mode='HTML', reply_markup=markup)
    db.user_states[chat_id] = f'admin_adding_{date_str}'


@bot.message_handler(func=lambda m: m.chat.id in __import__('config').Config.get_admin_ids()
                                    and isinstance(db.user_states.get(m.chat.id), str)
                                    and db.user_states[m.chat.id].startswith('admin_adding_'))
def admin_add_slot(message):
    """Добавление слота администратором"""
    chat_id = message.chat.id
    state = db.user_states[chat_id]
    date_str = state.replace('admin_adding_', '')

    today = __import__('datetime').datetime.now().date()
    date_obj = __import__('datetime').datetime.strptime(date_str, '%Y-%m-%d').date()
    if date_obj < today:
        bot.send_message(chat_id, "⚠️ Нельзя добавлять слоты в прошедшие даты!", parse_mode='HTML')
        _render_admin_date_editor(chat_id, date_str)
        return

    text = message.text.strip()

    # Парсинг: время, адрес
    if ',' in text:
        parts = [p.strip() for p in text.split(',', 1)]
        time_input = parts[0].strip()
        address_full = parts[1].strip() if len(parts) > 1 else ''
    else:
        parts = text.split(None, 1)
        time_input = parts[0].strip()
        address_full = parts[1].strip() if len(parts) > 1 else ''

    if not address_full:
        bot.send_message(chat_id,
                         "❌ <b>Неверный формат!</b>\n\nНужно указать время и адрес:\n<code>ВРЕМЯ, АДРЕС</code> или "
                         "<code>ВРЕМЯ АДРЕС</code>",
                         parse_mode='HTML')
        return

    # Валидация времени
    try:
        __import__('datetime').datetime.strptime(time_input, '%H:%M')
    except ValueError:
        bot.send_message(chat_id, f"❌ Неверный формат времени <b>{time_input}</b>.", parse_mode='HTML')
        return

    location = address_full

    if date_str not in db.admin_slots:
        db.admin_slots[date_str] = []

    if time_input in db.admin_slots[date_str]:
        existing_location = db.slot_locations.get(date_str, {}).get(time_input, '')
        if existing_location == location:
            bot.send_message(chat_id, f"⚠️ Время {time_input} уже добавлено.\n📍 {existing_location}", parse_mode='HTML')
        else:
            if date_str not in db.slot_locations:
                db.slot_locations[date_str] = {}
            db.slot_locations[date_str][time_input] = location
            db.save_schedule()
            bot.send_message(chat_id, f"✅ Адрес обновлён!\n⏰ {time_input}\n📍 {location}", parse_mode='HTML')
    else:
        db.admin_slots[date_str].append(time_input)
        db.admin_slots[date_str].sort()
        if date_str not in db.slot_locations:
            db.slot_locations[date_str] = {}
        db.slot_locations[date_str][time_input] = location
        db.save_schedule()
        bot.send_message(chat_id, f"✅ Слот добавлен!\n⏰ {time_input}\n📍 {location}", parse_mode='HTML')

    _render_admin_date_editor(chat_id, date_str)


@bot.callback_query_handler(func=lambda call: call.data.startswith('admin_delete_slot_'))
def admin_delete_single_slot(call):
    """Удаление одного слота"""
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)

    parts = call.data.replace('admin_delete_slot_', '').split('_')
    date_str = '_'.join(parts[:-1])
    time_slot = parts[-1]
    date_display = format_date_russian(date_str)

    today = __import__('datetime').datetime.now().date()
    date_obj = __import__('datetime').datetime.strptime(date_str, '%Y-%m-%d').date()
    if date_obj < today:
        bot.send_message(chat_id, "⚠️ Нельзя удалять слоты из прошедших дат!", parse_mode='HTML')
        return

    if date_str not in db.admin_slots or time_slot not in db.admin_slots[date_str]:
        bot.send_message(chat_id, "⚠️ Такой слот не найден!", parse_mode='HTML')
        return

    # Уведомление пользователя, если слот занят
    if date_str in db.booked_slots and time_slot in db.booked_slots[date_str]:
        user_info = db.booked_slots[date_str][time_slot]
        user_chat_id = user_info.get('chat_id')
        user_university_id = user_info.get('university_id', '?')

        try:
            bot.send_message(
                user_chat_id,
                f"⚠️ <b>Ваша запись отменена!</b>\n\n👤 {user_university_id}\n📅 {date_display}\n⏰ {time_slot}",
                parse_mode='HTML'
            )
        except Exception as e:
            __import__('logging').error(f"Не удалось отправить уведомление: {e}")

        del db.booked_slots[date_str][time_slot]
        if not db.booked_slots[date_str]:
            del db.booked_slots[date_str]

    db.admin_slots[date_str].remove(time_slot)
    if not db.admin_slots[date_str]:
        del db.admin_slots[date_str]

    db.save_schedule()
    bot.send_message(chat_id, f"✅ Слот {time_slot} на {date_display} удалён.", parse_mode='HTML')
    _render_admin_date_editor(chat_id, date_str)


@bot.callback_query_handler(func=lambda call: call.data.startswith('admin_clear_'))
def admin_clear_slots(call):
    """Удаление всех слотов даты"""
    chat_id = call.message.chat.id
    date_str = call.data.replace('admin_clear_', '')
    bot.answer_callback_query(call.id)

    today = __import__('datetime').datetime.now().date()
    date_obj = __import__('datetime').datetime.strptime(date_str, '%Y-%m-%d').date()
    if date_obj < today:
        bot.send_message(chat_id, "⚠️ Нельзя удалять слоты из прошедших дат!", parse_mode='HTML')
        return

    notified_count = 0
    if date_str in db.booked_slots:
        date_display = format_date_russian(date_str)
        for time_slot, user_info in list(db.booked_slots[date_str].items()):
            try:
                bot.send_message(
                    user_info.get('chat_id'),
                    f"⚠️ <b>Ваша запись отменена!</b>\n\n👤 {user_info.get('university_id', '?')}\n📅 {date_display}\n⏰ {time_slot}",
                    parse_mode='HTML'
                )
                notified_count += 1
            except:
                pass
        del db.booked_slots[date_str]

    removed = len(db.admin_slots.get(date_str, []))
    if date_str in db.admin_slots:
        del db.admin_slots[date_str]

    db.save_schedule()
    bot.send_message(chat_id, f"🗑️ Удалено {removed} слотов.\n📩 Уведомлено: {notified_count}", parse_mode='HTML')
    _render_admin_date_editor(chat_id, date_str)


@bot.callback_query_handler(func=lambda call: call.data == 'admin_view_users')
def admin_view_users(call):
    """Просмотр зарегистрированных пользователей"""
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)

    msg = "👥 <b>Пользователи:</b>\n\n"

    if not db.registered_users:
        bot.send_message(chat_id, "👥 Нет зарегистрированных пользователей")
        return

    for cid, data in db.registered_users.items():
        university_id = data.get('university_id', '?')
        registered_at = data.get('registered_at', '?')
        role = "👑 Админ" if is_admin(int(cid)) else "👤 Пользователь"
        msg += f"{role}: ID {university_id} (chat_id: {cid})\n📝 Зарегистрирован: {registered_at}\n\n"

    bot.send_message(chat_id, msg, parse_mode='HTML')


# --- Админские команды ---
from config import Config
from functools import wraps


def admin_only(func):
    @wraps(func)
    def wrapped(message):
        if message.from_user.id not in Config.get_admin_ids():
            bot.send_message(message.chat.id, "🔐 У вас нет прав для этой операции.")
            return None
        return func(message)

    return wrapped


@admin_only
@bot.message_handler(commands=['add_admin'])
def add_admin_command(message):
    try:
        new_admin_id = int(message.text.split()[1])
        Config.ADMIN_IDS_RAW += f",{new_admin_id}"
        bot.send_message(message.chat.id,
                         f"✅ Пользователь {new_admin_id} добавлен в админы.\n⚠️ Для постоянного сохранения добавьте его в файл .env")
    except (IndexError, ValueError):
        bot.send_message(message.chat.id, "❌ Использование: /add_admin <chat_id>")


@bot.message_handler(commands=['myid'])
def show_my_id(message):
    bot.send_message(message.chat.id, f"Ваш chat_id: <code>{message.from_user.id}</code>", parse_mode='HTML')


@admin_only
@bot.message_handler(commands=['force_reset'])
def force_reset_command(message):
    """Принудительный сброс для тестов"""
    from utils.scheduler import weekly_reset
    weekly_reset()
    bot.send_message(message.chat.id, "🔄 Расписание сброшено принудительно")
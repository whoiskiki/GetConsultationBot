from bot import bot
from telebot import types
from database import db
from keyboards.menus import get_main_menu, get_refresh_button
from utils.helpers import format_date_russian, get_user_visible_dates


@bot.message_handler(commands=['start'])
def start_handler(message):
    """Обработчик команды /start"""
    chat_id = message.chat.id

    if db.is_user_registered(chat_id):
        db.user_states[chat_id] = 'registered'
        university_id = db.get_user_university_id(chat_id)
        get_main_menu(chat_id, university_id)
    else:
        db.user_states[chat_id] = 'waiting_university_id'
        bot.send_message(
            chat_id,
            "Добрый день! 👋\nЯ помощник для записи на консультацию к Кочевадову В.А.\n\n"
            "<b>Для начала представьтесь:</b>\n"
            "Напишите ваш <b>университетский ID</b> (например, SPbU12345 или ITMO67890):",
            parse_mode='HTML'
        )


@bot.message_handler(func=lambda m: db.user_states.get(m.chat.id) == 'waiting_university_id')
def get_university_id(message):
    """Обработчик ввода университетского ID"""
    chat_id = message.chat.id
    university_id = message.text.strip()

    if len(university_id) < 3:
        bot.send_message(chat_id, "Идентификатор слишком короткий. Пожалуйста, введите корректный ID:")
        return

    db.add_user(chat_id, university_id)
    db.user_states[chat_id] = 'registered'
    get_main_menu(chat_id, university_id)


@bot.message_handler(func=lambda m: db.user_states.get(m.chat.id) == 'registered')
def registered_user_handler(message):
    """Обработчик сообщений от зарегистрированных пользователей"""
    if message.text == "/start":
        university_id = db.get_user_university_id(message.chat.id)
        get_main_menu(message.chat.id, university_id)
    else:
        bot.send_message(
            message.chat.id,
            "Пожалуйста, используйте кнопки ниже для взаимодействия с ботом. "
            "Или введите /start для отображения меню."
        )


@bot.callback_query_handler(func=lambda call: call.data == 'signUp')
def start_booking(call):
    """Начало процесса записи"""
    chat_id = call.message.chat.id

    if db.user_states.get(chat_id) != 'registered':
        bot.answer_callback_query(call.id, "Сначала пройдите регистрацию через /start")
        return

    bot.answer_callback_query(call.id)
    visible_dates = get_user_visible_dates()
    has_available = any(len(db.get_available_slots(date)) > 0 for date in visible_dates)

    if not has_available:
        bot.send_message(
            chat_id,
            "😔 <b>К сожалению, запись на текущую неделю закрыта.</b>\n\n"
            "Администратор ещё не добавил доступное время.\n"
            "Пожалуйста, попробуйте позже или свяжитесь с администратором.",
            parse_mode='HTML'
        )
        return

    markup = types.InlineKeyboardMarkup(row_width=1)
    buttons = []

    for date_str in visible_dates:
        available = db.get_available_slots(date_str)
        if available:
            date_display = format_date_russian(date_str)
            buttons.append(
                types.InlineKeyboardButton(
                    f"{date_display} • свободно: {len(available)}",
                    callback_data=f'day_{date_str}'
                )
            )

    if not buttons:
        bot.send_message(chat_id, "😔 На ближайшее время нет доступных слотов. Попробуйте позже.", parse_mode='HTML')
        return

    markup.add(*buttons)
    bot.send_message(chat_id, "📅 <b>Выберите дату для записи:</b>", parse_mode='HTML', reply_markup=markup)
    db.user_states[chat_id] = 'selecting_day'


@bot.callback_query_handler(func=lambda call: call.data.startswith('day_'))
def select_day(call):
    """Выбор даты → показ доступного времени"""
    chat_id = call.message.chat.id
    date_str = call.data.replace('day_', '')

    if db.user_states.get(chat_id) != 'selecting_day':
        bot.answer_callback_query(call.id, "Некорректный запрос")
        return

    available = db.get_available_slots(date_str)
    if not available:
        bot.answer_callback_query(call.id, "Эта дата только что стала недоступна", show_alert=True)
        start_booking(call)
        return

    db.booking_data[chat_id] = {'date': date_str}
    db.user_states[chat_id] = 'selecting_time'
    bot.answer_callback_query(call.id)

    date_display = format_date_russian(date_str)
    msg = f"⏰ <b>Доступное время на {date_display}:</b>\n\n"

    for time_slot in sorted(available):
        location = db.slot_locations.get(date_str, {}).get(time_slot, 'Адрес уточняется')
        msg += f"⏰ <b>{time_slot}</b> — 📍 {location}\n"

    msg += "\n<b>Нажмите на удобное время:</b>"

    markup = types.InlineKeyboardMarkup(row_width=3)
    time_buttons = [types.InlineKeyboardButton(time, callback_data=f'time_{time}') for time in available]
    markup.add(*time_buttons)
    markup.add(types.InlineKeyboardButton("🔙 Назад к датам", callback_data='back_to_dates'))

    bot.send_message(chat_id, msg, parse_mode='HTML', reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == 'back_to_dates')
def back_to_dates(call):
    """Возврат к выбору даты"""
    db.user_states[call.message.chat.id] = 'selecting_day'
    start_booking(call)


@bot.callback_query_handler(func=lambda call: call.data.startswith('time_'))
def select_time(call):
    """Выбор времени → подтверждение"""
    chat_id = call.message.chat.id
    time_slot = call.data.replace('time_', '')

    if db.user_states.get(chat_id) != 'selecting_time':
        bot.answer_callback_query(call.id, "Некорректный запрос")
        return

    if time_slot not in db.get_available_slots(db.booking_data[chat_id]['date']):
        bot.answer_callback_query(call.id, "Это время только что заняли!", show_alert=True)
        return

    db.booking_data[chat_id]['time'] = time_slot
    db.user_states[chat_id] = 'confirming'
    bot.answer_callback_query(call.id)

    date_str = db.booking_data[chat_id]['date']
    date_display = format_date_russian(date_str)
    university_id = db.get_user_university_id(chat_id)

    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("✅ Подтвердить запись", callback_data='confirm_booking'),
        types.InlineKeyboardButton("❌ Отменить", callback_data='cancel_booking')
    )

    bot.send_message(
        chat_id,
        f"🔍 <b>Подтвердите запись:</b>\n\n"
        f"👤 {university_id}\n"
        f"📅 {date_display}\n"
        f"⏰ {time_slot}\n\n"
        f"Нажмите «Подтвердить» для завершения:",
        parse_mode='HTML',
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data in ['confirm_booking', 'cancel_booking'])
def confirm_booking(call):
    """Подтверждение или отмена записи"""
    chat_id = call.message.chat.id

    if db.user_states.get(chat_id) != 'confirming':
        bot.answer_callback_query(call.id, "Сессия истекла, начните заново")
        return

    bot.answer_callback_query(call.id)

    if call.data == 'cancel_booking':
        db.user_states[chat_id] = 'registered'
        db.booking_data.pop(chat_id, None)
        bot.send_message(chat_id, "❌ Запись отменена. Выберите действие:")
        get_main_menu(chat_id, db.get_user_university_id(chat_id))
        return

    date_str = db.booking_data[chat_id]['date']
    time_slot = db.booking_data[chat_id]['time']

    if time_slot not in db.get_available_slots(date_str):
        bot.send_message(chat_id, "😔 Это время только что заняли! Пожалуйста, выберите другое.", parse_mode='HTML')
        db.user_states[chat_id] = 'selecting_day'
        db.booking_data.pop(chat_id, None)
        return

    # Бронируем слот
    if date_str not in db.booked_slots:
        db.booked_slots[date_str] = {}

    db.booked_slots[date_str][time_slot] = {
        'university_id': db.get_user_university_id(chat_id),
        'chat_id': chat_id,
        'username': call.from_user.username or 'нет',
        'booked_at': __import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')
    }

    db.save_schedule()
    db.user_states[chat_id] = 'registered'
    db.booking_data.pop(chat_id, None)

    date_display = format_date_russian(date_str)
    university_id = db.get_user_university_id(chat_id)
    location = db.slot_locations.get(date_str, {}).get(time_slot, 'Адрес уточняется')

    bot.send_message(
        chat_id,
        f"✅ <b>Запись успешно оформлена!</b>\n"
        f"👤 {university_id}\n"
        f"📅 {date_display}\n"
        f"⏰ {time_slot}\n"
        f"📍 <b>Адрес:</b> {location}\n"
        f"📞 При опоздании более чем на 15 минут запись аннулируется.\n"
        f"Для отмены записи используйте кнопку «Отмена записи» в главном меню.",
        parse_mode='HTML'
    )
    get_main_menu(chat_id, university_id)


@bot.callback_query_handler(func=lambda call: call.data == 'timetable')
def show_timetable(call):
    """Показ доступного расписания"""
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)

    # Принудительно перечитываем данные
    try:
        with open('schedule.json', 'r', encoding='utf-8') as f:
            import json
            data = json.load(f)
            db.admin_slots.update(data.get('admin_slots', {}))
            db.booked_slots.update(data.get('booked_slots', {}))
    except FileNotFoundError:
        pass

    visible_dates = get_user_visible_dates()
    has_any_slots = False
    msg = "📅 <b>Доступное время для записи:</b>\n\n"

    from collections import defaultdict
    slots_by_week = defaultdict(list)

    for date_str in visible_dates:
        available = db.get_available_slots(date_str)
        if available:
            has_any_slots = True
            date_display = format_date_russian(date_str)
            time_list = ", ".join(f"<b>{t}</b>" for t in available)
            date_obj = __import__('datetime').datetime.strptime(date_str, '%Y-%m-%d').date()
            week_num = date_obj.isocalendar()[1]
            slots_by_week[week_num].append(f"🗓️ {date_display}:\n{time_list}")

    for week_num, slots in sorted(slots_by_week.items()):
        week_label = f"Неделя {week_num}: " if len(slots_by_week) > 1 else ""
        if week_label:
            msg += f"<b>{week_label}</b>\n"
        msg += "\n".join(slots) + "\n\n"

    if not has_any_slots:
        msg = (
            "😔 <b>На текущую неделю нет доступных слотов для записи.</b>\n\n"
            "Возможные причины:\n"
            "• Администратор ещё не добавил расписание\n"
            "• Все места уже заняты\n\n"
            "Попробуйте проверить позже или свяжитесь с администратором."
        )

    msg += "\n💡 Для записи нажмите кнопку «Запись на консультацию» в главном меню."

    bot.send_message(chat_id, msg, parse_mode='HTML', reply_markup=get_refresh_button())


@bot.callback_query_handler(func=lambda call: call.data == 'refresh_timetable')
def refresh_timetable(call):
    """Обновление расписания"""
    bot.answer_callback_query(call.id, "Расписание обновлено ✅")
    show_timetable(call)


@bot.callback_query_handler(func=lambda call: call.data == 'cansel')
def cancel_booking_flow(call):
    """Простая отмена записи"""
    bot.answer_callback_query(call.id)
    bot.send_message(
        call.message.chat.id,
        "❌ <b>Отмена записи</b>\n\n"
        "Напишите номер записи или дату, которую нужно отменить.\n"
        "Или обратитесь к администратору.",
        parse_mode='HTML'
    )
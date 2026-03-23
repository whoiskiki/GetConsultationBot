import json
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)


class Database:
    """Управление данными: пользователи, расписание, записи"""

    def __init__(self):
        self.admin_slots = {}  # {'YYYY-MM-DD': ['HH:MM', ...]}
        self.booked_slots = {}  # {'YYYY-MM-DD': {'HH:MM': {user_info}}}
        self.slot_locations = {}  # {'YYYY-MM-DD': {'HH:MM': 'адрес'}}
        self.registered_users = {}  # {chat_id: {university_id, registered_at}}
        self.user_states = {}  # {chat_id: state}
        self.booking_data = {}  # {chat_id: {date, time}}

        self.load_data()

    def load_data(self):
        """Загрузка данных из файлов при старте"""
        # Загрузка расписания
        try:
            with open('schedule.json', 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.admin_slots = data.get('admin_slots', {})
                self.booked_slots = data.get('booked_slots', {})
                self.slot_locations = data.get('slot_locations', {})
            logging.info("✅ Расписание загружено из schedule.json")
        except FileNotFoundError:
            logging.info("📄 schedule.json не найден")

        # Загрузка пользователей
        try:
            with open('users.json', 'r', encoding='utf-8') as f:
                self.registered_users = json.load(f)
            logging.info(f"✅ Загружено {len(self.registered_users)} пользователей")
        except FileNotFoundError:
            logging.info("📄 users.json не найден")

    def save_schedule(self):
        """Сохранение расписания в файл"""
        with open('schedule.json', 'w', encoding='utf-8') as f:
            json.dump({
                'admin_slots': self.admin_slots,
                'booked_slots': self.booked_slots,
                'slot_locations': self.slot_locations
            }, f, ensure_ascii=False, indent=2)

    def save_users(self):
        """Сохранение пользователей в файл"""
        with open('users.json', 'w', encoding='utf-8') as f:
            json.dump(self.registered_users, f, ensure_ascii=False, indent=2)

    def get_available_slots(self, date_str):
        """Возвращает свободные слоты для даты"""
        admin_defined = self.admin_slots.get(date_str, [])
        booked_dict = self.booked_slots.get(date_str, {})
        return [s for s in admin_defined if s not in booked_dict]

    def add_user(self, chat_id, university_id):
        """Добавление нового пользователя"""
        self.registered_users[str(chat_id)] = {
            'university_id': university_id,
            'registered_at': datetime.now().strftime('%Y-%m-%d %H:%M')
        }
        self.save_users()

    def is_user_registered(self, chat_id):
        """Проверка, зарегистрирован ли пользователь"""
        return str(chat_id) in self.registered_users

    def get_user_university_id(self, chat_id):
        """Получение университетского ID пользователя"""
        return self.registered_users.get(str(chat_id), {}).get('university_id', '')


# Глобальный экземпляр базы данных
db = Database()
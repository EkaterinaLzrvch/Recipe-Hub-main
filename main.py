# import os
# import telebot
# from telebot import types
# import sqlite3
# from io import BytesIO
# from PIL import Image
# import time
# import logging

# # Настройка логирования
# logging.basicConfig(
#     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
#     level=logging.INFO
# )

# # Получение токена
# BOT_TOKEN = os.environ.get('BOT_TOKEN')
# if not BOT_TOKEN:
#     logging.error("❌ BOT_TOKEN не установлен!")
#     logging.error("💡 Установите в настройках Amvera: BOT_TOKEN=ваш_токен")
#     exit(1)

# logging.info("✅ Бот запускается на Amvera Cloud...")
# bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

import os
import telebot
from telebot import types
import sqlite3
from io import BytesIO
from PIL import Image
import time
import logging

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Получение токена
BOT_TOKEN = os.environ.get('BOT_TOKEN')
if not BOT_TOKEN:
    logging.error("❌ BOT_TOKEN не установлен!")
    logging.error("💡 Установите в настройках Amvera: BOT_TOKEN=ваш_токен")
    exit(1)

logging.info("✅ Бот запускается на Amvera Cloud...")
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

current_view_state = {}
current_item = {}
ITEMS_PER_PAGE = 10

# - Создать таблицы в БД
def create_menu_categories_table(): 
    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()     
    cur.execute('''
        CREATE TABLE IF NOT EXISTS menu_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            name TEXT NOT NULL CHECK(LENGTH(name) <= 50)
        )
    ''')
    cur.execute('SELECT COUNT(*) FROM menu_categories')
    if cur.fetchone()[0] == 0:
        default_categories = [
            '🍳 Завтраки', 
            '🍲 Первые блюда', 
            '🍖 Основные блюда', 
            '🥗 Салаты', 
            '🍰 Десерты', 
            '🥤 Напитки'
        ]
        for category in default_categories:
            cur.execute('INSERT INTO menu_categories (name) VALUES (?)', (category,))
    
    conn.commit()
    cur.close()
    conn.close()
     
def create_menu_items_table():      
      conn = sqlite3.connect('data/bot_db.sql')
      cur = conn.cursor()
      cur.execute('''
        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            name TEXT NOT NULL CHECK(LENGTH(name) <= 100), 
            category_id INTEGER NOT NULL, 
            photo TEXT, 
            FOREIGN KEY (category_id) REFERENCES menu_categories (id)
        )
    ''')
      conn.commit()
      cur.close()
      conn.close()

def create_all_tables(): 
    create_menu_categories_table()
    create_menu_items_table()

@bot.message_handler(commands=['start', 'hello'])
def start(message):
    create_all_tables()
    markup = types.ReplyKeyboardMarkup()
    btn1 = types.KeyboardButton('Посмотреть блюда')
    markup.row(btn1)
    btn2 = types.KeyboardButton('Добавить блюдо')
    btn3 = types.KeyboardButton('Редактировать блюдо')
    markup.row(btn2, btn3)
    btn4 = types.KeyboardButton('Удалить блюдо')
    btn5 = types.KeyboardButton('Дополнительно')
    markup.row(btn4, btn5)
    bot.send_message(message.chat.id, "Выберите действие:", reply_markup=markup)

# 2 - Добавить блюда: 
@bot.message_handler(func=lambda message:message.text == "Добавить блюдо")
def add_dishes(message): 
    bot.send_message(message.chat.id, 'Введите название блюда')
    bot.register_next_step_handler(message, get_item_name)

    # 2.1. - Добавить название
def get_item_name(message): 
    global current_item
    current_item['name'] = message.text.strip().capitalize()
    bot.send_message(message.chat.id, 'Выберите категорию блюда:')
    get_item_category(message)

    # 2.2. - Выбрать категорию 
def get_item_category(message): 
    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute('SELECT id, name FROM menu_categories')
    categories_list = cur.fetchall()
        
    if not categories_list: 
        bot.send_message(message.chat.id, 'Нет доступных категорий')
        return
        
    buttons = types.InlineKeyboardMarkup()

    for category_id, category_name in categories_list:
        buttons.add(types.InlineKeyboardButton(
        text=category_name,
        callback_data=f'add_category_{category_id}' 
    ))
        
    cur.close()
    conn.close()

    bot.send_message(message.chat.id, "Выберите категорию:", reply_markup=buttons)

@bot.callback_query_handler(func=lambda call: call.data.startswith('add_category_'))
def handle_add_category_selection(call):
    category_id = int(call.data.split('_')[2])
    current_item['category_id'] = category_id

    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute('SELECT name FROM menu_categories WHERE id = ?', (category_id,))
    category_name = cur.fetchone()[0]
    cur.close()
    conn.close()

    bot.delete_message(call.message.chat.id, call.message.message_id)
    bot.send_message(call.message.chat.id, f'✅ Выбрана категория: {category_name}\nТеперь отправьте фото блюда:')
    bot.register_next_step_handler(call.message, get_item_photo)    

    # 2.3. - Добавить фото
def get_item_photo(message): 
        if message.content_type != 'photo':
            bot.send_message(message.chat.id, 'Пожалуйста, отправьте фото. Попробуйте снова.')
            bot.register_next_step_handler(message, get_item_photo)
            return

        try:
            file_id = message.photo[-1].file_id
            current_item['photo'] = file_id
            conn = sqlite3.connect('data/bot_db.sql')
            cur = conn.cursor()  
            cur.execute('INSERT INTO menu_items (name, category_id, photo) VALUES (?, ?, ?)', (current_item['name'], current_item['category_id'], current_item['photo']))
            
            conn.commit()
            cur.close()
            conn.close()

            bot.send_photo(message.chat.id, file_id, caption=f'✅ Блюдо "{current_item["name"]}" успешно добавлено!')
        
        except Exception as e:
            bot.send_message(message.chat.id, f'Произошла ошибка: {e}. Попробуйте снова.')

# 3 - Посмотреть блюда:
@bot.message_handler(func=lambda message: message.text == 'Посмотреть блюда')
def show_categories_for_view(message):
    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute('SELECT id, name FROM menu_categories')
    categories_list = cur.fetchall()
    
    if not categories_list: 
        bot.send_message(message.chat.id, 'Нет доступных категорий')
        return
    
    buttons = types.InlineKeyboardMarkup()

    for category_id, category_name in categories_list:
        buttons.add(types.InlineKeyboardButton(
            text=category_name,
            callback_data=f'view_category_{category_id}'
        ))
    
    buttons.add(types.InlineKeyboardButton(text="👁️ Все категории", callback_data="view_category_all"))
        
    cur.close()
    conn.close()

    bot.send_message(message.chat.id, "Выберите категорию для просмотра:", reply_markup=buttons)

@bot.callback_query_handler(func=lambda call: call.data.startswith('view_category_'))
def handle_view_category_selection(call):
    category_data = call.data.split('_')[2]
    
    if category_data == 'all':
        category_id = 'all'
        category_name = 'Все категории'
    else:
        category_id = int(category_data)
        conn = sqlite3.connect('data/bot_db.sql')
        cur = conn.cursor()
        cur.execute('SELECT name FROM menu_categories WHERE id = ?', (category_id,))
        category_name = cur.fetchone()[0]
        cur.close()
        conn.close()
    
    current_view_state[call.message.chat.id] = {'category_id': category_id, 'page': 1}
    bot.delete_message(call.message.chat.id, call.message.message_id)
    view_dishes_by_category(call.message, category_id, 1, category_name)

def get_item_photo(message): 
    if message.content_type != 'photo':
        bot.send_message(message.chat.id, 'Пожалуйста, отправьте фото. Попробуйте снова.')
        bot.register_next_step_handler(message, get_item_photo)
        return

    try:
        file_id = message.photo[-1].file_id
        current_item['photo'] = file_id
        conn = sqlite3.connect('data/bot_db.sql')
        cur = conn.cursor()  
        cur.execute('INSERT INTO menu_items (name, category_id, photo) VALUES (?, ?, ?)', 
                   (current_item['name'], current_item['category_id'], current_item['photo']))
        
        conn.commit()
        cur.close()
        conn.close()

        bot.send_photo(message.chat.id, file_id, caption=f'✅ Блюдо "{current_item["name"]}" успешно добавлено!')
        current_item.clear()
    
    except Exception as e:
        bot.send_message(message.chat.id, f'Произошла ошибка: {e}. Попробуйте снова.')

def resize_photo(file_id, target_size=(600, 400)):
    """
    Функция для изменения размера фото до стандартного размера
    """
    try:
        # Получаем информацию о файле
        file_info = bot.get_file(file_id)
        file_content = bot.download_file(file_info.file_path)
        
        # Открываем изображение
        image = Image.open(BytesIO(file_content))
        
        # Изменяем размер с сохранением пропорций
        image.thumbnail(target_size, Image.Resampling.LANCZOS)
        
        # Создаем новое изображение с белым фоном
        new_image = Image.new('RGB', target_size, (255, 255, 255))
        
        # Вставляем измененное изображение по центру
        x_offset = (target_size[0] - image.width) // 2
        y_offset = (target_size[1] - image.height) // 2
        new_image.paste(image, (x_offset, y_offset))
        
        # Сохраняем в буфер
        buffer = BytesIO()
        new_image.save(buffer, format='JPEG', quality=85)
        buffer.seek(0)
        
        return buffer
        
    except Exception as e:
        print(f"Ошибка при изменении размера фото: {e}")
        return None

def view_dishes_by_category(message, category_id, page=1, category_name="", previous_message=None):
    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    
    # Получаем общее количество блюд в категории
    if category_id == 'all':
        cur.execute('SELECT COUNT(*) FROM menu_items')
        total_count = cur.fetchone()[0]
    else:
        cur.execute('SELECT COUNT(*) FROM menu_items WHERE category_id = ?', (category_id,))
        total_count = cur.fetchone()[0]
    
    if not total_count:
        bot.send_message(message.chat.id, "В этой категории нет блюд.")
        cur.close()
        conn.close()
        return
    
    pages_count = total_count
    page = int(page)
    
    # Получаем данные для текущей страницы (одно блюдо)
    if category_id == 'all':
        cur.execute('''
            SELECT mi.id, mi.name, mi.photo, mc.name 
            FROM menu_items mi 
            JOIN menu_categories mc ON mi.category_id = mc.id 
            ORDER BY mi.id
            LIMIT 1 OFFSET ?
        ''', (page-1,))
    else:
        cur.execute('''
            SELECT mi.id, mi.name, mi.photo, mc.name 
            FROM menu_items mi 
            JOIN menu_categories mc ON mi.category_id = mc.id 
            WHERE mi.category_id = ? 
            ORDER BY mi.id
            LIMIT 1 OFFSET ?
        ''', (category_id, page-1))
    
    item = cur.fetchone()
    
    if not item:
        bot.send_message(message.chat.id, "Блюдо не найдено.")
        cur.close()
        conn.close()
        return
    
    item_id, item_name, photo_id, item_category_name = item
    
    # Копки пагинации
    left = page - 1 if page != 1 else pages_count
    right = page + 1 if page != pages_count else 1
    
    buttons = types.InlineKeyboardMarkup()
    left_button = types.InlineKeyboardButton("←", callback_data=f'page_{category_id}_{left}')
    page_button = types.InlineKeyboardButton(f"{str(page)}/{str(pages_count)}", callback_data='_')
    right_button = types.InlineKeyboardButton("→", callback_data=f'page_{category_id}_{right}')
    edit_button = types.InlineKeyboardButton(" Редактировать блюдо", callback_data=f"edit_item_{item_id}")
    back_button = types.InlineKeyboardButton("Назад", callback_data="back_to_categories")
    
    buttons.add(left_button, page_button, right_button)
    buttons.add(edit_button)
    buttons.add(back_button)
    
    # Изменяем размер фото до стандартного
    resized_photo = resize_photo(photo_id)
    
    # Отправляем блюдо с пагинацией
    msg = f"🍽️ <b>Блюда в категории: {category_name}</b>\n\n"
    msg += f"<b>{item_name}</b>\n📁 Категория: {item_category_name}\n\n"
    msg += f"📊 Всего блюд: {total_count}"
    
    if resized_photo:
        # Отправляем измененное фото
        bot.send_photo(message.chat.id, resized_photo, caption=msg, reply_markup=buttons)
    else:
        # Если не удалось изменить размер, отправляем оригинальное фото
        bot.send_photo(message.chat.id, photo_id, caption=msg, reply_markup=buttons)
    
    cur.close()
    conn.close()
    
    # Удаляем предыдущее сообщение если оно есть
    try: 
        bot.delete_message(message.chat.id, previous_message.message_id)
    except: 
        pass

@bot.callback_query_handler(func=lambda call: call.data.startswith('page_'))
def handle_page_change(call):
    data = call.data.split('_')
    category_id = data[1] if data[1] != 'all' else 'all'
    page = int(data[2])
    
    # Получаем название категории
    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    if category_id == 'all':
        category_name = 'Все категории'
    else:
        cur.execute('SELECT name FROM menu_categories WHERE id = ?', (category_id,))
        category_name = cur.fetchone()[0]
    cur.close()
    conn.close()
    
    view_dishes_by_category(call.message, category_id, page, category_name, call.message)

@bot.callback_query_handler(func=lambda call: call.data == "back_to_categories")
def handle_back_to_categories(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    show_categories_for_view(call.message)

@bot.callback_query_handler(func=lambda call: call.data == "None")
def handle_back(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    start(call.message)

# РЕДАКТИРОВАНИЕ БЛЮДА:
# Найти карточку, нажать редактировать 
# Отобразить кнопки(действия)

@bot.callback_query_handler(func=lambda call: call.data.startswith('edit_item_'))
def handle_edit_item(call): 
    # bot.delete_message(call.message.chat.id, call.message.message_id) 

    item_id = int(call.data.split('_')[2])

    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute('''
        SELECT mi.id, mi.name, mi.photo, mi.category_id, mc.name
        FROM menu_items mi
        JOIN menu_categories mc ON mi.category_id = mc.id
        WHERE mi.id = ?
        
    ''', (item_id,))
    item = cur.fetchone()
    cur.close()
    conn.close()

    if not item:
        bot.answer_callback_query(call.id, "Блюдо не найдено!")
        return
    
    item_id, item_name, photo_id, category_id, category_name = item

    global current_item
    current_item = {
        'id': item_id,
        'name': item_name,
        'photo': photo_id,
        'category_id': category_id
    }

    msg = f"✏️ <b>Редактирование блюда:</b>\n\n"
    msg += f"<b>{item_name}</b>\n"
    msg += f"📁 Категория: {category_name}\n"
    msg += f"🆔 ID: {item_id}"

    buttons = types.InlineKeyboardMarkup()
    edit_item_name_btn = types.InlineKeyboardButton('Изменить название', callback_data=f'edit_name_{item_id}')
    edit_item_category_btn = types.InlineKeyboardButton('Изменить категорию', callback_data=f'edit_category_{item_id}')
    edit_item_photo_btn = types.InlineKeyboardButton('Изменить фото', callback_data=f'edit_photo_{item_id}')
    delete_item_btn = types.InlineKeyboardButton('Удалить блюдо', callback_data=f'delete_item_{item_id}')
    back_btn = types.InlineKeyboardButton('Назад', callback_data='back_to_edit_menu')

    buttons.add(edit_item_name_btn)
    buttons.add(edit_item_photo_btn)
    buttons.add(edit_item_category_btn)
    buttons.add(delete_item_btn)
    buttons.add(back_btn)

    bot.send_photo(call.message.chat.id, photo_id, caption=msg, reply_markup=buttons)
    bot.delete_message(call.message.chat.id, call.message.message_id)

# Delete

@bot.callback_query_handler(func=lambda call: call.data.startswith('delete_item_'))
def delete_item(call): 
    item_id = int(call.data.split('_')[2])
    bot.delete_message(call.message.chat.id, call.message.message_id)

    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute('''SELECT name FROM menu_items WHERE id = ?''', (item_id,))
    item_name = cur.fetchone()[0]

    buttons = types.InlineKeyboardMarkup()

    delete_btn = types.InlineKeyboardButton('Удалить блюдо', callback_data=f'confirm_delete_item_{item_id}')
    cancel_btn = types.InlineKeyboardButton('Отмена', callback_data=f'cancel_delete_{item_id}')

    buttons.add(delete_btn)
    buttons.add(cancel_btn)
    
    bot.send_message(call.message.chat.id, f'Вы уверены, что хотите удалить блюдо {item_name}?', reply_markup=buttons )

@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_delete_item_'))
def handle_delete_item(call): 
    item_id = int(call.data.split('_')[3])

    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()

    cur.execute('''SELECT name FROM menu_items WHERE id = ?''', (item_id,))
    item_name = cur.fetchone()[0]
    
    cur.execute('''DELETE FROM menu_items WHERE id = ?''', (item_id,))
    conn.commit()
    conn.close()

    bot.delete_message(call.message.chat.id, call.message.message_id)
    bot.send_message(call.message.chat.id, f'✅ Блюдо "{item_name}" успешно удалено из меню!')

@bot.callback_query_handler(func=lambda call: call.data.startswith('cancel_delete_'))
def handle_cancel_delete(call):
    item_id = int(call.data.split('_')[2])
    
    # Удаляем сообщение с подтверждением удаления
    bot.delete_message(call.message.chat.id, call.message.message_id)
    
    # Просто вызываем функцию редактирования напрямую
    show_edit_menu_for_item(call.message, item_id)

# Вспомогательная функция для показа меню редактирования
def show_edit_menu_for_item(message, item_id):
    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute('''
        SELECT mi.id, mi.name, mi.photo, mi.category_id, mc.name
        FROM menu_items mi
        JOIN menu_categories mc ON mi.category_id = mc.id
        WHERE mi.id = ?
    ''', (item_id,))
    item = cur.fetchone()
    cur.close()
    conn.close()

    if not item:
        bot.send_message(message.chat.id, "❌ Блюдо не найдено!")
        return
    
    item_id, item_name, photo_id, category_id, category_name = item

    global current_item
    current_item = {
        'id': item_id,
        'name': item_name,
        'photo': photo_id,
        'category_id': category_id
    }

    msg = f"✏️ <b>Редактирование блюда:</b>\n\n"
    msg += f"<b>{item_name}</b>\n"
    msg += f"📁 Категория: {category_name}\n"
    msg += f"🆔 ID: {item_id}"

    buttons = types.InlineKeyboardMarkup()
    edit_item_name_btn = types.InlineKeyboardButton('Изменить название', callback_data=f'edit_name_{item_id}')
    edit_item_category_btn = types.InlineKeyboardButton('Изменить категорию', callback_data=f'edit_category_{item_id}')
    edit_item_photo_btn = types.InlineKeyboardButton('Изменить фото', callback_data=f'edit_photo_{item_id}')
    delete_item_btn = types.InlineKeyboardButton('Удалить блюдо', callback_data=f'delete_item_{item_id}')
    back_btn = types.InlineKeyboardButton('⬅️ Назад', callback_data='back_to_categories')

    buttons.add(edit_item_name_btn)
    buttons.add(edit_item_photo_btn)
    buttons.add(edit_item_category_btn)
    buttons.add(delete_item_btn)
    buttons.add(back_btn)

    bot.send_photo(message.chat.id, photo_id, caption=msg, reply_markup=buttons)

@bot.callback_query_handler(func=lambda call: call.data.startswith('edit_name_'))

def edit_item_name(call):
    item_id = int(call.data.split('_')[2])

    bot.delete_message(call.message.chat.id, call.message.message_id)
    bot.send_message(call.message.chat.id, "✏️ Введите новое название для блюда:")

    bot.register_next_step_handler(call.message, get_new_item_name, item_id)

def get_new_item_name(message, item_id): 
    new_name = message.text.strip().capitalize()

    if not new_name:
        bot.send_message(message.chat.id, "❌ Название не может быть пустым. Попробуйте снова:")
        bot.register_next_step_handler(message, get_new_item_name, item_id)
        return
    
    if len(new_name) > 100:
        bot.send_message(message.chat.id, "❌ Название слишком длинное (максимум 100 символов). Попробуйте снова:")
        bot.register_next_step_handler(message, get_new_item_name, item_id)
        return
    
    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute('UPDATE menu_items SET name = ? WHERE id = ?', (new_name, item_id))
    conn.commit()

    cur.execute('''
            SELECT mi.name, mi.photo, mc.name 
            FROM menu_items mi
            JOIN menu_categories mc ON mi.category_id = mc.id
            WHERE mi.id = ?
        ''', (item_id,))
        
    item = cur.fetchone()
    cur.close()
    conn.close()

    if item:
        item_name, photo_id, category_name = item
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_photo(message.chat.id, photo_id, 
            caption=f"✅ Название успешно изменено!\n\n<b>{new_name}</b>\n📁 Категория: {category_name}")
    else:
        bot.send_message(message.chat.id, f"✅ Название изменено на: {new_name}")

@bot.callback_query_handler(func=lambda call: call.data == 'back_to_edit_menu')
def handle_back_to_edit_menu(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    # Переделать, т.к. старт еще создает таблицы
    start(call.message)

@bot.callback_query_handler(func=lambda call: call.data.startswith('edit_photo_'))
def edit_item_photo(call):
    item_id = int(call.data.split('_')[2])

    bot.delete_message(call.message.chat.id, call.message.message_id)
    bot.send_message(call.message.chat.id, "📷 Загрузите новое изображение:")

    bot.register_next_step_handler(call.message, get_new_item_photo, item_id)

def get_new_item_photo(message, item_id): 

        if message.content_type != 'photo':
            bot.send_message(message.chat.id, 'Пожалуйста, отправьте фото. Попробуйте снова.')
            bot.register_next_step_handler(message, get_item_photo)
            return

        try:
            file_id = message.photo[-1].file_id
            # current_item['photo'] = file_id
            conn = sqlite3.connect('data/bot_db.sql')
            cur = conn.cursor()  
            cur.execute("UPDATE menu_items SET photo = ? WHERE id = ?", (file_id, item_id) )
            conn.commit()
            cur.close()
            conn.close()

            bot.send_photo(message.chat.id, file_id, caption=f'✅ Фото успешно изменено!')
        
        except Exception as e:
            bot.send_message(message.chat.id, f'Произошла ошибка: {e}. Попробуйте снова.')
        


@bot.callback_query_handler(func=lambda call: call.data.startswith('edit_category_'))
def edit_item_category(call):
    item_id = int(call.data.split('_')[2])
    bot.delete_message(call.message.chat.id, call.message.message_id)

    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute('SELECT id, name FROM menu_categories')
    categories_list = cur.fetchall()
        
    buttons = types.InlineKeyboardMarkup()

    for category_id, category_name in categories_list:
        buttons.add(types.InlineKeyboardButton(
        text=category_name,
        callback_data=f'set_new_category_{item_id}_{category_id}' 
    ))
        
    cur.close()
    conn.close()

    bot.send_message(call.message.chat.id, "📋Выберите новую категорию:", reply_markup=buttons)

@bot.callback_query_handler(func=lambda call: call.data.startswith('set_new_category_'))
def handle_set_new_category(call):
    data = call.data.split('_')
    item_id = int(data[3])
    category_id = int(data[4])
    current_item['category_id'] = category_id

    conn = sqlite3.connect('data/bot_db.sql')
    cur = conn.cursor()
    cur.execute("UPDATE menu_items SET category_id = ? WHERE id = ?", (category_id, item_id))
    conn.commit()

    cur.execute('SELECT name FROM menu_categories WHERE id = ?', (category_id,))
    category_name = cur.fetchone()[0]


    cur.close()
    conn.close()

    # bot.delete_message(call.message.chat.id, call.message.message_id)
    bot.send_message(call.message.chat.id, f'✅ Категория успешно изменена на {category_name}')
    start(call.message)

def main():
    logging.info("🚀 Telegram Bot starting on Amvera...")
    while True:
        try:
            bot.polling(none_stop=True, interval=0, timeout=60)
        except Exception as e:
            logging.error(f"❌ Ошибка: {e}")
            logging.info("🔄 Перезапуск через 15 секунд...")
            time.sleep(15)

if __name__ == "__main__":
    main()

# if __name__ == "__main__":
#     bot.remove_webhook()
#     bot.polling(none_stop=True)

# if __name__ == "__main__":
#     while True:
#         try:
#             print("🤖 Бот запускается...")
#             bot.polling(none_stop=True, interval=0)
#         except Exception as e:
#             print(f"❌ Ошибка: {e}")
#             print("🔄 Перезапуск через 15 секунд...")
#             time.sleep(15)


# Оформить тексты со смайликами 
# Добавить обработку ошибок 
# Добавить редактирование блюд 
# Добавить удаление блюд
# Добавить отправку благодарности

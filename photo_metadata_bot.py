import os
import tempfile
import struct
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = os.environ.get("8628148112:AAGDNZCSvSDnYaKmApvbtAGNFnNPYHP0TOE")

# Словарь для расшифровки EXIF тегов (основные)
EXIF_TAGS = {
    0x010F: "📷 Производитель",
    0x0110: "🔧 Модель",
    0x0112: "🔄 Ориентация",
    0x011A: "📏 X-разрешение",
    0x011B: "📐 Y-разрешение",
    0x0128: "🎨 Цветовое пространство",
    0x0131: "🖨️ Софт",
    0x0132: "📅 Дата съёмки",
    0x013E: "🎨 Белый баланс",
    0x0213: "⚡ YCbCr позиционирование",
    0x829A: "⏱️ Выдержка (сек)",
    0x829D: "🔆 F-число",
    0x8822: "🔭 Фокусное расстояние",
    0x8827: "🔦 ISO",
    0x9000: "🕐 Дата-время оригинал",
    0x9003: "📅 Дата-время цифровиз.",
    0x9101: "🔮 Компоненты",
    0x9201: "🔴 Экспокоррекция",
    0x9202: "🎯 Максимальная диафрагма",
    0x9204: "📍 Flash",
    0x9205: "⚡ Фокусное расстояние (35мм)",
    0x9206: "🎬 Тип сцены",
    0x9207: "🔬 Режим фокуса",
    0x9208: "🧲 Синхронизация вспышки",
    0x927C: "✏️ Комментарий",
    0x9286: "🎨 Пользовательский комментарий",
    0xA000: "🎬 Тип сенсора",
    0xA001: "📏 Размер сенсора",
    0xA002: "📐 Размер сенсора (пикс)",
    0xA003: "📏 Размер сенсора (пикс)",
    0xA20E: "🧬 Неподвижное изображение",
    0xA20F: "🎪 Сжатие",
    0xA210: "🔮 Цветовая гамма",
    0xA401: "📸 Режим съёмки",
    0xA402: "🔍 Расстояние до объекта",
    0xA403: "🎯 Режим экспозиции",
    0xA406: "⚠️ Предупреждение",
    0xA420: "🧿 Тип изображения",
    0xA430: "📌 Индекс камеры",
    0xA431: "🆔 Серийный номер",
    0xA432: "🔭 Фокусное расстояние",
    0xA433: "🎨 Цветовая матрица",
    0xA434: "📝 Название изображения",
    0xA435: "🆔 Уникальный ID",
    0x8825: "🌍 GPS-данные"
}

GPS_TAGS = {
    0x0000: "🌐 Версия GPS",
    0x0001: "🌍 Широта (градусы)",
    0x0002: "🌏 Долгота (градусы)",
    0x0003: "📏 Высота",
    0x0004: "⏱️ Время (UTC)",
    0x0005: "🎯 Статус",
    0x0006: "📡 Метод измерения",
    0x0007: "✨ Точность",
    0x0012: "🧭 Направление",
    0x001D: "⚡ Скорость",
    0x001F: "🕐 Дата GPS",
}

def orientation_to_string(orientation):
    orientations = {
        1: "🔼 Нормальная",
        2: "🔁 Зеркальная по горизонтали",
        3: "🔃 Повёрнуто на 180°",
        4: "🔀 Зеркальная по вертикали",
        5: "🔄 Зеркальная по горизонтали + поворот на 90°",
        6: "↪️ Повёрнуто на 90°",
        7: "🔄 Зеркальная по горизонтали + поворот на -90°",
        8: "↩️ Повёрнуто на -90°"
    }
    return orientations.get(orientation, f"{orientation} (неизвестно)")

def read_exif_data(filepath):
    """Извлекает EXIF данные из JPEG файла"""
    exif_data = {}
    
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
        
        # Ищем начало EXIF
        exif_start = data.find(b'Exif\x00\x00')
        if exif_start == -1:
            return exif_data
        
        # Пропускаем заголовок Exif (6 байт)
        pos = exif_start + 6
        if pos + 4 > len(data):
            return exif_data
        
        # Проверяем порядок байтов
        byte_order = data[pos:pos+2]
        if byte_order == b'II':
            endian = '<'
        elif byte_order == b'MM':
            endian = '>'
        else:
            return exif_data
        
        # Парсим TIF заголовок
        pos += 2
        if pos + 2 > len(data):
            return exif_data
        
        # Адрес первого IFD
        first_ifd_offset = struct.unpack(endian + 'I', data[pos:pos+4])[0]
        pos = exif_start + first_ifd_offset
        
        # Количество записей в IFD
        if pos + 2 > len(data):
            return exif_data
        
        num_entries = struct.unpack(endian + 'H', data[pos:pos+2])[0]
        pos += 2
        
        for _ in range(num_entries):
            if pos + 12 > len(data):
                break
            
            # Читаем тег
            tag = struct.unpack(endian + 'H', data[pos:pos+2])[0]
            pos += 2
            
            # Тип данных
            data_type = struct.unpack(endian + 'H', data[pos:pos+2])[0]
            pos += 2
            
            # Количество компонентов
            count = struct.unpack(endian + 'I', data[pos:pos+4])[0]
            pos += 4
            
            # Значение
            value_offset = struct.unpack(endian + 'I', data[pos:pos+4])[0]
            pos += 4
            
            # Читаем значение в зависимости от типа
            if data_type == 2:  # ASCII строка
                if value_offset + count > len(data):
                    value = "Не удалось прочитать"
                else:
                    value = data[value_offset:value_offset+count].decode('ascii', errors='ignore').strip('\x00')
            elif data_type == 3:  # SHORT (2 байта)
                if count == 1:
                    value = value_offset
                else:
                    value = "Множественное значение"
            elif data_type == 4:  # LONG (4 байта)
                value = value_offset
            elif data_type == 5:  # RATIONAL (дробь)
                if value_offset + 8 > len(data):
                    value = "Не удалось прочитать"
                else:
                    num = struct.unpack(endian + 'I', data[value_offset:value_offset+4])[0]
                    den = struct.unpack(endian + 'I', data[value_offset+4:value_offset+8])[0]
                    value = num / den if den != 0 else 0
            else:
                value = f"Тип {data_type}"
            
            exif_data[tag] = value
        
        # Ищем GPS IFD (тег 0x8825)
        if 0x8825 in exif_data:
            gps_offset = exif_data[0x8825]
            if isinstance(gps_offset, int):
                gps_data = {}
                pos = exif_start + gps_offset
                
                if pos + 2 <= len(data):
                    gps_num = struct.unpack(endian + 'H', data[pos:pos+2])[0]
                    pos += 2
                    
                    for _ in range(gps_num):
                        if pos + 12 > len(data):
                            break
                        
                        gps_tag = struct.unpack(endian + 'H', data[pos:pos+2])[0]
                        pos += 2
                        gps_type = struct.unpack(endian + 'H', data[pos:pos+2])[0]
                        pos += 2
                        gps_count = struct.unpack(endian + 'I', data[pos:pos+4])[0]
                        pos += 4
                        gps_value = struct.unpack(endian + 'I', data[pos:pos+4])[0]
                        pos += 4
                        
                        if gps_type == 5 and gps_count == 3:  # Координаты
                            coord_values = []
                            for i in range(3):
                                offset = exif_start + gps_value + (i * 8)
                                if offset + 8 <= len(data):
                                    num = struct.unpack(endian + 'I', data[offset:offset+4])[0]
                                    den = struct.unpack(endian + 'I', data[offset+4:offset+8])[0]
                                    coord_values.append(num / den if den != 0 else 0)
                            gps_data[gps_tag] = coord_values
                        else:
                            gps_data[gps_tag] = gps_value
                    
                    exif_data['GPS'] = gps_data
        
    except Exception as e:
        pass
    
    return exif_data

def format_coordinate(coord_values, ref):
    """Форматирует GPS координаты"""
    if not coord_values or len(coord_values) < 3:
        return "❌ Не определены"
    
    degrees = coord_values[0]
    minutes = coord_values[1]
    seconds = coord_values[2]
    
    result = f"{int(degrees)}° {int(minutes)}′ {seconds:.2f}″"
    if ref in ['N', 'E', 'S', 'W']:
        result += f" {ref}"
    
    return result

async def start(update: Update, context):
    user = update.effective_user
    await update.message.reply_text(
        f"🔍 *Анализатор метаданных изображений*\n\n"
        f"📸 Отправьте мне JPEG фото, и я извлеку:\n"
        f"• Все доступные EXIF данные\n"
        f"• Информацию о камере\n"
        f"• GPS координаты (если есть)\n"
        f"• Технические параметры съёмки\n\n"
        f"⚡ *Совет:* Отправляйте фото как *файл*, чтобы сохранить метаданные!\n"
        f"💡 Telegram может вырезать EXIF при отправке как обычное фото.",
        parse_mode="Markdown"
    )

async def handle_photo(update: Update, context):
    status_msg = await update.message.reply_text("🔍 *Анализирую изображение...*\n⏳ Пожалуйста, подождите...", parse_mode="Markdown")
    
    # Получаем файл
    if update.message.document and update.message.document.mime_type.startswith('image/'):
        photo_file = await update.message.document.get_file()
        file_name = update.message.document.file_name
        is_original = True
    elif update.message.photo:
        photo_file = await update.message.photo[-1].get_file()
        file_name = "telegram_photo.jpg"
        is_original = False
    else:
        await status_msg.edit_text("❌ *Ошибка:* Пожалуйста, отправьте изображение.")
        return
    
    # Скачиваем
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        await photo_file.download_to_drive(tmp.name)
        tmp_path = tmp.name
    
    try:
        # Читаем EXIF
        exif = read_exif_data(tmp_path)
        file_size = photo_file.file_size / 1024
        
        # Формируем отчёт
        report = f"📸 *РЕЗУЛЬТАТЫ АНАЛИЗА*\n\n"
        report += f"📁 *Файл:* {file_name}\n"
        report += f"💾 *Размер:* {file_size:.2f} KB\n"
        report += f"🔖 *Источник:* {'✅ Оригинал' if is_original else '⚠️ Сжато Telegram'}\n\n"
        
        if not exif:
            report += "⚠️ *EXIF данные не найдены*\n\n"
            report += "📌 *Возможные причины:*\n"
            report += "• Фото сжато Telegram (отправляйте как файл)\n"
            report += "• Метаданные удалены\n"
            report += "• Фото сделано со смартфона с отключенной геотегой\n"
        else:
            report += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            report += "📷 *ДАННЫЕ КАМЕРЫ*\n"
            report += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            
            camera_info = []
            for tag, name in EXIF_TAGS.items():
                if tag in exif:
                    value = exif[tag]
                    if tag == 0x0112:  # Ориентация
                        value = orientation_to_string(value)
                    camera_info.append(f"{name}: `{value}`")
            
            if camera_info:
                report += "\n".join(camera_info[:15]) + "\n"
            else:
                report += "❌ Нет данных камеры\n"
            
            # GPS данные
            if 'GPS' in exif:
                gps = exif['GPS']
                report += "\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                report += "🌍 *GPS КООРДИНАТЫ*\n"
                report += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                
                if 0x0002 in gps and 0x0004 in gps:
                    lat = format_coordinate(gps[0x0002], gps.get(0x0003, 'N') if isinstance(gps.get(0x0003), str) else 'N')
                    lon = format_coordinate(gps[0x0004], gps.get(0x0005, 'E') if isinstance(gps.get(0x0005), str) else 'E')
                    report += f"📍 *Широта:* {lat}\n"
                    report += f"📍 *Долгота:* {lon}\n"
                    
                    # Ссылка на карты
                    if isinstance(gps[0x0002], list) and isinstance(gps[0x0004], list):
                        lat_val = gps[0x0002][0] + gps[0x0002][1]/60 + gps[0x0002][2]/3600
                        lon_val = gps[0x0004][0] + gps[0x0004][1]/60 + gps[0x0004][2]/3600
                        if gps.get(0x0003) == 'S':
                            lat_val = -lat_val
                        if gps.get(0x0005) == 'W':
                            lon_val = -lon_val
                        report += f"🗺️ [Открыть на карте](https://www.google.com/maps?q={lat_val},{lon_val})\n"
                
                if 0x0006 in gps:
                    report += f"🎯 *Метод измерения:* `{gps[0x0006]}`\n"
                if 0x0012 in gps:
                    report += f"🧭 *Направление:* `{gps[0x0012]}°`\n"
                if 0x001D in gps:
                    report += f"⚡ *Скорость:* `{gps[0x001D]} км/ч`\n"
                
                report += "\n⚠️ *ВНИМАНИЕ:* Фото содержит геолокацию!\n"
            
            # Серийный номер камеры
            if 0xA431 in exif or 0xA435 in exif:
                report += "\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                report += "🆔 *УНИКАЛЬНЫЕ ID*\n"
                report += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                if 0xA431 in exif:
                    report += f"📱 *Серийный номер:* `{exif[0xA431]}`\n"
                if 0xA435 in exif:
                    report += f"🔑 *Уникальный ID:* `{exif[0xA435][:30]}...`\n"
        
        report += "\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        report += "🔐 *Конфиденциальность:*\n"
        report += "⚠️ Осторожно! Фото может содержать:\n"
        report += "• 📍 Местоположение\n"
        report += "• 📱 Серийный номер камеры\n"
        report += "• 🕐 Точное время съёмки\n"
        
        await status_msg.edit_text(report, parse_mode="Markdown", disable_web_page_preview=True)
        
    except Exception as e:
        await status_msg.edit_text(f"❌ *Ошибка:* Не удалось проанализировать файл.\n```{str(e)[:100]}```", parse_mode="Markdown")
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)

async def help_command(update: Update, context):
    await update.message.reply_text(
        "📖 *Инструкция:*\n\n"
        "1️⃣ Отправьте JPEG фото\n"
        "2️⃣ Для сохранения метаданных отправляйте как **файл**\n"
        "3️⃣ Бот покажет:\n"
        "   • Данные камеры\n"
        "   • GPS координаты\n"
        "   • Технические параметры\n"
        "   • Серийные номера\n\n"
        "⚠️ *Предупреждение:* Никакие данные не сохраняются!",
        parse_mode="Markdown"
    )

def main():
    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.Document.IMAGE, handle_photo))
    
    print("🤖 Бот запущен! Готов к анализу изображений...")
    app.run_polling()

if __name__ == "__main__":
    main()
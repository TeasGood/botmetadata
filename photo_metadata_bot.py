import os
import tempfile
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from PIL import Image
from PIL.ExifTags import TAGS
import magic

TOKEN = "8628148112:AAGDNZCSvSDnYaKmApvbtAGNFnNPYHP0TOE"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Привет! Отправь мне фото, и я покажу его метаданные.\n"
        "📸 Поддерживаются: JPG, PNG, WEBP, HEIC."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Просто отправь фото (сжатое или оригиналом).\n"
        "Я покажу: размер, формат, разрешение, EXIF-данные (если есть)."
    )

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    photo_file = None

    # Получаем фото в максимальном качестве
    if update.message.photo:
        photo_file = await update.message.photo[-1].get_file()
    elif update.message.document and update.message.document.mime_type.startswith('image/'):
        photo_file = await update.message.document.get_file()
    else:
        await update.message.reply_text("❌ Отправьте фото как обычное изображение или файл.")
        return


    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        await photo_file.download_to_drive(tmp.name)
        tmp_path = tmp.name

    try:
        # Анализ с помощью Pillow
        img = Image.open(tmp_path)
        width, height = img.size
        format_img = img.format
        mode = img.mode

        metadata = {
            "📦 Формат": format_img,
            "📏 Размер": f"{width} x {height} px",
            "🎨 Цветовой режим": mode,
        }

        # EXIF данные
        exif_data = img._getexif() if hasattr(img, '_getexif') else None
        if exif_data:
            exif = {}
            for tag_id, value in exif_data.items():
                tag_name = TAGS.get(tag_id, tag_id)
                exif[tag_name] = str(value)[:200]
            metadata["🏷️ EXIF"] = exif
        else:
            metadata["🏷️ EXIF"] = "Нет EXIF-данных"

        # Размер файла
        file_size = os.path.getsize(tmp_path)
        metadata["💾 Вес файла"] = f"{file_size / 1024:.2f} KB"

        # MIME тип через magic
        mime = magic.from_file(tmp_path, mime=True)
        metadata["🔖 MIME"] = mime

        # Формируем ответ
        answer = f"📸 Метаданные фото (для {user.first_name}):\n\n"
        for key, value in metadata.items():
            if key == "🏷️ EXIF" and isinstance(value, dict):
                answer += f"\n*{key}:*\n"
                for exif_key, exif_val in value.items():
                    answer += f"  • {exif_key}: {exif_val}\n"
            else:
                answer += f"*{key}:* {value}\n"

        await update.message.reply_text(answer, parse_mode="Markdown")

    except Exception as e:
        await update.message.reply_text(f"⚠️ Ошибка при обработке: {str(e)}")
    finally:
        # Удаляем временный файл
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)

def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.Document.IMAGE, handle_photo))

    print("🤖 Бот запущен...")
    app.run_polling()

if __name__ == "__main__":
    main()
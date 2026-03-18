import os
import subprocess
import logging
import re
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# Максимальный размер файла для Telegram (50 MB)
MAX_FILE_SIZE = 50 * 1024 * 1024

def sanitize_filename(title: str) -> str:
    """Очищает название файла от недопустимых символов"""
    return re.sub(r'[\\/*?:"<>|]', "", title).strip()

def download_from_url(url: str) -> Optional[Tuple[str, str, str]]:
    """
    Скачивает медиа по ссылке с помощью yt-dlp.
    Возвращает (путь_к_файлу, название, расширение) или None при ошибке.
    """
    try:
        # Проверяем наличие yt-dlp
        subprocess.run(['yt-dlp', '--version'], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.error("yt-dlp не установлен. Установите: pip install yt-dlp")
        return None

    # Создаём временную папку для загрузок
    temp_dir = "temp_downloads"
    os.makedirs(temp_dir, exist_ok=True)

    # Получаем информацию о видео/аудио
    try:
        # Сначала получаем название и формат
        info = subprocess.run(
            ['yt-dlp', '--get-title', '--get-filename', '-o', '%(title)s.%(ext)s', url],
            capture_output=True,
            text=True,
            timeout=30
        )
        if info.returncode != 0:
            logger.error(f"Ошибка получения информации: {info.stderr}")
            return None

        lines = info.stdout.strip().split('\n')
        if len(lines) < 2:
            return None
        title = lines[0].strip()
        filename_template = lines[1].strip()
        
        # Определяем расширение
        ext = filename_template.split('.')[-1] if '.' in filename_template else 'mp4'
        safe_title = sanitize_filename(title)
        output_file = os.path.join(temp_dir, f"{safe_title}.{ext}")

        # Скачиваем
        download = subprocess.run(
            ['yt-dlp', '-f', 'best[filesize<50M]', '-o', output_file, url],
            capture_output=True,
            timeout=300  # 5 минут на скачивание
        )
        if download.returncode != 0:
            logger.error(f"Ошибка скачивания: {download.stderr}")
            return None

        # Проверяем размер
        if os.path.getsize(output_file) > MAX_FILE_SIZE:
            logger.error(f"Файл слишком большой: {os.path.getsize(output_file)}")
            os.remove(output_file)
            return None

        return output_file, title, ext

    except subprocess.TimeoutExpired:
        logger.error("Таймаут при скачивании")
        return None
    except Exception as e:
        logger.error(f"Ошибка при скачивании: {e}")
        return None

def cleanup_file(filepath: str):
    """Удаляет временный файл после отправки"""
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
    except Exception as e:
        logger.error(f"Ошибка удаления файла {filepath}: {e}")

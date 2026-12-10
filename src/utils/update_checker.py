"""
Модуль проверки и установки обновлений
"""

import json
import os
import sys
import hashlib
import tempfile
from typing import Optional, Tuple
from datetime import datetime
import urllib.request
import urllib.error

from logger import logger

# Версия приложения (менять при каждом релизе, синхронно с version.json)
CURRENT_VERSION = "3.0.1"

# URL для проверки обновлений (GitHub)
UPDATE_URL = "https://github.com/Kriva4991/CarWashAdmin/raw/main/version.json"


class UpdateInfo:
    """Информация об обновлении"""
    def __init__(self, data: dict):
        self.version = data.get('version', '')
        self.release_date = data.get('release_date', '')
        self.download_url = data.get('download_url', '')
        self.changelog = data.get('changelog', [])
        self.min_required = data.get('min_required', '')
        self.file_size = data.get('file_size', 0)
        # SHA256 установщика (рекомендуется добавлять в version.json при релизе;
        # если пусто — проверка целостности пропускается с предупреждением)
        self.sha256 = data.get('sha256', '')
    
    @property
    def is_newer(self) -> bool:
        """Проверяет, новее ли версия чем текущая"""
        return self._compare_versions(self.version, CURRENT_VERSION) > 0
    
    @property
    def changelog_text(self) -> str:
        """Возвращает список изменений в виде текста"""
        if isinstance(self.changelog, list):
            return "\n".join(f"• {item}" for item in self.changelog)
        return str(self.changelog)
    
    @property
    def formatted_size(self) -> str:
        """Форматированный размер файла"""
        if self.file_size < 1024:
            return f"{self.file_size} B"
        elif self.file_size < 1024 * 1024:
            return f"{self.file_size / 1024:.1f} KB"
        else:
            return f"{self.file_size / (1024 * 1024):.1f} MB"
    
    def _compare_versions(self, v1: str, v2: str) -> int:
        """Сравнивает версии (1 если v1 > v2, -1 если v1 < v2, 0 если равны)"""
        try:
            parts1 = [int(x) for x in v1.split('.')]
            parts2 = [int(x) for x in v2.split('.')]
            
            for i in range(max(len(parts1), len(parts2))):
                p1 = parts1[i] if i < len(parts1) else 0
                p2 = parts2[i] if i < len(parts2) else 0
                if p1 > p2:
                    return 1
                elif p1 < p2:
                    return -1
            return 0
        except Exception:
            return 0


class UpdateChecker:
    """Класс для проверки обновлений"""
    
    def __init__(self):
        self.current_version = CURRENT_VERSION
        self.update_url = UPDATE_URL
        self.timeout = 10  # секунд
    
    def check_for_updates(self) -> Tuple[bool, Optional[UpdateInfo], str]:
        """
        Проверяет наличие обновлений
        
        Returns:
            (has_update, update_info, error_message)
        """
        try:
            # Создаём запрос
            request = urllib.request.Request(
                self.update_url,
                headers={'User-Agent': 'CarWashAdmin-UpdateChecker/1.0'}
            )
            
            # Выполняем запрос
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode('utf-8'))
            
            update_info = UpdateInfo(data)
            
            if update_info.is_newer:
                return True, update_info, ""
            else:
                return False, None, ""
                
        except urllib.error.URLError as e:
            return False, None, f"Ошибка сети: {e.reason}"
        except json.JSONDecodeError:
            return False, None, "Неверный формат данных обновления"
        except Exception as e:
            return False, None, f"Ошибка проверки: {str(e)}"
    
    def download_update(self, update_info: UpdateInfo, progress_callback=None) -> Tuple[bool, str]:
        """
        Скачивает обновление
        
        Args:
            update_info: Информация об обновлении
            progress_callback: Функция для обновления прогресса (проценты)
            
        Returns:
            (success, filepath_or_error)
        """
        try:
            # Создаём временный файл
            fd, temp_path = tempfile.mkstemp(suffix='.exe')
            os.close(fd)
            
            request = urllib.request.Request(
                update_info.download_url,
                headers={'User-Agent': 'CarWashAdmin-UpdateChecker/1.0'}
            )
            
            with urllib.request.urlopen(request, timeout=60) as response:
                total_size = response.length
                downloaded = 0
                
                with open(temp_path, 'wb') as f:
                    while True:
                        chunk = response.read(8192)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        if progress_callback and total_size:
                            percent = int((downloaded / total_size) * 100)
                            progress_callback(percent)
            
            # Проверяем целостность скачанного файла по SHA256
            if not self._verify_sha256(temp_path, update_info.sha256):
                os.remove(temp_path)
                return False, "Проверка целостности не пройдена (SHA256 не совпал). Файл удалён."
            
            return True, temp_path
            
        except Exception as e:
            return False, str(e)
    
    def _verify_sha256(self, filepath: str, expected_sha256: str) -> bool:
        """
        Проверяет SHA256 скачанного файла.
        
        Args:
            filepath: путь к скачанному файлу
            expected_sha256: ожидаемый хеш из version.json (пусто — пропустить)
            
        Returns:
            True если хеш совпал или не задан (с предупреждением в лог)
        """
        if not expected_sha256:
            logger.warning(
                "В version.json не задан sha256 — целостность обновления не проверена. "
                "Добавьте поле sha256 при публикации релиза."
            )
            return True
        
        sha = hashlib.sha256()
        try:
            with open(filepath, 'rb') as f:
                for chunk in iter(lambda: f.read(8192), b''):
                    sha.update(chunk)
        except OSError as e:
            logger.error(f"Не удалось прочитать файл для проверки SHA256: {e}")
            return False
        
        actual = sha.hexdigest().lower()
        expected = expected_sha256.strip().lower()
        if actual != expected:
            logger.error(
                f"SHA256 не совпал: ожидался {expected}, получен {actual}"
            )
            return False
        
        logger.info("SHA256 обновления проверен: OK")
        return True
    
    def install_update(self, filepath: str) -> bool:
        """
        Запускает установщик обновления
        
        Args:
            filepath: Путь к скачанному установщику
            
        Returns:
            True если установщик запущен
        """
        try:
            if sys.platform == 'win32':
                os.startfile(filepath)
            else:
                os.system(f'"{filepath}"')
            return True
        except Exception as e:
            logger.error(f"Ошибка запуска установщика: {e}")
            return False
    
    def get_last_check(self) -> Optional[datetime]:
        """Возвращает дату последней проверки обновлений"""
        try:
            from database import get_connection
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM settings WHERE key = 'last_update_check'")
            row = cursor.fetchone()
            conn.close()
            
            if row and row['value']:
                return datetime.fromisoformat(row['value'])
        except Exception:
            pass
        return None
    
    def save_last_check(self):
        """Сохраняет дату последней проверки"""
        try:
            from database import get_connection
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO settings (key, value)
                VALUES ('last_update_check', ?)
            """, (datetime.now().isoformat(),))
            conn.commit()
            conn.close()
        except Exception:
            pass

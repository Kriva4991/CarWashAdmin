# src/ui/backup_license_mixin.py
"""Миксин резервного копирования и проверки лицензии.

Выделен из main_window.py при рефакторинге (см. main_window.py).
"""

from PyQt6.QtWidgets import QMessageBox
from datetime import datetime

from logger import logger


class BackupLicenseMixin:

    def check_backup_on_startup(self):
        """Проверяет настройки бэкапа при запуске"""
        from backup_manager import BackupManager
        from logger import log_info

        logger.debug("Проверка бэкапа при запуске")

        backup_manager = BackupManager()
        backup_manager.load_settings()

        logger.debug(f"Бэкап: enabled={backup_manager.backup_enabled}")
        logger.debug(f"Бэкап: папка={backup_manager.backup_folder}")
        logger.debug(f"Бэкап: настроен={backup_manager.is_configured()}")

        # Если бэкап не настроен
        if not backup_manager.is_configured():
            log_info("⚠️ Бэкап не настроен!")

            reply = QMessageBox.warning(
                self, "⚠️ Бэкап не настроен",
                "Резервное копирование не настроено!\n\n"
                "Рекомендуем настроить автобэкап в настройках программы,\n"
                "чтобы не потерять данные в случае сбоя.\n\n"
                "Открыть настройки бэкапа?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes
            )

            if reply == QMessageBox.StandardButton.Yes:
                # Переключаем на вкладку настроек (индекс 4)
                self.tabs.setCurrentIndex(4)

        # Если бэкап настроен, но старый
        info = backup_manager.get_last_backup_info()
        if info['status'] in ['warning', 'critical']:
            log_info(f"⚠️ Последний бэкап: {info['message']}")

            QMessageBox.warning(
                self, "⚠️ Старый бэкап",
                f"Последний бэкап был: {info['message']}\n\n"
                "Рекомендуем создать свежую резервную копию!",
                QMessageBox.StandardButton.Ok
            )

    def check_auto_backup(self):
        """Проверяет нужно ли делать автобэкап (вызывается каждую минуту)"""
        from backup_manager import BackupManager
        from logger import log_info, log_backup

        logger.debug("Проверка автобэкапа")

        backup_manager = BackupManager()
        backup_manager.load_settings()

        logger.debug(f"Бэкап: enabled={backup_manager.backup_enabled}")
        logger.debug(f"Бэкап: папка={backup_manager.backup_folder}")
        logger.debug(f"Бэкап: день={backup_manager.backup_day} (сейчас {datetime.now().weekday()})")
        logger.debug(f"Бэкап: время={backup_manager.backup_time} (сейчас {datetime.now().strftime('%H:%M')})")
        logger.debug(f"Бэкап: последний={backup_manager.last_backup}")

        if backup_manager.should_backup_now():
            logger.debug("Время бэкапа")
            log_info("🕐 Время автобэкапа!")

            success, path = backup_manager.create_backup()
            log_backup(success, path)

            if success:
                self.statusBar().showMessage("✅ Автобэкап создан", 5000)
            else:
                self.statusBar().showMessage("❌ Автобэкап не создан", 5000)
                QMessageBox.warning(
                    self, "⚠️ Автобэкап",
                    f"Не удалось создать автоматический бэкап:\n{path}"
                )

        else:
            logger.debug("Не время для бэкапа")

    def check_and_enforce_license(self):
        """
        Проверяет лицензию и блокирует интерфейс если истекла
        Возвращает: (is_allowed, message)
        """
        from license_manager import LicenseManager
        from PyQt6.QtWidgets import QMessageBox

        license_mgr = LicenseManager()
        license_mgr.load_license()
        is_valid, message = license_mgr.is_valid()

        # Если лицензия валидна — всё ок
        if is_valid:
            # Дополнительная проверка: если мало дней — предупредить но не блокировать
            info = license_mgr.get_license_info()
            if info.get('days_left') is not None and 0 < info['days_left'] <= 7:
                # Предупреждение но не блокировка
                QMessageBox.warning(
                    self, "⚠️ Лицензия истекает",
                    f"Осталось дней: {info['days_left']}\n\n"
                    f"Продлите лицензию чтобы продолжить работу без перерывов.\n"
                    f"📧 andreykrivtsov94@gmail.com",
                    QMessageBox.StandardButton.Ok
                )
            return True, "OK"

        # ❌ Лицензия не валидна — блокируем интерфейс
        reply = QMessageBox.critical(
            self, "❌ Лицензия истекла",
            f"{message}\n\n"
            f"Для продолжения работы введите новый лицензионный ключ.\n\n"
            f"📧 andreykrivtsov94@gmail.com\n"
            f"📱 +7 (XXX) XXX-XX-XX\n\n"
            f"Открыть настройки для активации?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )

        if reply == QMessageBox.StandardButton.Yes:
            # Переключаем на вкладку настроек
            self.tabs.setCurrentIndex(4)  # Индекс вкладки "Настройки"
            # Блокируем все вкладки кроме настроек
            for i in range(self.tabs.count()):
                if i != 4:
                    self.tabs.widget(i).setEnabled(False)
            return False, "BLOCKED_SHOW_SETTINGS"
        else:
            # Пользователь выбрал "Нет" — закрываем приложение
            return False, "EXIT"

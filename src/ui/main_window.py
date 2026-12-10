# src/ui/main_window.py
"""Главное окно CarWash Admin Pro.

Собрано из миксинов вкладок (рефакторинг: файл был ~1800 строк):
  - OrdersTabMixin      (src/ui/orders_tab_mixin.py)      — вкладка «Заказы»
  - ServicesTabMixin    (src/ui/services_tab_mixin.py)   — вкладка «Услуги»
  - OrderActionsMixin   (src/ui/order_actions_mixin.py)  — действия над заказами
  - BackupLicenseMixin  (src/ui/backup_license_mixin.py) — бэкап и лицензия
Здесь остаются только __init__ (сборка интерфейса) и стилевые хелперы.
"""

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QLabel, QTabWidget
)
from PyQt6.QtCore import QTimer, Qt

from ui.reports_tab import ReportsTab
from ui.clients_tab import ClientsTab
from ui.settings_tab import SettingsTab
from ui.consumables_tab import ConsumablesTab
from services.user_service import user_service
from utils.translator import tr

from ui.orders_tab_mixin import OrdersTabMixin
from ui.services_tab_mixin import ServicesTabMixin
from ui.order_actions_mixin import OrderActionsMixin
from ui.backup_license_mixin import BackupLicenseMixin


class CarWashMainWindow(
    QMainWindow,
    OrdersTabMixin,
    ServicesTabMixin,
    OrderActionsMixin,
    BackupLicenseMixin
):

    def __init__(self, current_user="admin", parent=None):
        super().__init__(parent)
        self.current_user = current_user  # ← Сохраняем пользователя
        self.user = user_service.current_user  # 🆕 Текущий пользователь с правами
        self.setWindowTitle(f"🚗 CarWash Admin Pro | Пользователь: {current_user}")
        self.setGeometry(100, 100, 1200, 700)

        # --- Центральный виджет ---
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # --- Заголовок ---
        header = QLabel("📋 Панель администратора")
        header.setStyleSheet("font-size: 20px; font-weight: bold; padding: 10px;")
        main_layout.addWidget(header)

        # --- Вкладки ---
        self.tabs = QTabWidget()
        self.tabs.addTab(self.create_orders_tab(), tr("tabs.orders"))
        self.tabs.addTab(self.create_services_tab(), tr("tabs.services"))
        self.tabs.addTab(ClientsTab(), tr("tabs.clients"))
        self.tabs.addTab(ReportsTab(), tr("tabs.reports"))
        self.tabs.addTab(ConsumablesTab(), tr("tabs.consumables"))
        self.tabs.addTab(SettingsTab(self, current_user=self.current_user), tr("tabs.settings"))
        main_layout.addWidget(self.tabs)

        # --- Статус бар ---
        self.statusBar().showMessage("Готов к работе")

        # --- Загружаем данные при старте ---
        self.load_orders()
        self.load_services()
        self.setup_hotkeys()

        # 🔧 ПРОВЕРКА ЛИЦЕНЗИИ (с блокировкой)
        #allowed, status = self.check_and_enforce_license()
        #if not allowed:
         #   if status == "EXIT":
          #      # Закрываем приложение
           #     from PyQt6.QtWidgets import QApplication
            #    QApplication.quit()
             #   return
        # Если BLOCKED_SHOW_SETTINGS — оставляем окно но с блокировкой

        # 🔧 ТАЙМЕР ПРОВЕРКИ БЭКАПА (каждую минуту)
        self.backup_timer = QTimer()
        self.backup_timer.timeout.connect(self.check_auto_backup)
        self.backup_timer.start(60000)  # 60 секунд

        # Проверка при запуске
        self.check_backup_on_startup()

    def create_stat_card(self, title, value, color):
        """Создает карточку статистики"""
        card = QLabel()
        card.setStyleSheet(f"""
            QLabel {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, 
                    stop:0 {color}, stop:1 {self.darken_color(color)});
                color: white;
                padding: 20px;
                border-radius: 10px;
                font-size: 16px;
                font-weight: bold;
                min-width: 200px;
            }}
        """)
        card.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card.setText(f"{title}\n{value}")
        return card

    def get_btn_style(self, color, bold=False):
        """Стиль для кнопок"""
        dark_color = self.darken_color(color)
        return f"""
            QPushButton {{
                background-color: {color};
                color: white;
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                font-weight: {'bold' if bold else 'normal'};
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: {dark_color};
            }}
            QPushButton:pressed {{
                background-color: {self.darken_color(dark_color)};
            }}
        """

    def darken_color(self, color):
        """Затемняет цвет для hover-эффекта"""
        # Простая реализация - можно улучшить
        color_map = {
            '#3498db': '#2980b9',
            '#2ecc71': '#27ae60',
            '#f39c12': '#d68910',
            '#95a5a6': '#7f8c8d',
            '#9b59b6': '#8e44ad',
            '#27ae60': '#229954',
            '#e74c3c': '#c0392b',
        }
        return color_map.get(color, color)

# src/ui/services_tab_mixin.py
"""Миксин вкладки «Услуги»: карточки услуг, поиск, категории, CRUD.

Выделен из main_window.py при рефакторинге (см. main_window.py).
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QComboBox, QPushButton, QScrollArea, QFrame,
    QMessageBox
)
from PyQt6.QtCore import Qt

from database import get_connection
from utils.money import to_rubles


class ServicesTabMixin:

    def create_services_tab(self):
        """Создает вкладку с услугами (карточный интерфейс)"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Заголовок
        header = QLabel("⚙️ Справочник услуг")
        header.setStyleSheet("font-size: 18px; font-weight: bold; padding: 10px;")
        layout.addWidget(header)

        # === ПОИСК И КНОПКИ ===
        top_layout = QHBoxLayout()

        # Поиск
        search_label = QLabel("🔍 Поиск:")
        top_layout.addWidget(search_label)

        self.services_search = QLineEdit()
        self.services_search.setPlaceholderText("Название услуги...")
        self.services_search.setStyleSheet("""
            QLineEdit {
                padding: 8px 12px;
                border: 1px solid #bdc3c7;
                border-radius: 4px;
                font-size: 13px;
                min-width: 300px;
            }
            QLineEdit:focus {
                border: 2px solid #3498db;
            }
        """)
        self.services_search.textChanged.connect(self.filter_services)
        top_layout.addWidget(self.services_search)

        top_layout.addStretch()

        # Кнопка добавления
        self.btn_add_service = QPushButton("➕ Добавить услугу")
        self.btn_add_service.clicked.connect(self.add_service)
        self.btn_add_service.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #229954;
            }
        """)
        top_layout.addWidget(self.btn_add_service)

        layout.addLayout(top_layout)

        # === КАТЕГОРИИ ===
        categories_layout = QHBoxLayout()
        categories_layout.addWidget(QLabel("📂 Категория:"))

        self.category_filter = QComboBox()
        self.category_filter.addItems(["Все категории", "Мойка", "Дополнительные", "Покрытия"])
        self.category_filter.currentIndexChanged.connect(self.filter_services)
        self.category_filter.setStyleSheet("""
            QComboBox {
                padding: 8px 12px;
                border: 1px solid #bdc3c7;
                border-radius: 4px;
                min-width: 200px;
            }
        """)
        categories_layout.addWidget(self.category_filter)
        categories_layout.addStretch()

        layout.addLayout(categories_layout)

        # === КАРТОЧКИ УСЛУГ (Scroll Area) ===
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background-color: #f5f5f5;")

        self.services_container = QWidget()
        self.services_layout = QVBoxLayout(self.services_container)
        self.services_layout.setSpacing(15)
        self.services_layout.setContentsMargins(10, 10, 10, 10)

        scroll.setWidget(self.services_container)
        layout.addWidget(scroll)

        # Загружаем услуги
        self.load_services()

        return tab

    def get_category_color(self, service_name):
        """Определяет цвет карточки по категории"""
        service_name = service_name.lower()

        if any(word in service_name for word in ['мойка', 'комплекс']):
            return '#3498db'  # Синий - мойка
        elif any(word in service_name for word in ['антидождь', 'чернение', 'коврики']):
            return '#f39c12'  # Оранжевый - допы
        elif any(word in service_name for word in ['воск', 'кварц', 'покрытие']):
            return '#9b59b6'  # Фиолетовый - покрытия
        else:
            return '#95a5a6'  # Серый - остальное

    def get_category_name(self, service_name):
        """Определяет категорию услуги"""
        service_name = service_name.lower()

        if any(word in service_name for word in ['мойка', 'комплекс']):
            return 'Мойка'
        elif any(word in service_name for word in ['антидождь', 'чернение', 'коврики']):
            return 'Дополнительные'
        elif any(word in service_name for word in ['воск', 'кварц', 'покрытие']):
            return 'Покрытия'
        else:
            return 'Другое'

    def load_services(self):
        """Загружает услуги в виде карточек"""
        # Очищаем контейнер
        while self.services_layout.count():
            item = self.services_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, price, duration_min FROM services ORDER BY name")
        services = cursor.fetchall()
        conn.close()

        if not services:
            empty_label = QLabel("📭 Услуги не найдены")
            empty_label.setStyleSheet("font-size: 16px; color: #7f8c8d; padding: 50px;")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.services_layout.addWidget(empty_label)
            return

        # Создаем карточки
        for service in services:
            card = self.create_service_card(service)
            self.services_layout.addWidget(card)

        self.services_layout.addStretch()

    def create_service_card(self, service):
        """Создает карточку услуги"""
        card = QFrame()
        card.setFrameStyle(QFrame.Shape.StyledPanel)

        # Определяем цвет по категории
        color = self.get_category_color(service['name'])
        category = self.get_category_name(service['name'])

        card.setStyleSheet(f"""
            QFrame {{
                background-color: white;
                border-left: 5px solid {color};
                border-radius: 8px;
                padding: 15px;
            }}
            QFrame:hover {{
                background-color: #f8f9fa;
            }}
        """)

        layout = QHBoxLayout(card)

        # Иконка категории
        icon_label = QLabel(self.get_category_icon(category))
        icon_label.setStyleSheet(f"font-size: 32px; padding: 10px;")
        layout.addWidget(icon_label)

        # Информация об услуге
        info_layout = QVBoxLayout()

        name_label = QLabel(f"<b>{service['name']}</b>")
        name_label.setStyleSheet("font-size: 16px; color: #2c3e50;")
        info_layout.addWidget(name_label)

        details_layout = QHBoxLayout()

        price_label = QLabel(f"💰 {to_rubles(service['price']):.0f} ₽")
        price_label.setStyleSheet("font-size: 14px; color: #27ae60; font-weight: bold;")
        details_layout.addWidget(price_label)

        if service['duration_min']:
            time_label = QLabel(f"⏱ {service['duration_min']} мин")
            time_label.setStyleSheet("font-size: 14px; color: #7f8c8d;")
            details_layout.addWidget(time_label)

        category_label = QLabel(f"📂 {category}")
        category_label.setStyleSheet("font-size: 12px; color: #95a5a6;")
        details_layout.addWidget(category_label)

        details_layout.addStretch()
        info_layout.addLayout(details_layout)

        layout.addLayout(info_layout)
        layout.addStretch()

        # Кнопки действий
        btn_layout = QHBoxLayout()

        btn_edit = QPushButton("✏️")
        btn_edit.setToolTip("Редактировать")
        btn_edit.setFixedSize(40, 40)
        btn_edit.clicked.connect(lambda checked, sid=service['id']: self.edit_service(sid))
        btn_edit.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                border-radius: 5px;
                font-size: 16px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
        """)
        btn_layout.addWidget(btn_edit)

        btn_delete = QPushButton("🗑️")
        btn_delete.setToolTip("Удалить")
        btn_delete.setFixedSize(40, 40)
        btn_delete.clicked.connect(lambda checked, sid=service['id']: self.delete_service(sid))
        btn_delete.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c;
                color: white;
                border: none;
                border-radius: 5px;
                font-size: 16px;
            }
            QPushButton:hover {
                background-color: #c0392b;
            }
        """)
        btn_layout.addWidget(btn_delete)

        layout.addLayout(btn_layout)

        return card

    def get_category_icon(self, category):
        """Возвращает иконку для категории"""
        icons = {
            'Мойка': '🧽',
            'Дополнительные': '➕',
            'Покрытия': '✨',
            'Другое': '📦'
        }
        return icons.get(category, '📦')

    def filter_services(self):
        """Фильтрует услуги по поиску и категории"""
        search_text = self.services_search.text().lower()
        category = self.category_filter.currentText()

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, price, duration_min FROM services ORDER BY name")
        all_services = cursor.fetchall()
        conn.close()

        # Очищаем контейнер
        while self.services_layout.count():
            item = self.services_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        filtered = False

        for service in all_services:
            # Фильтр по поиску
            if search_text and search_text not in service['name'].lower():
                continue

            # Фильтр по категории
            service_category = self.get_category_name(service['name'])
            if category != "Все категории" and service_category != category:
                continue

            card = self.create_service_card(service)
            self.services_layout.addWidget(card)
            filtered = True

        if not filtered:
            empty_label = QLabel("📭 Услуги не найдены")
            empty_label.setStyleSheet("font-size: 16px; color: #7f8c8d; padding: 50px;")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.services_layout.addWidget(empty_label)

        self.services_layout.addStretch()

    def add_service(self):
        """Добавляет новую услугу"""
        from ui.services_editor import ServicesEditorDialog
        dialog = ServicesEditorDialog(self)
        if dialog.exec() == 1:
            self.load_services()
            QMessageBox.information(self, "✅ Успешно", "Услуга добавлена!")

    def edit_service(self, service_id):
        """Редактирует услугу"""
        from ui.services_editor import ServicesEditorDialog

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name, price, duration_min FROM services WHERE id = ?", (service_id,))
        service = cursor.fetchone()
        conn.close()

        if not service:
            return

        dialog = ServicesEditorDialog(self, service_id=service_id)
        if dialog.exec() == 1:
            self.load_services()
            QMessageBox.information(self, "✅ Успешно", "Услуга обновлена!")

    def delete_service(self, service_id):
        """Удаляет услугу"""
        reply = QMessageBox.question(
            self, "⚠️ Подтверждение",
            "Вы уверены, что хотите удалить эту услугу?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM services WHERE id = ?", (service_id,))
        conn.commit()
        conn.close()

        self.load_services()
        QMessageBox.information(self, "✅ Успешно", "Услуга удалена!")
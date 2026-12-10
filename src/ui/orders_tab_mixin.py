# src/ui/orders_tab_mixin.py
"""Миксин вкладки «Заказы»: карточки заказов, статусы, фильтрация, поиск.

Выделен из main_window.py при рефакторинге (см. main_window.py).
Все методы используют self и работают только в составе CarWashMainWindow.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QScrollArea, QFrame
)
from PyQt6.QtCore import Qt
from datetime import datetime

from database import get_connection
from logger import logger
from utils.translator import tr
from utils.money import to_rubles


class OrdersTabMixin:

    def create_orders_tab(self) -> QWidget:
        """Вкладка с текущими заказами (группировка по статусам)"""
        tab = QWidget()
        main_layout = QVBoxLayout(tab)
        main_layout.setSpacing(15)

        # === ВЕРХНЯЯ ПАНЕЛЬ СО СТАТИСТИКОЙ ===
        stats_widget = QWidget()
        stats_widget.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 10px;
                padding: 15px;
            }
        """)
        stats_layout = QHBoxLayout(stats_widget)
        stats_layout.setSpacing(20)

        # Карточки статистики
        orders_word = tr("orders.orders_count", default="заказов")
        self.today_orders_label = QLabel(f"{tr('orders.today')}\n0 {orders_word}")
        self.today_orders_label.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #2c3e50;
                padding: 10px 20px;
                background-color: #e3f2fd;
                border-radius: 8px;
            }
        """)
        self.today_orders_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stats_layout.addWidget(self.today_orders_label)

        self.today_revenue_label = QLabel(f"{tr('orders.revenue')}\n0 ₽")
        self.today_revenue_label.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #2c3e50;
                padding: 10px 20px;
                background-color: #e8f5e9;
                border-radius: 8px;
            }
        """)
        self.today_revenue_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stats_layout.addWidget(self.today_revenue_label)

        self.in_progress_label = QLabel(f"{tr('orders.in_progress')}\n0")
        self.in_progress_label.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #2c3e50;
                padding: 10px 20px;
                background-color: #fff3e0;
                border-radius: 8px;
            }
        """)
        self.in_progress_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stats_layout.addWidget(self.in_progress_label)

        stats_layout.addStretch()
        main_layout.addWidget(stats_widget)

        # === ПАНЕЛЬ ДЕЙСТВИЙ ===
        actions_widget = QWidget()
        actions_layout = QHBoxLayout(actions_widget)
        actions_layout.setContentsMargins(0, 0, 0, 0)

        # Поиск
        search_label = QLabel("🔍")
        search_label.setStyleSheet("font-size: 16px;")
        actions_layout.addWidget(search_label)

        self.orders_search = QLineEdit()
        self.orders_search.setPlaceholderText(tr("orders.search_placeholder"))
        self.orders_search.setStyleSheet("""
            QLineEdit {
                padding: 10px 15px;
                border: 1px solid #bdc3c7;
                border-radius: 6px;
                font-size: 14px;
                min-width: 300px;
            }
            QLineEdit:focus {
                border: 2px solid #3498db;
            }
        """)
        self.orders_search.textChanged.connect(self.filter_orders)
        actions_layout.addWidget(self.orders_search)

        actions_layout.addStretch()

        # Кнопка "Новый заказ" — только для admin и manager
        if self.user and self.user.has_permission('create_order'):
            self.btn_add_order = QPushButton(tr("orders.new_order"))
            self.btn_add_order.clicked.connect(self.add_order)
            self.btn_add_order.setStyleSheet(self.get_btn_style("#27ae60", bold=True))
            actions_layout.addWidget(self.btn_add_order)

        # Кнопка "Обновить" — всем
        self.btn_refresh_orders = QPushButton(tr("orders.refresh"))
        self.btn_refresh_orders.clicked.connect(self.load_orders)
        self.btn_refresh_orders.setStyleSheet(self.get_btn_style("#3498db"))
        actions_layout.addWidget(self.btn_refresh_orders)

        # Кнопка "Excel" — admin и manager
        if self.user and self.user.has_permission('export_reports'):
            self.btn_export_orders = QPushButton(tr("orders.export"))
            self.btn_export_orders.clicked.connect(self.export_to_excel)
            self.btn_export_orders.setStyleSheet(self.get_btn_style("#95a5a6"))
            actions_layout.addWidget(self.btn_export_orders)

        main_layout.addWidget(actions_widget)

        # === ГРУППЫ ЗАКАЗОВ ПО СТАТУСАМ ===
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background-color: transparent;")

        groups_container = QWidget()
        groups_layout = QVBoxLayout(groups_container)
        groups_layout.setSpacing(20)
        groups_layout.setContentsMargins(0, 0, 0, 0)

        # Группа "В очереди"
        self.queue_group = self.create_order_group(tr("orders.queue"), "queue")
        groups_layout.addWidget(self.queue_group)

        # Группа "В работе"
        self.process_group = self.create_order_group(tr("orders.process"), "process")
        groups_layout.addWidget(self.process_group)

        # Группа "Готово"
        self.done_group = self.create_order_group(tr("orders.done"), "done")
        groups_layout.addWidget(self.done_group)

        groups_layout.addStretch()

        scroll.setWidget(groups_container)
        main_layout.addWidget(scroll)

        # Подсказка
        hint = QLabel(tr("orders.hint"))
        hint.setStyleSheet("color: #7f8c8d; font-size: 12px; padding: 5px;")
        main_layout.addWidget(hint)

        return tab

    def create_order_group(self, title: str, status: str) -> QFrame:
        """Создаёт группу для заказов определённого статуса"""
        group = QFrame()
        group.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 10px;
                padding: 15px;
            }
        """)

        layout = QVBoxLayout(group)
        layout.setSpacing(10)

        # Заголовок группы
        header = QLabel(title)
        header.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            color: #2c3e50;
            padding: 5px 0;
            border-bottom: 2px solid #ecf0f1;
        """)
        layout.addWidget(header)

        # Контейнер для карточек заказов
        cards_widget = QWidget()
        cards_layout = QVBoxLayout(cards_widget)
        cards_layout.setSpacing(8)
        cards_layout.setContentsMargins(0, 0, 0, 0)

        # Сохраняем ссылку на layout для добавления заказов
        if status == "queue":
            self.queue_layout = cards_layout
            self.queue_container = cards_widget
        elif status == "process":
            self.process_layout = cards_layout
            self.process_container = cards_widget
        else:
            self.done_layout = cards_layout
            self.done_container = cards_widget

        layout.addWidget(cards_widget)

        return group

    def create_order_card(self, order_data: dict) -> QFrame:
        """Создаёт карточку заказа с кнопками"""
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #f8f9fa;
                border-left: 5px solid #3498db;
                border-radius: 6px;
                padding: 12px;
            }
            QFrame:hover {
                background-color: #e9ecef;
            }
        """)

        layout = QHBoxLayout(card)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(15)

        # Время и номер
        time_widget = QWidget()
        time_layout = QVBoxLayout(time_widget)
        time_layout.setSpacing(2)

        time_label = QLabel(order_data.get('time', '--:--'))
        time_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #2c3e50;")
        time_layout.addWidget(time_label)

        id_label = QLabel(f"#{order_data.get('id', '')}")
        id_label.setStyleSheet("font-size: 11px; color: #7f8c8d;")
        time_layout.addWidget(id_label)

        layout.addWidget(time_widget)

        # Информация об авто
        car_widget = QWidget()
        car_layout = QVBoxLayout(car_widget)
        car_layout.setSpacing(2)

        car_number = order_data.get('car_number', '—')
        car_model = order_data.get('car_model', '')

        car_label = QLabel(f"🚗 {car_number}")
        car_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #2c3e50;")
        car_layout.addWidget(car_label)

        if car_model:
            model_label = QLabel(car_model)
            model_label.setStyleSheet("font-size: 12px; color: #7f8c8d;")
            car_layout.addWidget(model_label)

        if order_data.get('client_phone'):
            phone_label = QLabel(f"📞 {order_data.get('client_phone')}")
            phone_label.setStyleSheet("font-size: 11px; color: #3498db;")
            car_layout.addWidget(phone_label)

        layout.addWidget(car_widget, 1)

        # Услуги
        services_label = QLabel(order_data.get('services', '—'))
        services_label.setStyleSheet("font-size: 13px; color: #2c3e50;")
        services_label.setWordWrap(True)
        services_label.setMinimumWidth(200)
        layout.addWidget(services_label, 2)

        # Сумма и оплата
        price_widget = QWidget()
        price_layout = QVBoxLayout(price_widget)
        price_layout.setSpacing(2)

        price_label = QLabel(f"{to_rubles(order_data.get('total_price', 0) or 0):.0f} ₽")
        price_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #27ae60;")
        price_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        price_layout.addWidget(price_label)

        payment = order_data.get('payment_method', '')
        payment_display = {
            'cash': '💵 Нал',
            'card': '💳 Карта',
            'transfer': '📱 Перевод',
            'sbp': '📲 СБП'
        }.get(payment, '')

        if payment_display:
            pay_label = QLabel(payment_display)
            pay_label.setStyleSheet("font-size: 11px; color: #7f8c8d;")
            pay_label.setAlignment(Qt.AlignmentFlag.AlignRight)
            price_layout.addWidget(pay_label)

        layout.addWidget(price_widget)

        # === КНОПКИ ДЕЙСТВИЙ ===
        btn_widget = QWidget()
        btn_layout = QVBoxLayout(btn_widget)
        btn_layout.setSpacing(5)

        order_id = order_data.get('id')
        status = order_data.get('status')

        # Кнопка смены статуса (только для queue и process)
        if status in ['queue', 'process'] and self.user and self.user.has_permission('change_order_status'):
            btn_text = "▶ В работу" if status == 'queue' else "✓ Готово"
            btn_color = "#3498db" if status == 'queue' else "#27ae60"

            btn_status = QPushButton(btn_text)
            btn_status.setFixedSize(100, 30)
            btn_status.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_status.setStyleSheet(f"""
                QPushButton {{
                    background-color: {btn_color};
                    color: white;
                    border: none;
                    border-radius: 4px;
                    font-size: 12px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    background-color: {self.darken_color(btn_color)};
                }}
            """)
            btn_status.clicked.connect(lambda checked, oid=order_id: self.change_order_status_by_button(oid))
            btn_layout.addWidget(btn_status)

        # Кнопка редактирования
        if self.user and self.user.has_permission('edit_order'):
            btn_edit = QPushButton("✏️ Изменить")
            btn_edit.setFixedSize(100, 30)
            btn_edit.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_edit.setStyleSheet("""
                QPushButton {
                    background-color: #f39c12;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    font-size: 12px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #d68910;
                }
            """)
            btn_edit.clicked.connect(lambda checked, oid=order_id: self.edit_order(oid))
            btn_layout.addWidget(btn_edit)

        # Кнопка удаления
        if self.user and self.user.has_permission('delete_order'):
            btn_delete = QPushButton("🗑️ Удалить")
            btn_delete.setFixedSize(100, 30)
            btn_delete.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_delete.setStyleSheet("""
                QPushButton {
                    background-color: #e74c3c;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    font-size: 12px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #c0392b;
                }
            """)
            btn_delete.clicked.connect(lambda checked, oid=order_id: self.delete_order(oid))
            btn_layout.addWidget(btn_delete)

            layout.addWidget(btn_widget)

        # Сохраняем ID в карточке
        card.setProperty('order_id', order_id)
        card.setProperty('order_status', status)

        return card

    def change_order_status_by_button(self, order_id: int):
        """Меняет статус заказа только вперёд (queue → process → done)"""
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT status FROM orders WHERE id = ?", (order_id,))
        row = cursor.fetchone()

        if not row:
            conn.close()
            return

        current_status = row['status']

        # Только вперёд
        if current_status == 'queue':
            new_status = 'process'
        elif current_status == 'process':
            new_status = 'done'
        else:
            conn.close()
            return  # Готовые заказы не меняем

        cursor.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
        conn.commit()
        conn.close()

        # 🆕 Перемещаем карточку (работает для всех переходов)
        self._move_order_card(order_id, current_status, new_status)

        # Обновляем статистику
        self._update_statistics_after_status_change(current_status, new_status)

        self.statusBar().showMessage(f"✅ Статус заказа #{order_id} изменён")

    def _move_order_card(self, order_id: int, old_status: str, new_status: str):
        """Перемещает карточку заказа между группами без сдвига интерфейса"""
        old_layout = None
        if old_status == 'queue':
            old_layout = self.queue_layout
        elif old_status == 'process':
            old_layout = self.process_layout
        elif old_status == 'done':
            old_layout = self.done_layout

        new_layout = None
        if new_status == 'queue':
            new_layout = self.queue_layout
        elif new_status == 'process':
            new_layout = self.process_layout
        elif new_status == 'done':
            new_layout = self.done_layout

        if not old_layout or not new_layout:
            logger.warning(f"⚠️ Не найден layout: old={old_status} -> new={new_status}")
            return

        # 🆕 Сохраняем позицию скролла ДО изменений
        scroll_area = self._find_scroll_area()
        scroll_value = scroll_area.verticalScrollBar().value() if scroll_area else 0

        # Находим карточку и её высоту
        widget_to_move = None
        card_height = 0
        for i in range(old_layout.count()):
            item = old_layout.itemAt(i)
            if item and item.widget():
                widget = item.widget()
                if widget.property('order_id') == order_id:
                    widget_to_move = widget
                    card_height = widget.height() + old_layout.spacing()
                    old_layout.removeWidget(widget)
                    break

        if widget_to_move:
            # Обновляем свойство статуса
            widget_to_move.setProperty('order_status', new_status)

            # Обновляем текст кнопки
            self._update_card_button(widget_to_move, new_status)

            # Добавляем в начало новой группы
            new_layout.insertWidget(0, widget_to_move)

            # Обновляем видимость групп
            self.queue_group.setVisible(self._has_visible_cards(self.queue_layout))
            self.process_group.setVisible(self._has_visible_cards(self.process_layout))
            self.done_group.setVisible(self._has_visible_cards(self.done_layout))

            # 🆕 Компенсируем сдвиг: возвращаем скролл на место
            if scroll_area:
                # Если перемещаем НЕ в ту же группу, нужно скомпенсировать исчезновение карточки
                if old_status != new_status:
                    scroll_area.verticalScrollBar().setValue(scroll_value + card_height)
                else:
                    scroll_area.verticalScrollBar().setValue(scroll_value)

    def _find_scroll_area(self):
        """Находит ScrollArea содержащий группы заказов"""
        # Ищем через родительские виджеты
        if hasattr(self, 'queue_group') and self.queue_group:
            parent = self.queue_group.parent()
            while parent:
                if isinstance(parent, QScrollArea):
                    return parent
                parent = parent.parent()
        return None

    def _scroll_to_group(self, status: str):
        """Прокручивает область к указанной группе"""
        group = None
        if status == 'queue':
            group = self.queue_group
        elif status == 'process':
            group = self.process_group
        elif status == 'done':
            group = self.done_group

        if group and group.isVisible():
            # Находим ScrollArea (родитель контейнера групп)
            scroll_area = None
            parent = group.parent()
            while parent:
                if isinstance(parent, QScrollArea):
                    scroll_area = parent
                    break
                parent = parent.parent()

            if scroll_area:
                # Прокручиваем так, чтобы группа была видна
                scroll_area.ensureWidgetVisible(group, 0, 50)

    def _update_card_button(self, card: QFrame, new_status: str):
        """Обновляет кнопку статуса на карточке"""
        # Находим кнопку внутри карточки
        for child in card.findChildren(QPushButton):
            if child.text() in ["▶ В работу", "✓ Готово"]:
                if new_status == 'queue':
                    child.setText("▶ В работу")
                    child.setStyleSheet("""
                        QPushButton {
                            background-color: #3498db;
                            color: white;
                            border: none;
                            border-radius: 4px;
                            font-size: 12px;
                            font-weight: bold;
                        }
                    """)
                elif new_status == 'process':
                    child.setText("✓ Готово")
                    child.setStyleSheet("""
                        QPushButton {
                            background-color: #27ae60;
                            color: white;
                            border: none;
                            border-radius: 4px;
                            font-size: 12px;
                            font-weight: bold;
                        }
                    """)
                elif new_status == 'done':
                    child.hide()
                break

    def _update_statistics_after_status_change(self, old_status: str, new_status: str):
        """Обновляет только статистику без перезагрузки"""
        # Получаем текущие значения из лейблов
        today_text = self.today_orders_label.text()
        revenue_text = self.today_revenue_label.text()
        progress_text = self.in_progress_label.text()

        # Парсим числа
        import re
        today_match = re.search(r'(\d+)', today_text)
        revenue_match = re.search(r'(\d+)', revenue_text)
        progress_match = re.search(r'(\d+)', progress_text)

        today_orders = int(today_match.group(1)) if today_match else 0
        today_revenue = int(revenue_match.group(1)) if revenue_match else 0
        in_progress = int(progress_match.group(1)) if progress_match else 0

        # Обновляем счётчики
        if new_status == 'process':
            in_progress += 1
        elif old_status == 'process' and new_status == 'done':
            in_progress -= 1

        # Обновляем лейблы
        orders_word = tr("orders.orders_count", default="заказов")
        self.today_orders_label.setText(f"{tr('orders.today')}\n{today_orders} {orders_word}")
        self.in_progress_label.setText(f"{tr('orders.in_progress')}\n{in_progress}")

    def load_orders(self):
        """Загружает заказы и распределяет по группам"""
        # Очищаем все группы
        if hasattr(self, 'queue_layout'):
            self._clear_order_layout(self.queue_layout)
        if hasattr(self, 'process_layout'):
            self._clear_order_layout(self.process_layout)
        if hasattr(self, 'done_layout'):
            self._clear_order_layout(self.done_layout)

        # Если новый интерфейс ещё не создан, используем старый
        if not hasattr(self, 'queue_group'):
            self._load_orders_legacy()
            return

        conn = get_connection()
        cursor = conn.cursor()

        today = datetime.now().strftime('%Y-%m-%d')

        # Проверяем, нужно ли показывать все заказы
        show_all = hasattr(self, 'show_all_checkbox') and self.show_all_checkbox.isChecked()

        if show_all:
            cursor.execute("""
                SELECT 
                    o.id,
                    o.created_at,
                    o.car_number,
                    o.car_model,
                    o.client_phone,
                    o.status,
                    o.total_price,
                    o.payment_method,
                    GROUP_CONCAT(s.name, ', ') as services_list
                FROM orders o
                LEFT JOIN order_items oi ON o.id = oi.order_id
                LEFT JOIN services s ON oi.service_id = s.id
                GROUP BY o.id
                ORDER BY o.created_at ASC
                LIMIT 200
            """)
        else:
            cursor.execute("""
                SELECT 
                    o.id,
                    o.created_at,
                    o.car_number,
                    o.car_model,
                    o.client_phone,
                    o.status,
                    o.total_price,
                    o.payment_method,
                    GROUP_CONCAT(s.name, ', ') as services_list
                FROM orders o
                LEFT JOIN order_items oi ON o.id = oi.order_id
                LEFT JOIN services s ON oi.service_id = s.id
                WHERE DATE(o.created_at) = ?
                GROUP BY o.id
                ORDER BY o.created_at ASC
            """, (today,))

        rows = cursor.fetchall()
        conn.close()

        queue_count = 0
        process_count = 0
        done_count = 0
        today_revenue = 0

        for row in rows:
            order_data = {
                'id': row['id'],
                'time': str(row['created_at'])[11:16] if row['created_at'] else '--:--',
                'car_number': row['car_number'] or '—',
                'car_model': row['car_model'] or '',
                'client_phone': row['client_phone'] or '',
                'services': row['services_list'] or '—',
                'total_price': row['total_price'] or 0,
                'payment_method': row['payment_method'] or 'cash',
                'status': row['status']
            }

            card = self.create_order_card(order_data)
            card.mouseDoubleClickEvent = lambda e, oid=row['id']: self.edit_order(oid)

            # Добавляем в соответствующую группу
            if row['status'] == 'queue':
                self.queue_layout.addWidget(card)
                queue_count += 1
            elif row['status'] == 'process':
                self.process_layout.addWidget(card)
                process_count += 1
            elif row['status'] == 'done':
                self.done_layout.addWidget(card)
                done_count += 1

            # Считаем выручку за сегодня (в копейках)
            if row['created_at'] and str(row['created_at'])[:10] == today:
                if row['status'] in ['process', 'done']:
                    today_revenue += row['total_price'] or 0

        # Показываем/скрываем пустые группы
        self.queue_group.setVisible(queue_count > 0)
        self.process_group.setVisible(process_count > 0)
        self.done_group.setVisible(done_count > 0)

        # Если группа пуста, показываем заглушку
        if queue_count == 0:
            empty_label = QLabel(tr("orders.no_orders_queue"))
            empty_label.setStyleSheet("color: #95a5a6; font-size: 14px; padding: 20px;")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.queue_layout.addWidget(empty_label)
            self.queue_group.setVisible(True)

        if process_count == 0:
            empty_label = QLabel(tr("orders.no_orders_process"))
            empty_label.setStyleSheet("color: #95a5a6; font-size: 14px; padding: 20px;")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.process_layout.addWidget(empty_label)
            self.process_group.setVisible(True)

        if done_count == 0:
            empty_label = QLabel(tr("orders.no_orders_done"))
            empty_label.setStyleSheet("color: #95a5a6; font-size: 14px; padding: 20px;")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.done_layout.addWidget(empty_label)
            self.done_group.setVisible(True)

        # Обновляем статистику (выручка из копеек в рубли)
        total_today = queue_count + process_count + done_count
        orders_word = tr("orders.orders_count", default="заказов")
        self.today_orders_label.setText(f"{tr('orders.today')}\n{total_today} {orders_word}")
        self.today_revenue_label.setText(f"{tr('orders.revenue')}\n{to_rubles(today_revenue):.0f} ₽")
        self.in_progress_label.setText(f"{tr('orders.in_progress')}\n{process_count}")

    def _clear_order_layout(self, layout):
        """Очищает layout от всех виджетов"""
        if layout is None:
            return
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _has_visible_cards(self, layout) -> bool:
        """Проверяет, есть ли видимые карточки в layout"""
        if layout is None:
            return False

        for i in range(layout.count()):
            item = layout.itemAt(i)
            if item and item.widget():
                widget = item.widget()
                # QLabel - это заглушка "Нет заказов", её не считаем
                if not isinstance(widget, QLabel) and not widget.isHidden():
                    return True
        return False

    def on_order_click(self, order_id: int, current_status: str):
        """Обработка клика по заказу - смена статуса"""
        status_map = {
            'queue': 'process',
            'process': 'done',
            'done': 'queue'
        }
        new_status = status_map.get(current_status, 'queue')

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
        conn.commit()
        conn.close()

        self.load_orders()
        self.statusBar().showMessage(f"✅ Статус заказа #{order_id} изменён")

    def filter_orders(self):
        """Фильтрует заказы по поиску"""
        search_text = self.orders_search.text().strip().lower()

        if not search_text:
            # Показываем все
            for group in [self.queue_group, self.process_group, self.done_group]:
                if group:
                    group.setVisible(True)
            return

        # Скрываем все
        self.queue_group.setVisible(False)
        self.process_group.setVisible(False)
        self.done_group.setVisible(False)

        # Ищем совпадения
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id FROM orders
            WHERE car_number LIKE ? OR client_phone LIKE ? OR CAST(id AS TEXT) LIKE ?
        """, (f'%{search_text}%', f'%{search_text}%', f'%{search_text}%'))
        matching_ids = [row['id'] for row in cursor.fetchall()]
        conn.close()

        # Показываем только совпадающие карточки
        for layout in [self.queue_layout, self.process_layout, self.done_layout]:
            if layout is None:
                continue
            for i in range(layout.count()):
                item = layout.itemAt(i)
                if item and item.widget():
                    widget = item.widget()
                    order_id = widget.property('order_id')
                    if order_id in matching_ids:
                        widget.show()
                        # Показываем родительскую группу
                        parent = widget.parent()
                        while parent:
                            if isinstance(parent, QFrame) and parent != widget:
                                parent.setVisible(True)
                                break
                            parent = parent.parent()
                    else:
                        widget.hide()

    def on_order_double_click(self, index):
        """Обработка двойного клика по заказу"""
        row = index.row()
        if row < 0:
            return

        order_id_item = self.orders_table.item(row, 0)
        if not order_id_item:
            return

        order_id = int(order_id_item.text())
        self.change_order_status(order_id)

    def change_order_status(self, order_id):
        """Меняет статус заказа"""
        conn = get_connection()
        cursor = conn.cursor()

        # Получаем текущий статус
        cursor.execute("SELECT status FROM orders WHERE id = ?", (order_id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return

        current_status = row['status']

        # Переключаем статусы: queue -> process -> done -> queue
        status_map = {
            'queue': 'process',
            'process': 'done',
            'done': 'queue'
        }
        new_status = status_map.get(current_status, 'queue')

        # Обновляем статус
        cursor.execute("""
            UPDATE orders 
            SET status = ? 
            WHERE id = ?
        """, (new_status, order_id))
        conn.commit()
        conn.close()

        # Перезагружаем таблицу
        self.load_orders()
        self.statusBar().showMessage(f"✅ Статус заказа {order_id} изменён")

    def translate_status(self, status: str) -> str:
        """Переводит статусы на русский"""
        statuses = {
            'queue': '🟡 В очереди',
            'process': '🔵 В работе',
            'done': '🟢 Готово',
            'cancelled': '🔴 Отменено'
        }
        return statuses.get(status, status)

    def focus_search(self):
        """Переводит фокус на поле поиска"""
        if hasattr(self, 'orders_search'):
            self.orders_search.setFocus()
            self.orders_search.selectAll()
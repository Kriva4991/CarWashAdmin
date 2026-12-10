# src/ui/order_actions_mixin.py
"""Миксин действий над заказами: добавление, редактирование, удаление,
экспорт в Excel, управление сменами, горячие клавиши, статистика.

Выделен из main_window.py при рефакторинге (см. main_window.py).
"""

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QShortcut, QKeySequence
from PyQt6.QtWidgets import QMessageBox
from datetime import datetime

from database import get_connection
from utils.excel_exporter import ExcelExporter
from ui.shift_manager import ShiftManagerDialog
from utils.money import to_rubles


class OrderActionsMixin:

    def setup_hotkeys(self):
        """Настраивает горячие клавиши"""

        # === ГЛОБАЛЬНЫЕ ===

        # Ctrl+N - Новый заказ
        shortcut = QShortcut(QKeySequence("Ctrl+N"), self)
        shortcut.activated.connect(self.add_order)

        # F5 - Обновить
        shortcut = QShortcut(QKeySequence("F5"), self)
        shortcut.activated.connect(self.load_orders)

        # F12 - Смены
        shortcut = QShortcut(QKeySequence("F12"), self)
        shortcut.activated.connect(self.open_shift_manager)

        # Ctrl+F - Фокус на поиск
        shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        shortcut.activated.connect(self.focus_search)

        # === НАВИГАЦИЯ ПО ВКЛАДКАМ ===

        # Ctrl+1 - Заказы
        shortcut = QShortcut(QKeySequence("Ctrl+1"), self)
        shortcut.activated.connect(lambda: self.tabs.setCurrentIndex(0))

        # Ctrl+2 - Услуги
        shortcut = QShortcut(QKeySequence("Ctrl+2"), self)
        shortcut.activated.connect(lambda: self.tabs.setCurrentIndex(1))

        # Ctrl+3 - Клиенты
        shortcut = QShortcut(QKeySequence("Ctrl+3"), self)
        shortcut.activated.connect(lambda: self.tabs.setCurrentIndex(2))

        # Ctrl+4 - Отчёты
        shortcut = QShortcut(QKeySequence("Ctrl+4"), self)
        shortcut.activated.connect(lambda: self.tabs.setCurrentIndex(3))

        # Ctrl+5 - Настройки
        shortcut = QShortcut(QKeySequence("Ctrl+5"), self)
        shortcut.activated.connect(lambda: self.tabs.setCurrentIndex(4))

    def add_order(self):
        """Открывает форму добавления заявки"""
        from services.user_service import user_service
        if not user_service.has_permission('create_order'):
            QMessageBox.warning(self, "⛔ Доступ запрещён", "У вас нет прав для создания заказов!")
            return

        """Открывает форму добавления заявки (с поддержкой N услуг)"""
        from ui.order_form_multi import OrderFormMultiDialog

        dialog = OrderFormMultiDialog(self)
        result = dialog.exec()

        if result == 1:  # QDialog.Accepted
            self.load_orders()
            self.load_statistics()
            self.statusBar().showMessage("✅ Заказ добавлен")

    def export_to_excel(self):
        """Экспорт в Excel"""
        from services.user_service import user_service
        if not user_service.has_permission('export_reports'):
            QMessageBox.warning(self, "⛔ Доступ запрещён", "У вас нет прав для экспорта отчётов!")
            return

        """Экспортирует заказы в Excel с форматированием"""
        from datetime import datetime
        from PyQt6.QtWidgets import QFileDialog, QMessageBox

        # Получаем данные из БД
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 
                o.id,
                o.created_at,
                o.car_number,
                o.car_model,
                o.client_phone,
                GROUP_CONCAT(s.name, ', ') as services_list,
                o.status,
                COALESCE(o.total_price, 0) as total_price,
                o.payment_method,
                o.comment
            FROM orders o
            LEFT JOIN order_items oi ON o.id = oi.order_id
            LEFT JOIN services s ON oi.service_id = s.id
            GROUP BY o.id
            ORDER BY o.created_at DESC
        """)
        orders = cursor.fetchall()

        # Получаем общую статистику
        cursor.execute("""
            SELECT 
                COUNT(*) as total_orders,
                COALESCE(SUM(total_price), 0) as total_revenue
            FROM orders
        """)
        stats = cursor.fetchone()

        # Получаем статистику по способам оплаты
        cursor.execute("""
            SELECT 
                payment_method,
                COUNT(*) as count,
                COALESCE(SUM(total_price), 0) as amount
            FROM orders
            GROUP BY payment_method
        """)
        payment_rows = cursor.fetchall()

        conn.close()

        # Формируем статистику
        statistics = {
            'total_orders': stats['total_orders'] if stats else 0,
            'total_revenue': stats['total_revenue'] if stats else 0,
            'cash_count': 0,
            'cash_amount': 0,
            'card_count': 0,
            'card_amount': 0,
            'transfer_count': 0,
            'transfer_amount': 0,
            'sbp_count': 0,
            'sbp_amount': 0,
        }

        # Заполняем статистику по оплате с нормализацией
        for row in payment_rows:
            method = (row['payment_method'] or '').lower()
            count = row['count'] or 0
            amount = row['amount'] or 0

            if method in ['нал', 'наличные', 'cash']:
                statistics['cash_count'] += count
                statistics['cash_amount'] += amount
            elif method in ['карта', 'card']:
                statistics['card_count'] += count
                statistics['card_amount'] += amount
            elif method in ['перевод', 'transfer']:
                statistics['transfer_count'] += count
                statistics['transfer_amount'] += amount
            elif method in ['сбп', 'sbp']:
                statistics['sbp_count'] += count
                statistics['sbp_amount'] += amount
            else:
                statistics['cash_count'] += count
                statistics['cash_amount'] += amount

        # Выбор файла
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        default_filename = f"orders_report_{timestamp}.xlsx"

        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "📊 Сохранить отчёт Excel",
            default_filename,
            "Excel файлы (*.xlsx);;Все файлы (*.*)"
        )

        if not filepath:
            return

        try:
            exporter = ExcelExporter()
            saved_path = exporter.export_orders(
                orders=[dict(row) for row in orders],
                statistics=statistics,
                filepath=filepath
            )

            QMessageBox.information(
                self,
                "✅ Экспорт завершён",
                f"Отчёт сохранён:\n{saved_path}\n\n"
                f"Заказов: {len(orders)}\n"
                f"Выручка: {to_rubles(statistics['total_revenue']):.0f} ₽"
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "❌ Ошибка экспорта",
                f"Не удалось создать Excel файл:\n{str(e)}"
            )

    # Оставляем старый метод для совместимости
    def export_to_csv(self):
        """Перенаправляет на Excel экспорт"""
        self.export_to_excel()

    def open_services_editor(self):
        """Открывает редактор услуг"""
        from ui.services_editor import ServicesEditorDialog
        dialog = ServicesEditorDialog(self)
        dialog.exec()

    def delete_order(self, order_id):
        """Удаление заказа"""
        from services.user_service import user_service
        if not user_service.has_permission('delete_order'):
            QMessageBox.warning(self, "⛔ Доступ запрещён", "У вас нет прав для удаления заказов!")
            return

        """Удаляет заказ"""
        reply = QMessageBox.question(
            self, "⚠️ Подтверждение",
            f"Вы уверены, что хотите удалить заказ ID={order_id}?\n\n"
            "Это действие нельзя отменить!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM orders WHERE id = ?", (order_id,))
            conn.commit()
            conn.close()

            self.load_orders()
            self.load_statistics()
            self.statusBar().showMessage(f"✅ Заказ {order_id} удалён")

    def edit_order(self, order_id):
        """Редактирование заказа"""
        from services.user_service import user_service
        if not user_service.has_permission('edit_order'):
            QMessageBox.warning(self, "⛔ Доступ запрещён", "У вас нет прав для редактирования заказов!")
            return

        """Открывает форму редактирования заказа"""
        from ui.order_form_multi import OrderFormMultiDialog

        conn = get_connection()
        cursor = conn.cursor()

        # Получаем данные заказа
        cursor.execute("""
            SELECT id, car_number, car_model, client_phone, 
                   car_class_id, total_price, payment_method, comment
            FROM orders WHERE id = ?
        """, (order_id,))
        order = cursor.fetchone()

        # Получаем услуги заказа
        cursor.execute("""
            SELECT service_id, quantity, final_price
            FROM order_items
            WHERE order_id = ?
        """, (order_id,))
        services = cursor.fetchall()
        conn.close()

        if not order:
            return

        # Открываем форму с данными
        dialog = OrderFormMultiDialog(
            self, 
            order_id=order_id, 
            order_data=dict(order), 
            services=services
        )
        result = dialog.exec()

        if result == 1:
            self.load_orders()
            self.load_statistics()
            self.statusBar().showMessage("✅ Заказ обновлён")

    def open_shift_manager(self):
        """Открывает управление сменами"""
        dialog = ShiftManagerDialog(self)
        dialog.exec()
        self.load_orders()
        self.load_statistics()

    def eventFilter(self, obj, event):
        """Перехватывает события для горячих клавиш в таблице"""

        if obj == self.orders_table and event.type() == QEvent.Type.KeyPress:
            # F2 - Редактировать
            if event.key() == Qt.Key.Key_F2:
                row = self.orders_table.currentRow()
                if row >= 0:
                    order_id_item = self.orders_table.item(row, 0)
                    if order_id_item:
                        self.edit_order(int(order_id_item.text()))
                return True

            # Delete - Удалить
            if event.key() == Qt.Key.Key_Delete:
                row = self.orders_table.currentRow()
                if row >= 0:
                    order_id_item = self.orders_table.item(row, 0)
                    if order_id_item:
                        self.delete_order(int(order_id_item.text()))
                return True

            # Enter - Сменить статус
            if event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
                row = self.orders_table.currentRow()
                if row >= 0:
                    order_id_item = self.orders_table.item(row, 0)
                    if order_id_item:
                        self.change_order_status(int(order_id_item.text()))
                return True

        return super().eventFilter(obj, event)

    def load_statistics(self):
        """Обновляет статистику в карточках"""
        conn = get_connection()
        cursor = conn.cursor()

        today = datetime.now().date().isoformat()

        # Заказы сегодня
        cursor.execute("""
            SELECT COUNT(*) FROM orders 
            WHERE DATE(created_at) = ?
        """, (today,))
        today_orders = cursor.fetchone()[0]

        # Выручка сегодня (только выполненные)
        cursor.execute("""
            SELECT COALESCE(SUM(oi.final_price * oi.quantity), 0) 
            FROM orders o
            LEFT JOIN order_items oi ON o.id = oi.order_id
            WHERE DATE(o.created_at) = ? AND o.status IN ('process', 'done')
        """, (today,))
        today_revenue = cursor.fetchone()[0]

        # В работе сейчас
        cursor.execute("""
            SELECT COUNT(*) FROM orders 
            WHERE status = 'process'
        """)
        in_progress = cursor.fetchone()[0]

        conn.close()

        # 🔧 ОБНОВЛЯЕМ НОВЫЕ КАРТОЧКИ
        if hasattr(self, 'today_label'):
            self.today_label.setText(f"📋 Сегодня\n{today_orders} заказов")

        if hasattr(self, 'revenue_label'):
            self.revenue_label.setText(f"💰 Выручка\n{to_rubles(today_revenue):.0f} ₽")

        if hasattr(self, 'in_progress_label'):
            self.in_progress_label.setText(f"🔵 В работе\n{in_progress}")
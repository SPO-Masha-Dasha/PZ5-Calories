import sys
import requests
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QTextEdit, QTabWidget, QMessageBox, QProgressBar)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
import html


class ApiWorker(QThread):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, function, *args, **kwargs):
        super().__init__()
        self.function = function
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            result = self.function(*self.args, **self.kwargs)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class FoodApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.initUI()

    def initUI(self):
        self.setWindowTitle('Поиск калорийности продуктов - Open Food Facts')
        self.setGeometry(100, 100, 700, 600)

        tabs = QTabWidget()

        # Вкладка поиска по штрихкоду
        barcode_tab = self.create_barcode_tab()
        # Вкладка поиска по названию
        name_tab = self.create_search_tab()

        tabs.addTab(barcode_tab, "По штрихкоду")
        tabs.addTab(name_tab, "По названию")

        self.setCentralWidget(tabs)

    def create_barcode_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()

        # Примеры штрихкодов для удобства
        examples_label = QLabel('Примеры: 5449000000996 (Coca-Cola), 4607065000019 (Хлеб)')
        examples_label.setStyleSheet('color: gray; font-size: 12px;')
        layout.addWidget(examples_label)

        layout.addWidget(QLabel('Штрихкод:'))
        self.barcode_input = QLineEdit()
        self.barcode_input.setPlaceholderText('Введите 8-13 цифр...')
        layout.addWidget(self.barcode_input)

        self.barcode_btn = QPushButton('Найти по штрихкоду')
        self.barcode_btn.clicked.connect(self.search_barcode)
        layout.addWidget(self.barcode_btn)

        self.barcode_progress = QProgressBar()
        self.barcode_progress.setVisible(False)
        layout.addWidget(self.barcode_progress)

        self.barcode_result = QTextEdit()
        self.barcode_result.setReadOnly(True)
        layout.addWidget(QLabel('Результат:'))
        layout.addWidget(self.barcode_result)

        tab.setLayout(layout)
        return tab

    def create_search_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()

        # Подсказка о качестве поиска
        hint_label = QLabel(
            '💡 Поиск по названию может возвращать разные продукты. Для точных результатов используйте поиск по штрихкоду.')
        hint_label.setStyleSheet('color: gray; font-size: 12px;')
        hint_label.setWordWrap(True)
        layout.addWidget(hint_label)

        layout.addWidget(QLabel('Название продукта:'))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText('Введите название продукта...')
        layout.addWidget(self.name_input)

        self.name_btn = QPushButton('Найти по названию')
        self.name_btn.clicked.connect(self.search_name)
        layout.addWidget(self.name_btn)

        self.name_progress = QProgressBar()
        self.name_progress.setVisible(False)
        layout.addWidget(self.name_progress)

        self.name_result = QTextEdit()
        self.name_result.setReadOnly(True)
        layout.addWidget(QLabel('Результаты:'))
        layout.addWidget(self.name_result)

        tab.setLayout(layout)
        return tab

    def search_barcode(self):
        barcode = self.barcode_input.text().strip()
        if not barcode.isdigit() or len(barcode) < 8:
            QMessageBox.warning(self, 'Ошибка', 'Введите корректный штрихкод (8-13 цифр)')
            return

        self.barcode_progress.setVisible(True)
        self.barcode_btn.setEnabled(False)
        self.barcode_result.setText("Выполняется поиск...")

        self.barcode_worker = ApiWorker(self.get_product_by_barcode, barcode)
        self.barcode_worker.finished.connect(self.handle_barcode_result)
        self.barcode_worker.error.connect(self.handle_barcode_error)
        self.barcode_worker.start()

    def search_name(self):
        query = self.name_input.text().strip()
        if not query:
            QMessageBox.warning(self, 'Ошибка', 'Введите название продукта')
            return

        self.name_progress.setVisible(True)
        self.name_btn.setEnabled(False)
        self.name_result.setText(f"Ищем '{query}'...")

        self.name_worker = ApiWorker(self.search_products, query)
        self.name_worker.finished.connect(self.handle_name_result)
        self.name_worker.error.connect(self.handle_name_error)
        self.name_worker.start()

    def get_product_by_barcode(self, barcode):
        """Поиск продукта по штрихкоду"""
        url = f"https://world.openfoodfacts.org/api/v0/product/{barcode}.json"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()

    def search_products(self, query):
        """Поиск продуктов по названию"""
        url = f"https://world.openfoodfacts.org/cgi/search.pl"
        params = {
            'search_terms': query,
            'page_size': 10,
            'json': 1,
            'sort_by': 'unique_scans_n'  # Сортируем по популярности
        }
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        return response.json()

    def handle_barcode_result(self, result):
        self.barcode_progress.setVisible(False)
        self.barcode_btn.setEnabled(True)

        if result.get('status') == 1:
            product = result['product']
            self.display_product_info(product, self.barcode_result)
        else:
            self.barcode_result.setText("Продукт не найден в базе данных")

    def handle_name_result(self, result):
        self.name_progress.setVisible(False)
        self.name_btn.setEnabled(True)

        products = result.get('products', [])
        if products:
            output = f"🔍 Найдено продуктов: {len(products)}\n\n"
            for i, product in enumerate(products, 1):
                output += f"=== Продукт {i} ===\n"
                output += self.format_product_info(product)
                output += "\n" + "=" * 40 + "\n\n"

            self.name_result.setText(output)
        else:
            self.name_result.setText("Продукты не найдены")

    def handle_barcode_error(self, error_msg):
        self.barcode_progress.setVisible(False)
        self.barcode_btn.setEnabled(True)
        self.barcode_result.setText(f"Ошибка: {error_msg}")

    def handle_name_error(self, error_msg):
        self.name_progress.setVisible(False)
        self.name_btn.setEnabled(True)
        self.name_result.setText(f"Ошибка: {error_msg}")

    def clean_text(self, text):
        """Очищает текст от HTML-entities"""
        if not text:
            return "Не указано"
        return html.unescape(str(text)).strip()

    def format_product_info(self, product):
        """Форматирует информацию о продукте для отображения"""
        name = self.clean_text(product.get('product_name', 'Неизвестно'))
        brand = self.clean_text(product.get('brands', 'Неизвестно'))
        quantity = self.clean_text(product.get('quantity', 'Не указано'))

        nutriments = product.get('nutriments', {})

        info = f"Название: {name}\n"
        info += f"Бренд: {brand}\n"
        info += f"Упаковка: {quantity}\n"
        info += "Пищевая ценность на 100г:\n"

        # Калории
        calories = nutriments.get('energy-kcal_100g')
        if calories:
            info += f"Калории: {calories} ккал\n"
        else:
            info += "Калории: Нет данных\n"

        # Белки
        protein = nutriments.get('proteins_100g')
        if protein:
            info += f"Белки: {protein} г\n"
        else:
            info += "Белки: Нет данных\n"

        # Жиры
        fat = nutriments.get('fat_100g')
        if fat:
            info += f"Жиры: {fat} г\n"
        else:
            info += "Жиры: Нет данных\n"

        # Углеводы
        carbs = nutriments.get('carbohydrates_100g')
        if carbs:
            info += f"Углеводы: {carbs} г\n"
        else:
            info += "Углеводы: Нет данных\n"

        return info

    def display_product_info(self, product, widget):
        """Отображает информацию о продукте в виджете"""
        widget.setText(self.format_product_info(product))


def main():
    app = QApplication(sys.argv)
    window = FoodApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
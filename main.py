from PyQt5.QtWidgets import QApplication, QMainWindow, QLabel, QPushButton, QGridLayout, QScrollArea, QFrame, QWidget
from PyQt5.QtWidgets import QInputDialog, QMessageBox, QAction, QDialog, QTableWidgetItem
from core.server_monitor import ServerMonitorDialog
from PyQt5.QtGui import QPixmap, QMouseEvent
from core.image_modal import ImageModal
from login_dialog import LoginDialog
from PyQt5.QtCore import Qt, QTimer
from core.storage import Storage
from io import BytesIO
from PyQt5 import uic
import requests
import datetime
import base64
import json
import time
import sys
import os


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("ui/main_window.ui", self)
        os.makedirs("server_images", exist_ok=True)
        # авторизация
        self.token = None
        self.user_id = None
        self.current_task_id = None
        self.current_prompt = None
        self.current_model = None
        self.current_quality = None
        self.server_url = "http://10.117.6.162:8001"  # ZeroTier IP
        print(f"🔐 Загружен токен: {'Да' if self.token else 'Нет'}")
        print(f"🔐 User ID: {self.user_id}")

        if not self.check_auth():
            return

        self.storage = Storage()
        self.generate_btn.clicked.connect(self.generate_image)
        self.setup_comboboxes()
        self.setup_gallery()

        # история
        self.tabWidget.currentChanged.connect(self.on_tab_changed)
        self.history_refresh.clicked.connect(self.load_prompt_history)
        self.history_search.textChanged.connect(self.filter_prompt_history)
        self.history_clear.clicked.connect(self.clear_prompt_history)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.setColumnWidth(0, 300)
        self.history_table.setColumnWidth(1, 120)
        self.history_table.setColumnWidth(2, 80)
        self.history_table.setColumnWidth(3, 150)

        # настройки сервера
        self.setup_server_settings()
        monitor_action = QAction("🖥️ Server Monitor", self)
        monitor_action.triggered.connect(self.show_server_monitor)
        self.menuBar().addAction(monitor_action)
        self.check_server_status()
        self.current_grid_size = "medium"
        self.gallery_images_data = []
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self.check_server_status)
        self.status_timer.start(10000)

    def parse_timestamp(self, timestamp_str):
        try:
            if not timestamp_str:
                return int(time.time())
            return int(datetime.datetime.fromisoformat(timestamp_str.replace('Z', '+00:00')).timestamp())
        except:
            return int(time.time())

    def load_prompt_history(self):
        try:
            response = self.make_request_with_retry(f"{self.server_url}/prompts/history?limit=100")

            if response and response.status_code == 200:
                history = response.json()
                self.all_prompts_history = history
                self.display_prompt_history(history)
            else:
                self.history_status.setText("лшибка загрузки истории")

        except Exception as e:
            print(f"ошибка загрузки истории: {e}")
            self.history_status.setText("Ошибка соединения")

    def display_prompt_history(self, history):
        self.history_table.setRowCount(len(history))

        for row, item in enumerate(history):
            prompt_item = QTableWidgetItem(item['prompt_text'])
            self.history_table.setItem(row, 0, prompt_item)
            model_item = QTableWidgetItem(item['model_used'])
            self.history_table.setItem(row, 1, model_item)
            quality_map = {"fast": "Быстрое", "medium": "Среднее", "high": "Высокое"}
            quality_text = quality_map.get(item['quality_used'], item['quality_used'])
            quality_item = QTableWidgetItem(quality_text)
            self.history_table.setItem(row, 2, quality_item)
            date_str = item['created_at'][:16].replace('T', ' ')
            date_item = QTableWidgetItem(date_str)
            self.history_table.setItem(row, 3, date_item)
            use_btn = QPushButton("Использовать")
            use_btn.setStyleSheet("""
                QPushButton {
                    background: #008080;
                    color: white;
                    border: 1px outset #008080;
                    padding: 2px 6px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background: #006666;
                }
            """)
            use_btn.clicked.connect(lambda checked, r=row: self.use_prompt_from_history(r))
            self.history_table.setCellWidget(row, 4, use_btn)

        self.history_status.setText(f"✅ Загружено записей: {len(history)}")

    def use_prompt_from_history(self, row):
        prompt_item = self.history_table.item(row, 0)
        if prompt_item:
            prompt_text = prompt_item.text()
            self.prompt_input.setPlainText(prompt_text)
            self.tabWidget.setCurrentIndex(0)
            print(f"✅ Использован промпт: {prompt_text}")

    def filter_prompt_history(self):
        # фильтр историй
        if not hasattr(self, 'all_prompts_history'):
            return

        search_text = self.history_search.text().lower()
        if not search_text:
            self.display_prompt_history(self.all_prompts_history)
            return

        filtered = [item for item in self.all_prompts_history
                    if search_text in item['prompt_text'].lower()]
        self.display_prompt_history(filtered)

    def clear_prompt_history(self):
        self.history_search.clear()
        if hasattr(self, 'all_prompts_history'):
            self.display_prompt_history(self.all_prompts_history)

    def on_tab_changed(self, index):
        if index == 1:
            self.load_gallery_data()
        elif index == 3:
            self.load_prompt_history()

    def setup_comboboxes(self):
        # модели
        self.model_combo.addItems([
            "1",  # Waifu Diffusion
            "2",  # MeinaMix
            "3",  # Anything V5
            "4"  # Stable Diffusion v1.5
        ])

        # качество
        self.quality_combo.addItems([
            "fast",  # Быстрое (512x512)
            "medium",  # Среднее (640x640)
            "high"  # Высокое (768x768)
        ])

        # негативные промпты (исключения)
        self.negative_combo.addItems([
            "Без негативных",
            "Стандартные",
            "Для аниме",
            "Свои исключения"
        ])

    def setup_gallery(self):
        # статы
        self.stat_all.mousePressEvent = lambda e: self.filter_by_quality("all")
        self.stat_fast.mousePressEvent = lambda e: self.filter_by_quality("fast")
        self.stat_medium.mousePressEvent = lambda e: self.filter_by_quality("medium")
        self.stat_high.mousePressEvent = lambda e: self.filter_by_quality("high")
        self.download_all_btn.hide()
        self.archive_btn.hide()
        self.new_image_btn.hide()
        self.actions_group.hide()
        self.grid_group.hide()

        # фильтры
        self.quality_filter.addItems(["Все качества", "Быстрое", "Среднее", "Высокое"])
        self.sort_filter.addItems(["Сначала новые", "Сначала старые", "По качеству"])
        self.quality_filter.setCurrentIndex(0)
        self.sort_filter.setCurrentIndex(0)
        self.quality_filter.currentTextChanged.connect(self.apply_filters)
        self.sort_filter.currentTextChanged.connect(self.apply_filters)
        self.reset_filters_btn.clicked.connect(self.reset_filters)
        self.tabWidget.currentChanged.connect(self.on_tab_changed)

        # старт с вкладки генератора
        self.tabWidget.setCurrentIndex(0)
        self.gallery_timer = QTimer()
        self.gallery_timer.timeout.connect(self.refresh_gallery_timers)
        self.gallery_timer.start(5000)

    def refresh_gallery_timers(self):
        if self.tabWidget.currentIndex() == 1:
            self.display_gallery_images_data(self.gallery_images_data)

    def load_gallery_data(self):
        try:
            print("🔄 Начало загрузки галереи...")
            scroll_widget = self.scrollAreaWidgetContents
            grid_layout = scroll_widget.layout()
            if grid_layout:
                while grid_layout.count():
                    child = grid_layout.takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()

            server_images = self.load_server_gallery()
            self.gallery_images_data = server_images

            if not self.gallery_images_data:
                no_images_label = QLabel("\nГалерея пуста\nСгенерируй изображения!")
                no_images_label.setAlignment(Qt.AlignCenter)
                no_images_label.setStyleSheet("font-size: 16px; color: #718096; padding: 50px;")
                grid_layout.addWidget(no_images_label, 0, 0)
            else:
                self.update_gallery_stats()
                self.display_gallery_images_data()

        except Exception as e:
            print(f"Ошибка загрузки галереи: {e}")

    def display_gallery_images_data(self, images=None):
        if images is None:
            images = self.gallery_images_data

        scroll_widget = self.scrollAreaWidgetContents
        grid_layout = scroll_widget.layout()

        if not images:
            return

        columns = 4
        for i, image_data in enumerate(images):
            row = i // columns
            col = i % columns
            card = self.create_image_card(image_data)
            grid_layout.addWidget(card, row, col)

    def on_tab_changed(self, index):
        if index == 1:
            self.load_gallery_data()

    def load_server_gallery(self):
        try:
            print("🔄 Загрузка галереи с сервера...")

            response = self.make_request_with_retry(
                f"{self.server_url}/gallery",
                max_retries=2,
                timeout=10
            )

            if response and response.status_code == 200:
                server_images = response.json()
                print(f"✅ Загружено {len(server_images)} метаданных изображений")

                converted_images = []
                for server_img in server_images:
                    image_url = f"{self.server_url}/img/{self.user_id}/{server_img['filename']}"
                    converted_images.append({
                        'url': image_url,
                        'filename': server_img['filename'],
                        'quality': server_img.get('quality_used', 'medium'),
                        'date': server_img.get('created_at', ''),
                        'timestamp': self.parse_timestamp(server_img.get('created_at', '')),
                        'prompt': server_img.get('prompt', ''),
                        'model': server_img.get('model_used', ''),
                        'time_remaining': server_img.get('time_remaining', 'expired'),
                        'has_imgbb': server_img.get('has_imgbb', False),
                        'source': 'server'
                    })

                print(f"✅ Конвертировано {len(converted_images)} изображений с таймерами")
                return converted_images
            else:
                error_msg = f"Ошибка загрузки галереи: {response.status_code if response else 'No response'}"
                print(f"❌ {error_msg}")
                return []

        except Exception as e:
            print(f"❌ Сервер недоступен при загрузке галереи: {e}")
            return []

    def download_missing_images(self):
        # скачивание (НЕ РАБОТАЕТ)
        try:
            response = self.make_request_with_retry(f"{self.server_url}/gallery")

            if response and response.status_code == 200:
                server_images = response.json()

                for server_img in server_images:
                    filename = f"server_{server_img['id']}.png"
                    filepath = os.path.join("server_images", filename)

                    if not os.path.exists(filepath):
                        try:
                            download_response = self.make_request_with_retry(
                                f"{self.server_url}/gallery/{server_img['id']}/download"
                            )

                            if download_response and download_response.status_code == 200:
                                download_data = download_response.json()
                                image_data = base64.b64decode(download_data["image_data"])

                                with open(filepath, "wb") as f:
                                    f.write(image_data)

                                print(f"скачано изображение {server_img['id']}")

                        except Exception as e:
                            print(f"ошибка скачивания {server_img['id']}: {e}")

        except Exception as e:
            print(f"ошибка синхронизации: {e}")

    def make_request_with_retry(self, url, method='GET', json_data=None, max_retries=3, timeout=30):
        for attempt in range(max_retries):
            try:
                headers = self.get_auth_headers()
                headers.update({
                    'Cache-Control': 'no-cache, no-store, must-revalidate',
                    'Pragma': 'no-cache',
                    'Expires': '0'
                })

                if method == 'GET':
                    response = requests.get(url, headers=headers, timeout=timeout)
                else:
                    response = requests.post(url, json=json_data, headers=headers, timeout=timeout)

                if response.status_code == 200:
                    return response
                else:
                    print(f"Attempt {attempt + 1} failed with status {response.status_code}")

            except requests.exceptions.RequestException as e:
                print(f"Attempt {attempt + 1} failed: {e}")

            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)

        print(f"All {max_retries} attempts failed for {url}")
        return None

    def update_gallery_stats(self):
        total = len(self.gallery_images_data)
        fast = len([img for img in self.gallery_images_data if img.get('quality') == 'fast'])
        medium = len([img for img in self.gallery_images_data if img.get('quality') == 'medium'])
        high = len([img for img in self.gallery_images_data if img.get('quality') == 'high'])

        self.stat_all_count.setText(str(total))
        self.stat_fast_count.setText(str(fast))
        self.stat_medium_count.setText(str(medium))
        self.stat_high_count.setText(str(high))

    def create_image_card(self, image_data):
        card = QFrame()
        card.setFixedSize(200, 260)
        card.setStyleSheet("""
            QFrame {
                background: white;
                border-radius: 15px;
                border: 1px solid #e2e8f0;
            }
            QFrame:hover {
                border: 2px solid #667eea;
                background: #f7fafc;
            }
        """)

        layout = QGridLayout(card)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)
        prompt_text = image_data.get('prompt', '')
        if len(prompt_text) > 25:
            prompt_text = prompt_text[:25] + "..."

        prompt_label = QLabel(prompt_text)
        prompt_label.setStyleSheet("""
            color: #2d3748; 
            font-size: 10px; 
            padding: 4px;
            background: #f7fafc;
            border-radius: 6px;
            max-width: 184px;
        """)
        prompt_label.setWordWrap(True)
        prompt_label.setMaximumHeight(32)
        prompt_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(prompt_label, 0, 0, 1, 2)

        image_label = QLabel()
        image_label.setFixedSize(184, 160)
        image_label.setAlignment(Qt.AlignCenter)
        image_label.setStyleSheet("""
            background: #f7fafc; 
            border-radius: 8px; 
            border: 1px solid #e2e8f0;
        """)

        try:
            if image_data.get('source') == 'server':
                image_url = image_data['url']
                print(f"🔍 Загрузка: {image_data['filename']}")

                start_time = time.time()
                response = requests.get(image_url, timeout=10)

                if response.status_code == 200:
                    load_time = time.time() - start_time
                    print(f"✅ Успех: {len(response.content)} bytes, {load_time:.1f}s")

                    pixmap = QPixmap()
                    if pixmap.loadFromData(response.content):
                        scaled_pixmap = pixmap.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        image_label.setPixmap(scaled_pixmap)
                    else:
                        raise Exception("Не удалось загрузить изображение из данных")
                else:
                    raise Exception(f"HTTP {response.status_code}")

            else:
                pixmap = QPixmap(image_data['path'])
                if not pixmap.isNull():
                    scaled_pixmap = pixmap.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    image_label.setPixmap(scaled_pixmap)
                else:
                    raise Exception("Не удалось загрузить локальный файл")

        except Exception as e:
            print(f"Ошибка загрузки {image_data.get('filename', '')}: {e}")
            image_label.setText("\nошибка\nзагрузки")
            image_label.setStyleSheet("""
                color: #e53e3e; 
                font-size: 10px; 
                background: #fed7d7; 
                border-radius: 8px;
                padding: 10px;
                border: 1px solid #feb2b2;
            """)

        layout.addWidget(image_label, 1, 0, 1, 2)
        time_remaining = image_data.get('time_remaining', 'expired')
        if time_remaining == "expired" or time_remaining == "00:00":
            timer_style = "background: #e53e3e; color: white; border: 1px solid #c53030;"
            timer_text = "⌛ Истекло"
        elif ":" in time_remaining:
            minutes = int(time_remaining.split(':')[0])
            if minutes < 5:
                timer_style = "background: #ed8936; color: white; border: 1px solid #dd6b20;"
            else:
                timer_style = "background: #48bb78; color: white; border: 1px solid #38a169;"
            timer_text = f"⏰ {time_remaining}"
        else:
            timer_style = "background: #718096; color: white; border: 1px solid #4a5568;"
            timer_text = f"⏰ {time_remaining}"

        timer_label = QLabel(timer_text)
        timer_label.setStyleSheet(f"""
            {timer_style}
            padding: 6px 8px;
            border-radius: 8px;
            font-weight: bold;
            font-size: 11px;
            max-width: 90px;
        """)
        timer_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(timer_label, 2, 0)
        quality_text = image_data.get('quality', 'unknown')
        quality_display = {
            'fast': 'Быстрое',
            'medium': 'Среднее',
            'high': ' Высокое'
        }.get(quality_text, '❓ Неизвестно')

        quality_label = QLabel(quality_display)
        quality_color = {
            'fast': '#48bb78',
            'medium': '#ed8936',
            'high': '#e53e3e'
        }.get(quality_text, '#718096')

        quality_label.setStyleSheet(f"""
            background: {quality_color};
            color: white;
            padding: 6px 8px;
            border-radius: 8px;
            font-weight: bold;
            font-size: 11px;
            max-width: 90px;
            border: 1px solid {quality_color};
        """)
        quality_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(quality_label, 2, 1)

        card.mousePressEvent = lambda e, img=image_data: self.show_image_preview(img)

        return card

    def show_image_preview(self, image_data):
        # показ модалки
        from core.image_modal import ImageModal

        modal = ImageModal(self)
        modal.set_image_data(image_data)
        modal.exec_()

    def save_auth_data(self):
        # сохрарения даннхы в json файл
        try:
            with open("auth_config.json", "w") as f:
                json.dump({
                    "token": self.token,
                    "user_id": self.user_id,
                    "server_url": self.server_url
                }, f)
            print("данные авторизации сохранены")
        except Exception as e:
            print(f"ошибка сохранения: {e}")

    def filter_by_quality(self, quality):
        if quality == "all":
            filtered_images = self.gallery_images_data
        else:
            filtered_images = [img for img in self.gallery_images_data if img.get('quality') == quality]

        self.display_gallery_images_data(filtered_images)

    def apply_filters(self):
        quality_filter = self.quality_filter.currentText()
        sort_filter = self.sort_filter.currentText()

        # фильтры
        if quality_filter == "Все качества":
            filtered_images = self.gallery_images_data
        else:
            quality_map = {"Быстрое": "fast", "Среднее": "medium", "Высокое": "high"}
            quality_value = quality_map.get(quality_filter, "all")
            filtered_images = [img for img in self.gallery_images_data if img.get('quality') == quality_value]

        # сорт
        if sort_filter == "Сначала новые":
            filtered_images.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
        elif sort_filter == "Сначала старые":
            filtered_images.sort(key=lambda x: x.get('timestamp', 0))
        elif sort_filter == "По качеству":
            quality_order = {"high": 3, "medium": 2, "fast": 1}
            filtered_images.sort(key=lambda x: quality_order.get(x.get('quality', ''), 0), reverse=True)

        self.display_gallery_images_data(filtered_images)

    def reset_filters(self):
        # сброс фильтры
        self.quality_filter.setCurrentIndex(0)
        self.sort_filter.setCurrentIndex(0)
        self.display_gallery_images_data(self.gallery_images_data)

    def generate_image(self):
        try:
            prompt = self.prompt_input.toPlainText()
            model = self.model_combo.currentText()
            quality = self.quality_combo.currentText()

            if not prompt:
                print("Промпт пустой!")
                return

            print(f"Отправка запроса на генерацию...")
            print(f"URL: {self.server_url}/generate")

            response = self.make_request_with_retry(
                f"{self.server_url}/generate",
                method='POST',
                json_data={
                    "prompt": prompt,
                    "model": model,
                    "quality": quality,
                    "negative_prompt": ""
                }
            )

            if not response or response.status_code != 200:
                error_text = response.text if response else "No response"
                print(f"Текст ошибки: {error_text}")
                raise Exception(f"Ошибка сервера: {error_text}")

            task_data = response.json()
            print(f"Ответ сервера: {task_data}")

            self.current_task_id = task_data["task_id"]
            self.current_prompt = prompt
            self.current_model = model
            self.current_quality = quality

            print(f"Задача создана: {self.current_task_id}")
            self.image_label.setText("В очереди...")
            self.image_label.setStyleSheet("color: #ed8936; font-size: 16px; font-weight: bold;")
            self.image_label.setAlignment(Qt.AlignCenter)
            self.progress_timer = QTimer()
            self.progress_timer.timeout.connect(self.check_progress)
            self.progress_timer.start(1000)
        except Exception as e:
            print(f"Полная ошибка: {e}")

    def check_progress(self):
        if not self.current_task_id:
            return

        try:
            response = self.make_request_with_retry(
                f"{self.server_url}/tasks/{self.current_task_id}"
            )

            if response and response.status_code == 200:
                task_data = response.json()
                status = task_data.get("status")

                if status == "completed":
                    self.progress_timer.stop()
                    image_url = task_data.get("image_url")
                    if image_url:
                        print(f"✅ Генерация завершена! URL: {image_url}")
                        self.load_image_from_url(image_url)
                    else:
                        print("❌ ImgBB недоступен, картинка не загружена")
                        self.image_label.setText("❌ ImgBB недоступен\nКартинка сгенерирована но не загружена")
                        self.image_label.setStyleSheet("color: #e53e3e; font-size: 14px; font-weight: bold;")

                elif status == "failed":
                    self.progress_timer.stop()
                    error_msg = task_data.get("error", "Unknown error")
                    print(f"❌ Ошибка генерации: {error_msg}")
                    QMessageBox.warning(self, "Ошибка", f"Генерация не удалась: {error_msg}")

                elif status in ["queued", "processing"]:
                    queue_pos = "в очереди" if status == "queued" else "генерируется"
                    print(f"⏳ Задача {queue_pos}...")

            else:
                print(f"❌ Ошибка проверки статуса: {response.status_code if response else 'No response'}")

        except Exception as e:
            print(f"❌ Ошибка в check_progress: {e}")

    def show_server_monitor(self):
        # мониторнинг сервера
        monitor = ServerMonitorDialog(
            self,
            server_url=self.server_url,
            auth_headers=self.get_auth_headers()
        )
        monitor.exec_()

    def check_server_status(self):
        try:
            response = requests.get(f"{self.server_url}/", timeout=5)

            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "ok":
                    self.update_server_status("online", 0)
                    return

            response = requests.get(f"{self.server_url}/status", timeout=5)
            if response.status_code == 200:
                self.update_server_status("online", 0)
            else:
                self.update_server_status("offline")

        except Exception as e:
            print(f"🔴 Ошибка проверки статуса: {e}")
            self.update_server_status("offline")

    def load_image_from_url(self, image_url):
        try:
            print(f"📥 [CLIENT] Загружаем изображение: {image_url}")
            self.image_label.setText("📥 Загрузка...")
            self.image_label.setStyleSheet("color: #667eea; font-size: 16px; font-weight: bold;")
            response = requests.get(image_url, timeout=30)

            if response.status_code == 200:
                print(f"✅ [CLIENT] Изображение загружено, размер: {len(response.content)} байт")
                pixmap = QPixmap()
                pixmap.loadFromData(response.content)
                scaled_pixmap = pixmap.scaled(361, 291, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.image_label.setPixmap(scaled_pixmap)
                print("✅ [CLIENT] Изображение показано в UI")
                self.save_image_locally(response.content, self.current_prompt, self.current_model, self.current_quality)
            else:
                print(f"❌ [CLIENT] Ошибка загрузки: {response.status_code}")
                self.image_label.setText("❌ Ошибка загрузки")
                self.image_label.setStyleSheet("color: #e53e3e; font-size: 16px; font-weight: bold;")

        except Exception as e:
            print(f"❌ [CLIENT] Ошибка загрузки изображения: {e}")
            self.image_label.setText("❌ Ошибка соединения")
            self.image_label.setStyleSheet("color: #e53e3e; font-size: 16px; font-weight: bold;")

    def show_image_from_base64(self, image_base64, prompt, model, quality):
        try:
            print(f"🖼️ [CLIENT] Начало обработки base64, длина: {len(image_base64)}")
            if not image_base64 or len(image_base64) < 100:
                print("❌ [CLIENT] Получены пустые или слишком маленькие данные image_base64")
                return

            image_data = base64.b64decode(image_base64)
            print(f"🖼️ [CLIENT] Декодировано байт: {len(image_data)}")

            pixmap = QPixmap()
            pixmap.loadFromData(image_data)
            self.image_label.setPixmap(pixmap.scaled(361, 291, Qt.KeepAspectRatio, Qt.SmoothTransformation))

            from PIL import Image
            from io import BytesIO
            image = Image.open(BytesIO(image_data))
            filename = self.storage.save_image(image, prompt, model, quality)
            print("Обновляем галерею...")
            QTimer.singleShot(2000, self.download_missing_images)
            QTimer.singleShot(2000, self.download_missing_images)

        except Exception as e:
            print(f"Ошибка обработки изображения: {str(e)}")

    def setup_server_settings(self):
        menu = self.menuBar().addMenu("Настройки")

        server_action = QAction("Настройка сервера", self)
        server_action.triggered.connect(self.show_server_dialog)
        menu.addAction(server_action)

    def show_server_dialog(self):
        url, ok = QInputDialog.getText(
            self,
            "Настройка сервера",
            "URL сервера:",
            text=self.server_url
        )
        if ok and url:
            self.server_url = url
            QMessageBox.information(self, "Успех", f"URL сервера изменен на: {url}")

    def check_auth(self):
        if self.load_auth_data():
            return True

        login_dialog = LoginDialog(self)
        login_dialog.server_url = self.server_url

        if login_dialog.exec_() == QDialog.Accepted:
            self.token = login_dialog.token
            self.user_id = login_dialog.user_id
            self.server_url = login_dialog.server_url
            self.save_auth_data()
            return True
        else:
            self.close()
            return False

    def load_auth_data(self):
        # загрузка данных
        try:
            with open("auth_config.json", "r") as f:
                config = json.load(f)
                self.server_url = config.get("server_url", self.server_url)
                self.token = config.get("token")
                self.user_id = config.get("user_id")
                return self.token is not None
        except:
            return False

    def get_auth_headers(self):
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}

    def closeEvent(self, event):
        event.accept()

    def update_server_status(self, status, queue_count=0):
        # отсылка на сабнатику
        if status == "online":
            status_text = "🟢 ALL SYSTEMS ONLINE"
            color = "#48bb78"
            queue_text = f"📊 QUEUE: {queue_count}" if queue_count > 0 else "📊 READY"
        else:
            status_text = "🔴 DISCONNECT"
            color = "#e53e3e"
            queue_text = "📊 SERVER OFFLINE"

        self.server_status_label.setText(status_text)
        self.queue_status_label.setText(queue_text)
        self.server_status_label.setStyleSheet(f"""
            background: {color}; 
            color: white; 
            padding: 4px 8px; 
            border-radius: 10px; 
            font-size: 12px;
            font-weight: bold;
            border: 2px solid {color};
        """)

        self.queue_status_label.setStyleSheet(f"""
            background: #667eea; 
            color: white; 
            padding: 4px 8px; 
            border-radius: 10px; 
            font-size: 11px;
            font-weight: bold;
        """)

    def save_image_locally(self, image_data, prompt, model, quality):
        try:
            timestamp = int(time.time())
            filename = f"server_{model}_{quality}_{timestamp}.png"
            filepath = os.path.join("server_images", filename)

            with open(filepath, "wb") as f:
                f.write(image_data)

            print(f"💾 [CLIENT] Изображение сохранено локально: {filename}")

        except Exception as e:
            print(f"❌ [CLIENT] Ошибка сохранения: {e}")

    def check_server_status(self):
        try:
            response = requests.get(f"{self.server_url}/", timeout=3)

            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "ok":
                    queue_response = requests.get(f"{self.server_url}/status", timeout=3)
                    queue_count = 0
                    if queue_response.status_code == 200:
                        queue_data = queue_response.json()
                        queue_count = queue_data.get("queue_size", 0)

                    self.update_server_status("online", queue_count)
                    return
            self.update_server_status("offline")

        except Exception as e:
            print(f"🔴 Ошибка проверки статуса: {e}")
            self.update_server_status("offline")


app = QApplication(sys.argv)
window = MainWindow()
window.show()
app.exec()

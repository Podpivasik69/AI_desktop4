from PyQt5.QtWidgets import QDialog, QFileDialog, QMessageBox
from PyQt5.QtGui import QPixmap
from PyQt5.QtCore import Qt
from PyQt5 import uic
import shutil
import os


class ImageModal(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        uic.loadUi("ui/image_modal.ui", self)
        self.close_btn.clicked.connect(self.close)
        self.clone_btn.clicked.connect(self.clone_image)
        self.download_btn.clicked.connect(self.download_image)
        self.archive_btn.clicked.connect(self.archive_image)
        self.current_image_data = None

    def set_image_data(self, image_data):
        # получение данных для отображения
        self.current_image_data = image_data
        pixmap = QPixmap(image_data['path'])
        scaled_pixmap = pixmap.scaled(400, 400, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.image_label.setPixmap(scaled_pixmap)
        self.prompt_text.setPlainText(image_data.get('prompt', 'Промпт не найден'))
        self.negative_text.setPlainText(image_data.get('negative_prompt', 'Исключения не указаны'))
        self.id_value.setText(str(image_data.get('timestamp', 'N/A')))
        quality = image_data.get('quality', 'unknown')
        quality_display = {
            'fast': 'Быстрое',
            'medium': 'Среднее',
            'high': 'Высокое'
        }.get(quality, 'Неизвестно')

        quality_color = {
            'fast': '#48bb78',
            'medium': '#ed8936',
            'high': '#e53e3e'
        }.get(quality, '#718096')

        self.quality_value.setText(quality_display)
        self.quality_value.setStyleSheet(f"color: {quality_color}; font-weight: bold;")
        # модели
        model_map = {
            '1': 'Waifu Diffusion',
            '2': 'MeinaMix',
            '3': 'Anything V5',
            '4': 'Stable Diffusion v1.5'
        }
        model_id = image_data.get('model', '')
        model_name = model_map.get(model_id, f'Модель {model_id}')
        self.model_value.setText(model_name)
        self.date_value.setText(image_data.get('date', 'N/A'))
        self.file_value.setText(image_data.get('filename', 'N/A'))

    def clone_image(self):
        if self.current_image_data:
            main_window = self.parent()
            if main_window:
                main_window.prompt_input.setPlainText(self.current_image_data.get('prompt', ''))
                main_window.negative_combo.setCurrentText("Стандартные")
                model = self.current_image_data.get('model', '1')
                quality = self.current_image_data.get('quality', 'medium')
                model_index = main_window.model_combo.findText(model)
                quality_index = main_window.quality_combo.findText(quality)

                if model_index >= 0:
                    main_window.model_combo.setCurrentIndex(model_index)
                if quality_index >= 0:
                    main_window.quality_combo.setCurrentIndex(quality_index)
                self.close()
                main_window.tabWidget.setCurrentIndex(0)

                QMessageBox.information(self, "Клонирование", "Данные для генерации заполнены!")

    def download_image(self):
        if self.current_image_data:
            file_path = self.current_image_data['path']
            default_name = self.current_image_data['filename']

            save_path, _ = QFileDialog.getSaveFileName(
                self,
                "Сохранить изображение",
                default_name,
                "Images (*.png *.jpg *.jpeg)"
            )

            if save_path:
                try:
                    shutil.copy2(file_path, save_path)
                    QMessageBox.information(self, "Успех", f"Изображение сохранено как:\n{save_path}")
                except Exception as e:
                    QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить изображение:\n{str(e)}")

    def archive_image(self):
        if self.current_image_data:
            reply = QMessageBox.question(
                self,
                "Переместить в архив",
                "Вы уверены, что хотите переместить это изображение в архив?",
                QMessageBox.Yes | QMessageBox.No
            )

            if reply == QMessageBox.Yes:
                try:
                    main_window = self.parent()
                    if main_window and hasattr(main_window, 'storage'):
                        filename = self.current_image_data['filename']
                        success = main_window.storage.move_to_archive(filename)

                        if success:
                            QMessageBox.information(self, "Успех", "Изображение перемещено в архив")
                            self.close()
                            if main_window.tabWidget.currentIndex() == 1:
                                main_window.load_gallery_images()
                        else:
                            QMessageBox.warning(self, "Ошибка", "Не удалось переместить изображение в архив")
                except Exception as e:
                    QMessageBox.critical(self, "Ошибка", f"Ошибка при перемещении:\n{str(e)}")

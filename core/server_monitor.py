from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QGridLayout, QGroupBox
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
import requests


class ServerMonitorDialog(QDialog):
    def __init__(self, parent=None, server_url="", auth_headers=None):
        super().__init__(parent)
        self.server_url = server_url
        self.auth_headers = auth_headers or {}
        self.setWindowTitle("🖥️ Server Monitor - System Status")
        self.setFixedSize(600, 500)
        self.setup_ui()
        self.setup_monitoring()

    def setup_ui(self):
        layout = QVBoxLayout()

        # Заголовок
        title = QLabel("🖥️ SERVER MONITORING DASHBOARD")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: bold; margin: 10px; color: #2d3748;")
        layout.addWidget(title)

        # Системные метрики
        sys_group = QGroupBox("📊 SYSTEM METRICS")
        sys_group.setStyleSheet("QGroupBox { font-weight: bold; margin-top: 10px; }")
        sys_layout = QGridLayout()

        # CPU
        self.cpu_label = QLabel("CPU: 0%")
        self.cpu_bar = QProgressBar()
        self.cpu_bar.setMaximum(100)
        sys_layout.addWidget(QLabel("🔴 CPU:"), 0, 0)
        sys_layout.addWidget(self.cpu_bar, 0, 1)
        sys_layout.addWidget(self.cpu_label, 0, 2)

        # Memory
        self.mem_label = QLabel("RAM: 0/0 GB")
        self.mem_bar = QProgressBar()
        self.mem_bar.setMaximum(100)
        sys_layout.addWidget(QLabel("💾 RAM:"), 1, 0)
        sys_layout.addWidget(self.mem_bar, 1, 1)
        sys_layout.addWidget(self.mem_label, 1, 2)

        # GPU Utilization
        self.gpu_util_label = QLabel("GPU: 0%")
        self.gpu_util_bar = QProgressBar()
        self.gpu_util_bar.setMaximum(100)
        sys_layout.addWidget(QLabel("🎮 GPU Util:"), 2, 0)
        sys_layout.addWidget(self.gpu_util_bar, 2, 1)
        sys_layout.addWidget(self.gpu_util_label, 2, 2)

        # GPU Memory
        self.gpu_mem_label = QLabel("VRAM: 0/0 MB")
        self.gpu_mem_bar = QProgressBar()
        self.gpu_mem_bar.setMaximum(100)
        sys_layout.addWidget(QLabel("🧠 VRAM:"), 3, 0)
        sys_layout.addWidget(self.gpu_mem_bar, 3, 1)
        sys_layout.addWidget(self.gpu_mem_label, 3, 2)

        sys_group.setLayout(sys_layout)
        layout.addWidget(sys_group)

        # Статистика
        stats_group = QGroupBox("📈 STATISTICS")
        stats_layout = QGridLayout()

        self.queue_label = QLabel("Queue: 0")
        self.active_tasks_label = QLabel("Active: 0")
        self.images_count_label = QLabel("Total Images: 0")
        self.users_count_label = QLabel("Users: 0")

        stats_layout.addWidget(QLabel("📋 Queue:"), 0, 0)
        stats_layout.addWidget(self.queue_label, 0, 1)
        stats_layout.addWidget(QLabel("⚡ Active:"), 0, 2)
        stats_layout.addWidget(self.active_tasks_label, 0, 3)

        stats_layout.addWidget(QLabel("🖼️ Images:"), 1, 0)
        stats_layout.addWidget(self.images_count_label, 1, 1)
        stats_layout.addWidget(QLabel("👥 Users:"), 1, 2)
        stats_layout.addWidget(self.users_count_label, 1, 3)

        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)

        # Кнопки
        button_layout = QHBoxLayout()
        self.refresh_btn = QPushButton("🔄 Refresh")
        self.refresh_btn.clicked.connect(self.fetch_server_status)
        self.close_btn = QPushButton("❌ Close")
        self.close_btn.clicked.connect(self.close)

        button_layout.addWidget(self.refresh_btn)
        button_layout.addWidget(self.close_btn)
        layout.addLayout(button_layout)

        self.setLayout(layout)

    def setup_monitoring(self):
        self.timer = QTimer()
        self.timer.timeout.connect(self.fetch_server_status)
        self.timer.start(3000)  # Обновление каждые 3 секунды
        self.fetch_server_status()

    def fetch_server_status(self):
        try:
            response = requests.get(
                f"{self.server_url}/server/status",
                headers=self.auth_headers,
                timeout=5
            )

            if response.status_code == 200:
                data = response.json()
                self.update_ui(data)
            else:
                self.show_error("Server error")

        except Exception as e:
            self.show_error(f"Connection failed: {str(e)}")

    def update_ui(self, data):
        # Системные метрики
        system = data.get("system", {})

        # CPU
        cpu_percent = system.get("cpu_percent", 0)
        self.cpu_bar.setValue(int(cpu_percent))
        self.cpu_label.setText(f"{cpu_percent}%")

        # Memory
        mem_percent = system.get("memory_percent", 0)
        mem_used = system.get("memory_used_gb", 0)
        mem_total = system.get("memory_total_gb", 0)
        self.mem_bar.setValue(int(mem_percent))
        self.mem_label.setText(f"{mem_used}/{mem_total} GB ({mem_percent}%)")

        # GPU Utilization
        gpu_util = system.get("gpu_utilization", 0)
        self.gpu_util_bar.setValue(gpu_util)
        self.gpu_util_label.setText(f"{gpu_util}%")

        # GPU Memory
        gpu_mem_used = system.get("gpu_memory_used", 0)
        gpu_mem_total = system.get("gpu_memory_total", 0)
        gpu_mem_percent = int((gpu_mem_used / gpu_mem_total) * 100) if gpu_mem_total > 0 else 0
        self.gpu_mem_bar.setValue(gpu_mem_percent)
        self.gpu_mem_label.setText(f"{gpu_mem_used}/{gpu_mem_total} MB ({gpu_mem_percent}%)")

        # Статистика
        queue = data.get("queue", {})
        database = data.get("database", {})

        self.queue_label.setText(f"{queue.get('queue_size', 0)}")
        self.active_tasks_label.setText(f"{queue.get('active_tasks', 0)}")
        self.images_count_label.setText(f"{database.get('images_count', 0)}")
        self.users_count_label.setText(f"{database.get('users_count', 0)}")

    def show_error(self, message):
        # Сбрасываем все значения при ошибке
        self.cpu_bar.setValue(0)
        self.cpu_label.setText("CPU: Error")
        self.mem_bar.setValue(0)
        self.mem_label.setText("RAM: Error")
        self.gpu_util_bar.setValue(0)
        self.gpu_util_label.setText("GPU: Error")
        self.gpu_mem_bar.setValue(0)
        self.gpu_mem_label.setText("VRAM: Error")

        self.queue_label.setText("Queue: Error")
        self.active_tasks_label.setText("Active: Error")
        self.images_count_label.setText("Images: Error")
        self.users_count_label.setText("Users: Error")

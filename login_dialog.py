from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
from PyQt5.QtCore import Qt
import requests
import json


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Вход / Регистрация")
        self.setFixedSize(300, 200)

        self.server_url = "http://172.20.105.179:8001"
        self.token = None
        self.user_id = None

        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout()

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Имя пользователя")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Пароль")
        self.password_input.setEchoMode(QLineEdit.Password)

        btn_layout = QHBoxLayout()

        self.login_btn = QPushButton("Войти")
        self.login_btn.clicked.connect(self.login)

        self.register_btn = QPushButton("Регистрация")
        self.register_btn.clicked.connect(self.register)

        btn_layout.addWidget(self.login_btn)
        btn_layout.addWidget(self.register_btn)

        layout.addWidget(QLabel("Имя пользователя:"))
        layout.addWidget(self.username_input)
        layout.addWidget(QLabel("Пароль:"))
        layout.addWidget(self.password_input)
        layout.addLayout(btn_layout)

        self.setLayout(layout)

    def login(self):
        username = self.username_input.text()
        password = self.password_input.text()

        if not username or not password:
            QMessageBox.warning(self, "Ошибка", "Заполните все поля")
            return

        try:
            self.login_btn.setEnabled(False)
            self.login_btn.setText("Вход...")

            response = requests.post(
                f"{self.server_url}/login",
                json={"username": username, "password": password},
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                if "access_token" not in data:
                    QMessageBox.warning(self, "Ошибка", "Сервер не вернул токен")
                    return

                self.token = data["access_token"]
                self.user_id = data["user_id"]
                self.save_auth_data()
                self.accept()
            else:
                error_msg = "Неверные данные"
                try:
                    error_data = response.json()
                    error_msg = error_data.get("detail", error_msg)
                except:
                    pass
                QMessageBox.warning(self, "Ошибка", error_msg)

        except requests.exceptions.Timeout:
            QMessageBox.critical(self, "Ошибка", "Таймаут соединения с сервером")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка подключения: {str(e)}")
        finally:
            self.login_btn.setEnabled(True)
            self.login_btn.setText("Войти")

    def register(self):
        username = self.username_input.text()
        password = self.password_input.text()

        if not username or not password:
            QMessageBox.warning(self, "ошибка", "Заполните все поля")
            return

        try:
            self.register_btn.setEnabled(False)
            self.register_btn.setText("Регистрация...")

            response = requests.post(
                f"{self.server_url}/register",
                json={"username": username, "password": password},
                timeout=10
            )

            if response.status_code == 200:
                QMessageBox.information(self, "Успех", "Регистрация завершена. Теперь войдите в аккаунт.")
                self.password_input.clear()
            else:
                error_msg = response.json().get("detail", "Ошибка регистрации")
                QMessageBox.warning(self, "Ошибка", error_msg)

        except requests.exceptions.Timeout:
            QMessageBox.critical(self, "Ошибка", "Таймаут соединения с сервером")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка подключения: {str(e)}")
        finally:
            self.register_btn.setEnabled(True)
            self.register_btn.setText("Регистрация")

    def save_auth_data(self):
        config = {
            "server_url": self.server_url,
            "token": self.token,
            "user_id": self.user_id
        }
        with open("auth_config.json", "w") as f:
            json.dump(config, f)

    def load_auth_data(self):
        try:
            with open("auth_config.json", "r") as f:
                config = json.load(f)
                self.server_url = config.get("server_url", self.server_url)
                self.token = config.get("token")
                self.user_id = config.get("user_id")
                return self.token is not None
        except:
            return False
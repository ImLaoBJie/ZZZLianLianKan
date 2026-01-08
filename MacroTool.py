import sys
import yaml
import time
import win32con
import ctypes
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                               QHBoxLayout, QPushButton, QLabel, QLineEdit,
                               QScrollArea, QFileDialog, QMessageBox)
from PySide6.QtGui import QFont

from SystemInput import KeyboardInput, MouseInput, SystemInput
import keyboard

USER32 = ctypes.WinDLL('user32', use_last_error=True)


class MacroExecutor:
    """宏命令执行器 - 负责执行输入序列"""
    default_press_duration = 0.1

    minimum_delay = 0.3
    default_delay = 0.3

    # 虚拟键码映射
    VK_CODE = {
        'A': 0x41, 'B': 0x42, 'C': 0x43, 'D': 0x44, 'E': 0x45, 'F': 0x46,
        'G': 0x47, 'H': 0x48, 'I': 0x49, 'J': 0x4A, 'K': 0x4B, 'L': 0x4C,
        'M': 0x4D, 'N': 0x4E, 'O': 0x4F, 'P': 0x50, 'Q': 0x51, 'R': 0x52,
        'S': 0x53, 'T': 0x54, 'U': 0x55, 'V': 0x56, 'W': 0x57, 'X': 0x58,
        'Y': 0x59, 'Z': 0x5A,
        '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
        '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
        'SPACE': 0x20, 'SHIFT': 0x10, 'CTRL': 0x11, 'ALT': 0x12
    }

    def __init__(self):
        """
        初始化执行器
        :param min_sleep: 鼠标或按键的持续时间下限
        :param max_sleep: 鼠标或按键的持续时间上限
        :param default_delay: 每个操作之间的延迟(秒)
        """

    @staticmethod
    def keyboard_press(hexKeyCode):
        x = SystemInput(type=win32con.INPUT_KEYBOARD,
                        ki=KeyboardInput(wVk=hexKeyCode))
        USER32.SendInput(1, ctypes.byref(x), ctypes.sizeof(x))

    @staticmethod
    def keyboard_release(hexKeyCode):
        x = SystemInput(type=win32con.INPUT_KEYBOARD,
                        ki=KeyboardInput(wVk=hexKeyCode,
                        dwFlags=win32con.KEYEVENTF_KEYUP))
        USER32.SendInput(1, ctypes.byref(x), ctypes.sizeof(x))

    @staticmethod
    def mouse_key(dx, dy, flags):
        x = SystemInput(type=win32con.INPUT_MOUSE, mi=MouseInput(dx, dy, 0, flags, 0, 0))
        USER32.SendInput(1, ctypes.byref(x), ctypes.sizeof(SystemInput))

    def mouse_click(self, button, press_time):
        """模拟鼠标点击"""
        if button == 'left':
            self.mouse_key(0, 0, win32con.MOUSEEVENTF_LEFTDOWN)
            time.sleep(press_time)
            self.mouse_key(0, 0, win32con.MOUSEEVENTF_LEFTUP)
        elif button == 'right':
            self.mouse_key(0, 0, win32con.MOUSEEVENTF_RIGHTDOWN)
            time.sleep(press_time)
            self.mouse_key(0, 0, win32con.MOUSEEVENTF_RIGHTUP)

    def key_press(self, key, press_time):
        """模拟键盘按键"""
        key_upper = key.upper()
        if key_upper in self.VK_CODE:
            vk_code = self.VK_CODE[key_upper]
            self.keyboard_press(vk_code)
            time.sleep(press_time)
            self.keyboard_release(vk_code)

    def add_intervals(self, sequence: list):
        """
        补充自定义间隔, 默认为self.default_delay
        :param sequence: 输入操作列表，如 ['单击', '单击', 'E']
        """
        is_function_key = [False if ('[' in action) and (']' in action) else True for action in sequence]

        for index in range(len(sequence) - 1, 0, -1):
            if is_function_key[index] and is_function_key[index - 1]:
                sequence.insert(index, f"[{self.default_delay}]")  # 两个功能键之间没有插入间隔时间, 则插入默认时间

        return sequence

    def execute_sequence(self, sequence: list):
        """
        补充自定义间隔后的执行操作序列
        :param sequence: 操作列表，如 ['单击', '单击', 'E']
        """
        for action in sequence:
            action = action.strip()
            if ('[' in action) and (']' in action):
                time.sleep(max([float(action[1:-1]), self.minimum_delay]))  # 时间间隔
            else:
                if '|' in action:  # 有持续时间
                    key, press_duration = action.split('|')
                    press_duration = float(press_duration)
                else:
                    key = action  # 无持续时间
                    press_duration = self.default_press_duration

                if key == '单击':
                    self.mouse_click('left', press_duration)
                elif key == '右击':
                    self.mouse_click('right', press_duration)
                else:
                    self.key_press(key, press_duration)  # 键盘按键


class ConfigManager:
    """配置管理器 - 负责保存和加载配置"""

    @staticmethod
    def save_config(filepath, config_data):
        """
        保存配置到YAML文件
        :param filepath: 文件路径
        :param config_data: 配置字典
        """
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                yaml.dump(config_data, f, allow_unicode=True)
            return True
        except Exception as e:
            print(f"保存配置失败: {e}")
            return False

    @staticmethod
    def load_config(filepath):
        """
        从YAML文件加载配置
        :param filepath: 文件路径
        :return: 配置字典
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
            return config_data if config_data else {}
        except Exception as e:
            print(f"加载配置失败: {e}")
            return {}


class MacroKeyRow(QWidget):
    """单个按键配置行"""

    def __init__(self, trigger_key="", sequence="", parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.init_ui(trigger_key, sequence)

    def init_ui(self, trigger_key, sequence):
        layout = QHBoxLayout()
        layout.setContentsMargins(5, 5, 5, 5)

        # 触发键标签
        label = QLabel("触发键:")
        label.setMinimumWidth(60)
        label.setFont(QFont("Microsoft YaHei", 10))

        # 触发键输入框
        self.trigger_input = QLineEdit()
        self.trigger_input.setPlaceholderText("如: 1, F1, A")
        self.trigger_input.setText(trigger_key)
        self.trigger_input.setMaximumWidth(100)
        self.trigger_input.setFont(QFont("Microsoft YaHei", 9))

        # 箭头标签
        arrow_label = QLabel("→")
        arrow_label.setFont(QFont("Microsoft YaHei", 12))

        # 操作序列标签
        seq_label = QLabel("操作序列:")
        seq_label.setFont(QFont("Microsoft YaHei", 10))

        # 操作序列输入框
        self.sequence_input = QLineEdit()
        self.sequence_input.setPlaceholderText("例如: 单击, 右击, E 或 单击, [0.03], 右击, E 或 [0.03], 单击, 右击, E")
        self.sequence_input.setText(sequence)
        self.sequence_input.setFont(QFont("Microsoft YaHei", 9))

        # 删除按钮
        self.delete_btn = QPushButton("删除")
        self.delete_btn.setMaximumWidth(60)
        self.delete_btn.setFont(QFont("Microsoft YaHei", 9))
        self.delete_btn.clicked.connect(self.delete_self)

        layout.addWidget(label)
        layout.addWidget(self.trigger_input)
        layout.addWidget(arrow_label)
        layout.addWidget(seq_label)
        layout.addWidget(self.sequence_input)
        layout.addWidget(self.delete_btn)

        self.setLayout(layout)

    def get_trigger_key(self):
        """获取触发键"""
        return self.trigger_input.text().strip().lower()

    def get_sequence(self):
        """获取操作序列"""
        text = self.sequence_input.text().strip()
        if not text:
            return []
        return [s.strip() for s in text.split(',')]

    def set_trigger_key(self, key):
        """设置触发键"""
        self.trigger_input.setText(key)

    def set_sequence(self, sequence):
        """设置操作序列"""
        if isinstance(sequence, list):
            self.sequence_input.setText(', '.join(sequence))
        else:
            self.sequence_input.setText(sequence)

    def delete_self(self):
        """删除自己"""
        if self.parent_window:
            self.parent_window.remove_key_row(self)


class MacroToolWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        self.executor = MacroExecutor()
        self.config_manager = ConfigManager()
        self.key_rows = []
        self.is_listening = False  # 监听状态
        self.init_ui()
        self.setup_hotkeys()

    def init_ui(self):
        self.setWindowTitle("连连看")
        self.setGeometry(100, 100, 800, 500)

        # 主窗口部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout()

        # 顶部按钮区域
        button_layout = QHBoxLayout()

        self.load_btn = QPushButton("加载配置")
        self.load_btn.clicked.connect(self.load_config)
        self.load_btn.setFont(QFont("Microsoft YaHei", 10))

        self.save_btn = QPushButton("保存配置")
        self.save_btn.clicked.connect(self.save_config)
        self.save_btn.setFont(QFont("Microsoft YaHei", 10))

        self.add_btn = QPushButton("添加按键")
        self.add_btn.clicked.connect(self.add_key_row)
        self.add_btn.setFont(QFont("Microsoft YaHei", 10))

        # 监听控制按钮
        self.start_listen_btn = QPushButton("开始监听")
        self.start_listen_btn.clicked.connect(self.start_listening)
        self.start_listen_btn.setFont(QFont("Microsoft YaHei", 10))
        self.start_listen_btn.setStyleSheet("background-color: #4CAF50; color: white;")

        self.stop_listen_btn = QPushButton("停止监听")
        self.stop_listen_btn.clicked.connect(self.stop_listening)
        self.stop_listen_btn.setFont(QFont("Microsoft YaHei", 10))
        self.stop_listen_btn.setStyleSheet("background-color: #f44336; color: white;")
        self.stop_listen_btn.setEnabled(False)  # 初始状态禁用

        button_layout.addWidget(self.load_btn)
        button_layout.addWidget(self.save_btn)
        button_layout.addWidget(self.add_btn)
        button_layout.addWidget(self.start_listen_btn)
        button_layout.addWidget(self.stop_listen_btn)
        button_layout.addStretch()

        # 说明标签
        info_label = QLabel("提示1：触发键可以是数字(1-9)、字母(A-Z)或功能键(F1-F12).\n"
                            "提示2：连招键组合仅限于单击、右击、数字(1-9)、字母(A-Z)、SPACE、SHIFT、CTRL、ALT.\n"
                            f"提示3：可通过[秒数]指定时间间隔, 若未指定则默认为{self.executor.default_delay}秒.\n"
                            f"提示4：可通过'按键|描述'指定按键时间, 若未指定则默认为{self.executor.default_press_duration}秒.")
        info_label.setFont(QFont("Microsoft YaHei", 9))
        info_label.setStyleSheet("color: #666; padding: 5px;")

        # 滚动区域 - 包含按键配置
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        self.key_container = QWidget()
        self.key_layout = QVBoxLayout()
        self.key_layout.addStretch()  # 添加弹性空间，让行靠上排列
        self.key_container.setLayout(self.key_layout)

        scroll_area.setWidget(self.key_container)

        # 状态栏
        self.status_label = QLabel("未监听 - 请点击<开始监听>后才能触发连招")
        self.status_label.setFont(QFont("Microsoft YaHei", 9))
        self.status_label.setStyleSheet("padding: 5px; background-color: #ffcccc;")

        # 添加到主布局
        main_layout.addLayout(button_layout)
        main_layout.addWidget(info_label)
        main_layout.addWidget(scroll_area)
        main_layout.addWidget(self.status_label)

        central_widget.setLayout(main_layout)

        # 初始化一个默认按键
        self.add_key_row("1", "单击, 右击, E")

    def add_key_row(self, trigger_key=None, sequence=None):
        """添加按键配置行"""
        # 处理按钮点击信号传递的布尔值
        if not isinstance(trigger_key, str):
            trigger_key = ""
        if not isinstance(sequence, str):
            sequence = ""

        row = MacroKeyRow(trigger_key, sequence, self)
        self.key_rows.append(row)
        # 插入到弹性空间之前
        self.key_layout.insertWidget(self.key_layout.count() - 1, row)

    def remove_key_row(self, row):
        """删除按键配置行"""
        # 至少保留一行
        if len(self.key_rows) <= 1:
            QMessageBox.warning(self, "警告", "至少需要保留一行配置!")
            return

        if row in self.key_rows:
            self.key_rows.remove(row)
            row.deleteLater()
            self.status_label.setText("已删除一行配置")

    def get_key_mappings(self):
        """获取所有按键映射"""
        mappings = {}
        for row in self.key_rows:
            trigger_key = row.get_trigger_key()
            sequence = row.get_sequence()
            if trigger_key and sequence:
                mappings[trigger_key] = sequence
        return mappings

    def setup_hotkeys(self):
        """设置热键监听"""

        def on_key_press(event):
            # 只有在监听状态下才响应按键
            if not self.is_listening:
                return

            key = event.name.lower()
            mappings = self.get_key_mappings()

            if key in mappings:
                sequence = mappings[key]
                self.status_label.setText(f"执行: {key.upper()} → {', '.join(sequence)}")
                sequence = self.executor.add_intervals(sequence)
                self.executor.execute_sequence(sequence)
                self.status_label.setText(f"完成: {key.upper()} | 监听中...")

        keyboard.on_press(on_key_press)

    def start_listening(self):
        """开始监听"""
        self.is_listening = True
        self.start_listen_btn.setEnabled(False)
        self.stop_listen_btn.setEnabled(True)
        self.status_label.setText("监听中 - 按下设置的触发键即可执行连招")
        self.status_label.setStyleSheet("padding: 5px; background-color: #ccffcc;")

    def stop_listening(self):
        """停止监听"""
        self.is_listening = False
        self.start_listen_btn.setEnabled(True)
        self.stop_listen_btn.setEnabled(False)
        self.status_label.setText("未监听 - 请点击<开始监听>后才能触发连招")
        self.status_label.setStyleSheet("padding: 5px; background-color: #ffcccc;")

    def save_config(self):
        """保存配置"""
        filepath, _ = QFileDialog.getSaveFileName(
            self,
            "保存配置文件",
            "",
            "YAML文件 (*.yaml *.yml)"
        )

        if filepath:
            config_data = {}
            for row in self.key_rows:
                trigger_key = row.get_trigger_key()
                sequence = row.get_sequence()
                if trigger_key and sequence:
                    config_data[trigger_key] = sequence

            if config_data:
                if self.config_manager.save_config(filepath, config_data):
                    QMessageBox.information(self, "成功", "配置已保存!")
                    self.status_label.setText(f"配置已保存到: {filepath}")
                else:
                    QMessageBox.critical(self, "错误", "保存配置失败!")
            else:
                QMessageBox.warning(self, "警告", "没有有效的配置可以保存!")

    def load_config(self):
        """加载配置"""
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "加载配置文件",
            "",
            "YAML文件 (*.yaml *.yml)"
        )

        if filepath:
            config_data = self.config_manager.load_config(filepath)

            if config_data:
                # 清空现有配置
                while len(self.key_rows) > 1:
                    row = self.key_rows[0]
                    self.key_rows.remove(row)
                    row.deleteLater()

                # 清空第一行
                if self.key_rows:
                    self.key_rows[0].set_trigger_key("")
                    self.key_rows[0].set_sequence("")

                # 加载新配置
                first = True
                for trigger_key, sequence in config_data.items():
                    if first and self.key_rows:
                        # 使用第一行
                        self.key_rows[0].set_trigger_key(trigger_key)
                        self.key_rows[0].set_sequence(sequence)
                        first = False
                    else:
                        # 添加新行
                        self.add_key_row(trigger_key, ', '.join(sequence) if isinstance(sequence, list) else sequence)

                QMessageBox.information(self, "成功", "配置已加载!")
                self.status_label.setText(f"配置已加载: {filepath}")
            else:
                QMessageBox.warning(self, "警告", "配置文件为空或格式错误!")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MacroToolWindow()
    window.show()
    sys.exit(app.exec())
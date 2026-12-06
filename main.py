import sys
from PySide6.QtWidgets import QApplication

from database import Database
from ui.main_window import MainWindow
from ui.styles import DARK_STYLESHEET


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLESHEET)

    db = Database()
    window = MainWindow(db)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
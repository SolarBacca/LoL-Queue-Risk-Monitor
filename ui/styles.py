# ui/styles.py

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #131519;
    color: #E2E8F0;
    font-family: "Segoe UI", "Inter", "Roboto", sans-serif;
    font-size: 13px;
}

QFrame#Card {
    background-color: #1B1E24;
    border: 1px solid #2A2F3A;
    border-radius: 6px;
}

QLabel#SectionTitle {
    font-size: 12px;
    font-weight: 600;
    color: #94A3B8;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

QLabel#MetricValue {
    font-size: 24px;
    font-weight: 700;
    color: #F8FAFC;
}

QLabel#MetricHigh {
    font-size: 24px;
    font-weight: 700;
    color: #EF4444;
}

QLabel#MetricLow {
    font-size: 24px;
    font-weight: 700;
    color: #F59E0B;
}

QLabel#SubtleText {
    color: #94A3B8;
    font-size: 12px;
}

QLineEdit, QComboBox {
    background-color: #131519;
    border: 1px solid #333945;
    border-radius: 4px;
    padding: 6px 10px;
    color: #F1F5F9;
    selection-background-color: #2563EB;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #3B82F6;
}

QPushButton {
    background-color: #252A34;
    border: 1px solid #333945;
    border-radius: 4px;
    padding: 7px 14px;
    color: #E2E8F0;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #2F3644;
}

QPushButton:disabled {
    color: #64748B;
    background-color: #1B1E24;
}

QPushButton#PrimaryButton {
    background-color: #2563EB;
    border: 1px solid #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #1D4ED8;
}

QPushButton#DangerButton {
    background-color: transparent;
    border: 1px solid #7F1D1D;
    color: #FCA5A5;
}

QPushButton#DangerButton:hover {
    background-color: #7F1D1D;
    color: #FFFFFF;
}

QTabWidget::pane {
    border: 1px solid #2A2F3A;
    background-color: #1B1E24;
    border-radius: 4px;
}

QTabBar::tab {
    background-color: #131519;
    color: #94A3B8;
    border: 1px solid #2A2F3A;
    border-bottom: none;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}

QTabBar::tab:selected {
    background-color: #1B1E24;
    color: #F8FAFC;
    font-weight: 600;
}

QTableWidget {
    background-color: #1B1E24;
    alternate-background-color: #171A20;
    border: none;
    gridline-color: #262B35;
    selection-background-color: #26344A;
    selection-color: #F8FAFC;
}

QHeaderView::section {
    background-color: #131519;
    color: #94A3B8;
    border: none;
    border-bottom: 1px solid #2A2F3A;
    padding: 8px;
    font-weight: 600;
    text-align: left;
}

QProgressBar {
    background-color: #131519;
    border: 1px solid #2A2F3A;
    border-radius: 3px;
    height: 6px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #3B82F6;
    border-radius: 2px;
}
"""
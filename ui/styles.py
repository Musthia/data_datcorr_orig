def style_combobox_dark():
    return """
    QComboBox {
        background-color: #000000;
        color: #f0f0f0;
        border: 1px solid #3a3a3a;
        border-radius: 4px;
        padding: 6px;
        padding-right: 28px; /* espacio para flecha nativa */
    }

    QComboBox:hover {
        border: 1px solid #555555;
    }

    QComboBox:focus {
        border: 1px solid #3daee9;
    }

    QComboBox::drop-down {
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 26px;
        border-left: 1px solid #333333;
        background-color: #000000;
    }

    QComboBox QAbstractItemView {
        background-color: #000000;
        color: #fbfdfd;
        selection-color: #6fcc7e;
        selection-background-color: #2a2a2a;
        outline: 0;
    }
    """

def style_pushbutton_dark():
    return """ 
    QPushButton {
    background-color: #1a1a1a;
    color: #ecf0f1;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    padding: 6px 12px;
    font-weight: bold;
    font-size: 11px;
    }
    QPushButton:hover {
        background-color: #2a2a2a;
        border-color: #555555;
    }
    QPushButton:pressed {
        background-color: #000000;
        border: 2px solid #3daee9;
    }
    QPushButton:disabled {
        background-color: #1a1a1a;
        color: #555555;
        border: 1px solid #2a2a2a;
    } 
    """

def style_dialog_dark():
    return """
    QDialog {
        background-color: #000000;
    }

    QLabel {
        color: #e0e0e0;
        font-size: 13px;
        background-color: transparent;
    }

    QLineEdit {
        background-color: #101010;
        color: #f0f0f0;
        border: 1px solid #3a3a3a;
        border-radius: 4px;
        padding: 6px;
        selection-background-color: #3daee9;
    }

    QLineEdit:focus {
        border: 1px solid #3daee9;
        background-color: #000000;
    }

    QLineEdit:hover {
        border: 1px solid #555555;
    }

    QPushButton {
        background-color: #1a1a1a;
        color: #ffffff;
        border: 1px solid #3a3a3a;
        border-radius: 4px;
        padding: 8px 14px;
        font-weight: bold;
    }

    QPushButton:hover {
        background-color: #2a2a2a;
        border-color: #555555;
    }

    QPushButton:pressed {
        background-color: #000000;
        border-color: #3daee9;
    }
    """

def style_messagebox_dark():
    return """
    QMessageBox {
        background-color: #000000;
        color: #ffffff;
        font-size: 13px;
    }

    QMessageBox QLabel {
        color: #ffffff;
    }

    QMessageBox QPushButton {
        background-color: #1a1a1a;
        color: #ffffff;
        border: 1px solid #3a3a3a;
        border-radius: 4px;
        padding: 6px 14px;
        min-width: 80px;
    }

    QMessageBox QPushButton:hover {
        background-color: #2a2a2a;
        border-color: #555555;
    }

    QMessageBox QPushButton:pressed {
        background-color: #000000;
        border-color: #3daee9;
    }
    """

def style_lineedit_error():
    return """
    QLineEdit {
        border: 2px solid #d9534f;
        background-color: #3b1f1f;
        color: #ffffff;
    }
    """

def style_lineedit_validation():
    return """
    QLineEdit[error="true"] {
        border: 1px solid #e53935;
        background-color: #3b1f1f;
        color: #ffffff;
    }
    """

# ─── Variantes claras (tema light) ───

def style_combobox_light():
    return """
    QComboBox {
        background-color: #ffffff;
        color: #2d2d2d;
        border: 1px solid #c0c0ba;
        border-radius: 4px;
        padding: 6px;
        padding-right: 28px;
    }
    QComboBox:hover { border: 1px solid #a0a09a; }
    QComboBox:focus { border: 1px solid #2979b9; }
    QComboBox::drop-down {
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 26px;
        border-left: 1px solid #c0c0ba;
        background-color: #e8e8e2;
    }
    QComboBox QAbstractItemView {
        background-color: #ffffff;
        color: #2d2d2d;
        selection-background-color: #d0dde8;
        selection-color: #2d2d2d;
        outline: 0;
    }
    """


def style_pushbutton_light():
    return """
    QPushButton {
        background-color: #e0e0da;
        color: #2d2d2d;
        border: 1px solid #c0c0ba;
        border-radius: 4px;
        padding: 6px 12px;
        font-weight: bold;
        font-size: 11px;
    }
    QPushButton:hover { background-color: #d5d5cf; border-color: #a0a09a; }
    QPushButton:pressed { background-color: #c8c8c2; border: 2px solid #2979b9; }
    QPushButton:disabled { background-color: #e8e8e2; color: #a0a0a0; border: 1px solid #d8d8d2; }
    """


def style_dialog_light():
    return """
    QDialog { background-color: #f0f0ea; }
    QLabel { color: #2d2d2d; font-size: 13px; background-color: transparent; }
    QLineEdit {
        background-color: #ffffff;
        color: #2d2d2d;
        border: 1px solid #c0c0ba;
        border-radius: 4px;
        padding: 6px;
        selection-background-color: #2979b9;
    }
    QLineEdit:focus { border: 1px solid #2979b9; }
    QLineEdit:hover { border: 1px solid #a0a09a; }
    QPushButton {
        background-color: #e0e0da;
        color: #2d2d2d;
        border: 1px solid #c0c0ba;
        border-radius: 4px;
        padding: 8px 14px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #d5d5cf; border-color: #a0a09a; }
    QPushButton:pressed { background-color: #c8c8c2; border-color: #2979b9; }
    QGroupBox {
        background-color: #f0f0ea;
        color: #2d2d2d;
        border: 1px solid #d0d0ca;
        border-radius: 6px;
        margin-top: 12px;
        font-weight: bold;
    }
    QGroupBox::title { color: #2d2d2d; }
    QSpinBox {
        background-color: #ffffff;
        color: #2d2d2d;
        border: 1px solid #c0c0ba;
        border-radius: 4px;
        padding: 4px 6px;
    }
    QSpinBox:focus { border: 1px solid #2979b9; }
    QCheckBox { color: #2d2d2d; }
    QCheckBox::indicator { border: 1px solid #c0c0ba; background-color: #ffffff; }
    QCheckBox::indicator:checked { background-color: #2979b9; border: 1px solid #2979b9; }
    QRadioButton { color: #2d2d2d; font-size: 13px; }
    QRadioButton::indicator { width: 14px; height: 14px; border: 1px solid #c0c0ba; border-radius: 7px; background-color: #ffffff; }
    QRadioButton::indicator:checked { background-color: #2979b9; border: 1px solid #2979b9; }
    QComboBox { background-color: #ffffff; color: #2d2d2d; border: 1px solid #c0c0ba; }
    """
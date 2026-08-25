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
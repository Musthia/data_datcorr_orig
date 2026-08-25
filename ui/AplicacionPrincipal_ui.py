# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'AplicacionPrincipal.ui'
##
## Created by: Qt User Interface Compiler version 6.11.2
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QAction, QBrush, QColor, QConicalGradient,
    QCursor, QFont, QFontDatabase, QGradient,
    QIcon, QImage, QKeySequence, QLinearGradient,
    QPainter, QPalette, QPixmap, QRadialGradient,
    QTransform)
from PySide6.QtWidgets import (QApplication, QComboBox, QFrame, QGridLayout,
    QLabel, QLineEdit, QMainWindow, QPushButton,
    QSizePolicy, QSpacerItem, QTabWidget, QToolBox,
    QWidget)

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1026, 825)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(MainWindow.sizePolicy().hasHeightForWidth())
        MainWindow.setSizePolicy(sizePolicy)
        MainWindow.setSizeIncrement(QSize(1, 1))
        MainWindow.setBaseSize(QSize(0, 0))
        palette = QPalette()
        brush = QBrush(QColor(255, 255, 255, 255))
        brush.setStyle(Qt.BrushStyle.SolidPattern)
        palette.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush)
        brush1 = QBrush(QColor(226, 255, 244, 255))
        brush1.setStyle(Qt.BrushStyle.SolidPattern)
        palette.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Button, brush1)
        palette.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Base, brush1)
        palette.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Window, brush1)
        palette.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush)
        palette.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Button, brush1)
        palette.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Base, brush1)
        palette.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Window, brush1)
        palette.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, brush1)
        palette.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, brush1)
        palette.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Window, brush1)
        palette.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ToolTipText, brush)
        MainWindow.setPalette(palette)
        icon = QIcon()
        icon.addFile(u"../../Users/archivodatcorrsa/.designer/img/Escudo.ico", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        MainWindow.setWindowIcon(icon)
        MainWindow.setWindowOpacity(99.000000000000000)
        MainWindow.setStyleSheet(u"\n"
"background-color: rgb(226, 255, 244);")
        self.menu_ayuda = QAction(MainWindow)
        self.menu_ayuda.setObjectName(u"menu_ayuda")
        icon1 = QIcon()
        icon1.addFile(u"../../Users/archivodatcorrsa/visor_viernes/img/whastapp.png", QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        self.menu_ayuda.setIcon(icon1)
        self.actionManejo_de_Usuarios = QAction(MainWindow)
        self.actionManejo_de_Usuarios.setObjectName(u"actionManejo_de_Usuarios")
        self.actionSalir = QAction(MainWindow)
        self.actionSalir.setObjectName(u"actionSalir")
        self.actionSalir.setCheckable(True)
        self.actionVersion_1_0 = QAction(MainWindow)
        self.actionVersion_1_0.setObjectName(u"actionVersion_1_0")
        self.actionImagenes = QAction(MainWindow)
        self.actionImagenes.setObjectName(u"actionImagenes")
        self.actionBase_De_Datos = QAction(MainWindow)
        self.actionBase_De_Datos.setObjectName(u"actionBase_De_Datos")
        self.actionDatcorr = QAction(MainWindow)
        self.actionDatcorr.setObjectName(u"actionDatcorr")
        self.actionDatcorr_2 = QAction(MainWindow)
        self.actionDatcorr_2.setObjectName(u"actionDatcorr_2")
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.centralwidget.setEnabled(True)
        palette1 = QPalette()
        brush2 = QBrush(QColor(0, 0, 0, 255))
        brush2.setStyle(Qt.BrushStyle.SolidPattern)
        palette1.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush2)
        palette1.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Button, brush1)
        palette1.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Text, brush2)
        palette1.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Base, brush1)
        palette1.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Window, brush1)
        palette1.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush2)
        palette1.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Button, brush1)
        palette1.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Text, brush2)
        palette1.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Base, brush1)
        palette1.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Window, brush1)
        palette1.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, brush1)
        palette1.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, brush1)
        palette1.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Window, brush1)
        self.centralwidget.setPalette(palette1)
        font = QFont()
        font.setBold(True)
        self.centralwidget.setFont(font)
        self.gridLayout_2 = QGridLayout(self.centralwidget)
        self.gridLayout_2.setSpacing(2)
        self.gridLayout_2.setContentsMargins(2, 2, 2, 2)
        self.gridLayout_2.setObjectName(u"gridLayout_2")
        self.gridLayout_8 = QGridLayout()
        self.gridLayout_8.setSpacing(2)
        self.gridLayout_8.setObjectName(u"gridLayout_8")
        self.tabwidget_resultados_consulta = QTabWidget(self.centralwidget)
        self.tabwidget_resultados_consulta.setObjectName(u"tabwidget_resultados_consulta")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.tabwidget_resultados_consulta.sizePolicy().hasHeightForWidth())
        self.tabwidget_resultados_consulta.setSizePolicy(sizePolicy1)
        self.tabwidget_resultados_consulta.setMaximumSize(QSize(16777215, 16777215))
        font1 = QFont()
        font1.setFamilies([u"Tahoma"])
        font1.setPointSize(11)
        font1.setBold(True)
        self.tabwidget_resultados_consulta.setFont(font1)
        self.tabwidget_resultados_consulta.setStyleSheet(u"QTabBar::tab {\n"
"    background-color:#dfe6cf;\n"
"    color: black;\n"
"    font-weight: bold;\n"
"    padding: 9px 14px;\n"
"    margin-top: 2px;\n"
"    border-top-left-radius: 38px;\n"
"    border-top-right-radius: 38px;\n"
"    border: 2px solid #1a252f;\n"
"    border-bottom: none;\n"
"}\n"
"\n"
"QTabBar::tab:selected {\n"
"    background-color:#605b78;\n"
"    color: white;\n"
"    margin-top: 0px;\n"
"    border-bottom: 2px solid #34495e;\n"
"}\n"
"background-color: rgb(182, 182, 182);\n"
"")
        self.tabwidget_resultados_consulta.setTabPosition(QTabWidget.TabPosition.North)
        self.tabwidget_resultados_consulta.setTabShape(QTabWidget.TabShape.Triangular)
        self.tabwidget_resultados_consulta.setElideMode(Qt.TextElideMode.ElideLeft)
        self.tabwidget_resultados_consulta.setUsesScrollButtons(False)
        self.tabwidget_resultados_consulta.setDocumentMode(True)
        self.tabwidget_resultados_consulta.setMovable(False)
        self.tabwidget_resultados_consulta.setTabBarAutoHide(False)

        self.gridLayout_8.addWidget(self.tabwidget_resultados_consulta, 0, 0, 1, 1)


        self.gridLayout_2.addLayout(self.gridLayout_8, 23, 1, 1, 7)

        self.line = QFrame(self.centralwidget)
        self.line.setObjectName(u"line")
        self.line.setMinimumSize(QSize(2, 0))
        self.line.setMidLineWidth(11)
        self.line.setFrameShape(QFrame.Shape.HLine)
        self.line.setFrameShadow(QFrame.Shadow.Sunken)

        self.gridLayout_2.addWidget(self.line, 0, 1, 1, 7)

        self.pushButton_exportar_a_excel = QPushButton(self.centralwidget)
        self.pushButton_exportar_a_excel.setObjectName(u"pushButton_exportar_a_excel")
        self.pushButton_exportar_a_excel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pushButton_exportar_a_excel.setStyleSheet(u"QPushButton {\n"
"    background-color:#9b759e;\n"
"    color: #ecf0f1;\n"
"    border: 1px solid #1a252f;\n"
" \n"
"    padding: 6px 12px;\n"
"    font-weight: bold;\n"
"    font-size: 11px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #948d76;     /* tono m\u00e1s claro al pasar el mouse */\n"
"}\n"
"QPushButton:pressed {\n"
"    background-color: #bab9b5;     /* m\u00e1s oscuro al presionar */\n"
"    border: 2px solid #1a252f;\n"
"}\n"
"QPushButton:disabled {\n"
"    background-color: #a7b0b5;\n"
"    color: #dfe4e8;\n"
"    border: 1px solid #95a5a6;\n"
"}")

        self.gridLayout_2.addWidget(self.pushButton_exportar_a_excel, 18, 7, 1, 1)

        self.toolBox = QToolBox(self.centralwidget)
        self.toolBox.setObjectName(u"toolBox")
        sizePolicy1.setHeightForWidth(self.toolBox.sizePolicy().hasHeightForWidth())
        self.toolBox.setSizePolicy(sizePolicy1)
        self.toolBox.setMaximumSize(QSize(16777215, 200))
        self.Cotidiano = QWidget()
        self.Cotidiano.setObjectName(u"Cotidiano")
        self.Cotidiano.setGeometry(QRect(0, 0, 1008, 110))
        self.gridLayout_3 = QGridLayout(self.Cotidiano)
        self.gridLayout_3.setSpacing(2)
        self.gridLayout_3.setContentsMargins(2, 2, 2, 2)
        self.gridLayout_3.setObjectName(u"gridLayout_3")
        self.pushButton_carga_datos = QPushButton(self.Cotidiano)
        self.pushButton_carga_datos.setObjectName(u"pushButton_carga_datos")
        self.pushButton_carga_datos.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pushButton_carga_datos.setStyleSheet(u"QPushButton {\n"
"    background-color: #455a50;\n"
"    color: #ecf0f1;\n"
"    border: 1px solid #1a252f;\n"
" \n"
"    padding: 6px 12px;\n"
"    font-weight: bold;\n"
"    font-size: 11px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #546e7a;     /* tono m\u00e1s claro al pasar el mouse */\n"
"}\n"
"QPushButton:pressed {\n"
"    background-color: #2e4053;     /* m\u00e1s oscuro al presionar */\n"
"    border: 2px solid #1a252f;\n"
"}\n"
"QPushButton:disabled {\n"
"    background-color: #a7b0b5;\n"
"    color: #dfe4e8;\n"
"    border: 1px solid #95a5a6;\n"
"}")

        self.gridLayout_3.addWidget(self.pushButton_carga_datos, 0, 1, 1, 1)

        self.pushButton_consulta_bases = QPushButton(self.Cotidiano)
        self.pushButton_consulta_bases.setObjectName(u"pushButton_consulta_bases")
        self.pushButton_consulta_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pushButton_consulta_bases.setStyleSheet(u"QPushButton {\n"
"    background-color:#9b759e;\n"
"    color: #ecf0f1;\n"
"    border: 1px solid #1a252f;\n"
" \n"
"    padding: 6px 12px;\n"
"    font-weight: bold;\n"
"    font-size: 11px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #948d76;     /* tono m\u00e1s claro al pasar el mouse */\n"
"}\n"
"QPushButton:pressed {\n"
"    background-color: #bab9b5;     /* m\u00e1s oscuro al presionar */\n"
"    border: 2px solid #1a252f;\n"
"}\n"
"QPushButton:disabled {\n"
"    background-color: #a7b0b5;\n"
"    color: #dfe4e8;\n"
"    border: 1px solid #95a5a6;\n"
"}")

        self.gridLayout_3.addWidget(self.pushButton_consulta_bases, 0, 0, 1, 1)

        self.toolBox.addItem(self.Cotidiano, u"Acciones Diarias")
        self.Backups = QWidget()
        self.Backups.setObjectName(u"Backups")
        self.gridLayout_6 = QGridLayout(self.Backups)
        self.gridLayout_6.setSpacing(2)
        self.gridLayout_6.setContentsMargins(2, 2, 2, 2)
        self.gridLayout_6.setObjectName(u"gridLayout_6")
        self.pushButton_respaldar_bases = QPushButton(self.Backups)
        self.pushButton_respaldar_bases.setObjectName(u"pushButton_respaldar_bases")
        self.pushButton_respaldar_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pushButton_respaldar_bases.setStyleSheet(u"QPushButton {\n"
"    background-color: #455a50;\n"
"    color: #ecf0f1;\n"
"    border: 1px solid #1a252f;\n"
" \n"
"    padding: 6px 12px;\n"
"    font-weight: bold;\n"
"    font-size: 11px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #546e7a;     /* tono m\u00e1s claro al pasar el mouse */\n"
"}\n"
"QPushButton:pressed {\n"
"    background-color: #2e4053;     /* m\u00e1s oscuro al presionar */\n"
"    border: 2px solid #1a252f;\n"
"}\n"
"QPushButton:disabled {\n"
"    background-color: #a7b0b5;\n"
"    color: #dfe4e8;\n"
"    border: 1px solid #95a5a6;\n"
"}")

        self.gridLayout_6.addWidget(self.pushButton_respaldar_bases, 0, 1, 1, 1)

        self.pushButton_restaurar_bases = QPushButton(self.Backups)
        self.pushButton_restaurar_bases.setObjectName(u"pushButton_restaurar_bases")
        self.pushButton_restaurar_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pushButton_restaurar_bases.setStyleSheet(u"QPushButton {\n"
"    background-color:#9b759e;\n"
"    color: #ecf0f1;\n"
"    border: 1px solid #1a252f;\n"
" \n"
"    padding: 6px 12px;\n"
"    font-weight: bold;\n"
"    font-size: 11px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #948d76;     /* tono m\u00e1s claro al pasar el mouse */\n"
"}\n"
"QPushButton:pressed {\n"
"    background-color: #bab9b5;     /* m\u00e1s oscuro al presionar */\n"
"    border: 2px solid #1a252f;\n"
"}\n"
"QPushButton:disabled {\n"
"    background-color: #a7b0b5;\n"
"    color: #dfe4e8;\n"
"    border: 1px solid #95a5a6;\n"
"}")

        self.gridLayout_6.addWidget(self.pushButton_restaurar_bases, 0, 2, 1, 1)

        self.toolBox.addItem(self.Backups, u"Backups")
        self.Periodico = QWidget()
        self.Periodico.setObjectName(u"Periodico")
        self.Periodico.setGeometry(QRect(0, 0, 1008, 110))
        self.gridLayout = QGridLayout(self.Periodico)
        self.gridLayout.setSpacing(2)
        self.gridLayout.setContentsMargins(2, 2, 2, 2)
        self.gridLayout.setObjectName(u"gridLayout")
        self.pushButton_estadisticas = QPushButton(self.Periodico)
        self.pushButton_estadisticas.setObjectName(u"pushButton_estadisticas")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy2.setHorizontalStretch(0)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.pushButton_estadisticas.sizePolicy().hasHeightForWidth())
        self.pushButton_estadisticas.setSizePolicy(sizePolicy2)
        self.pushButton_estadisticas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pushButton_estadisticas.setStyleSheet(u"QPushButton {\n"
"    background-color: #455a50;\n"
"    color: #ecf0f1;\n"
"    border: 1px solid #1a252f;\n"
" \n"
"    padding: 6px 12px;\n"
"    font-weight: bold;\n"
"    font-size: 11px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #546e7a;     /* tono m\u00e1s claro al pasar el mouse */\n"
"}\n"
"QPushButton:pressed {\n"
"    background-color: #2e4053;     /* m\u00e1s oscuro al presionar */\n"
"    border: 2px solid #1a252f;\n"
"}\n"
"QPushButton:disabled {\n"
"    background-color: #a7b0b5;\n"
"    color: #dfe4e8;\n"
"    border: 1px solid #95a5a6;\n"
"}")

        self.gridLayout.addWidget(self.pushButton_estadisticas, 0, 0, 1, 1)

        self.pushButton_exportar_a_excel_2 = QPushButton(self.Periodico)
        self.pushButton_exportar_a_excel_2.setObjectName(u"pushButton_exportar_a_excel_2")
        sizePolicy2.setHeightForWidth(self.pushButton_exportar_a_excel_2.sizePolicy().hasHeightForWidth())
        self.pushButton_exportar_a_excel_2.setSizePolicy(sizePolicy2)
        self.pushButton_exportar_a_excel_2.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pushButton_exportar_a_excel_2.setStyleSheet(u"QPushButton {\n"
"    background-color:#9b759e;\n"
"    color: #ecf0f1;\n"
"    border: 1px solid #1a252f;\n"
" \n"
"    padding: 6px 12px;\n"
"    font-weight: bold;\n"
"    font-size: 11px;\n"
"}\n"
"QPushButton:hover {\n"
"    background-color: #948d76;     /* tono m\u00e1s claro al pasar el mouse */\n"
"}\n"
"QPushButton:pressed {\n"
"    background-color: #bab9b5;     /* m\u00e1s oscuro al presionar */\n"
"    border: 2px solid #1a252f;\n"
"}\n"
"QPushButton:disabled {\n"
"    background-color: #a7b0b5;\n"
"    color: #dfe4e8;\n"
"    border: 1px solid #95a5a6;\n"
"}")

        self.gridLayout.addWidget(self.pushButton_exportar_a_excel_2, 0, 1, 1, 1)

        self.horizontalSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.gridLayout.addItem(self.horizontalSpacer, 1, 0, 1, 2)

        self.toolBox.addItem(self.Periodico, u"Aciones Periodica")

        self.gridLayout_2.addWidget(self.toolBox, 10, 1, 1, 7)

        self.combo_bases = QComboBox(self.centralwidget)
        self.combo_bases.setObjectName(u"combo_bases")
        sizePolicy2.setHeightForWidth(self.combo_bases.sizePolicy().hasHeightForWidth())
        self.combo_bases.setSizePolicy(sizePolicy2)
        palette2 = QPalette()
        palette2.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Button, brush1)
        palette2.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Base, brush1)
        palette2.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Window, brush1)
        palette2.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Button, brush1)
        palette2.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Base, brush1)
        palette2.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Window, brush1)
        palette2.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, brush1)
        palette2.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, brush1)
        palette2.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Window, brush1)
        self.combo_bases.setPalette(palette2)
        self.combo_bases.setStyleSheet(u"")

        self.gridLayout_2.addWidget(self.combo_bases, 18, 1, 1, 2)

        self.mi_data_cons = QLabel(self.centralwidget)
        self.mi_data_cons.setObjectName(u"mi_data_cons")
        sizePolicy3 = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        sizePolicy3.setHorizontalStretch(0)
        sizePolicy3.setVerticalStretch(0)
        sizePolicy3.setHeightForWidth(self.mi_data_cons.sizePolicy().hasHeightForWidth())
        self.mi_data_cons.setSizePolicy(sizePolicy3)
        self.mi_data_cons.setMaximumSize(QSize(303, 15))
        palette3 = QPalette()
        palette3.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush2)
        palette3.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Button, brush1)
        palette3.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Text, brush2)
        palette3.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Base, brush1)
        palette3.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Window, brush1)
        palette3.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush2)
        palette3.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Button, brush1)
        palette3.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Text, brush2)
        palette3.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Base, brush1)
        palette3.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Window, brush1)
        palette3.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, brush2)
        palette3.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, brush1)
        palette3.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, brush2)
        palette3.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, brush1)
        palette3.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Window, brush1)
        self.mi_data_cons.setPalette(palette3)
        font2 = QFont()
        font2.setPointSize(12)
        font2.setBold(False)
        self.mi_data_cons.setFont(font2)
        self.mi_data_cons.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.mi_data_cons.setStyleSheet(u"QLabel[subtitulo=\"true\"] {\n"
"background-color: transparent;\n"
"  \n"
"    border-bottom: 1px solid #b0bec5;\n"
"    padding-bottom: 2px;\n"
"}\n"
"")
        self.mi_data_cons.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gridLayout_2.addWidget(self.mi_data_cons, 18, 3, 1, 1)

        self.entry_consultar = QLineEdit(self.centralwidget)
        self.entry_consultar.setObjectName(u"entry_consultar")
        sizePolicy2.setHeightForWidth(self.entry_consultar.sizePolicy().hasHeightForWidth())
        self.entry_consultar.setSizePolicy(sizePolicy2)
        palette4 = QPalette()
        brush3 = QBrush(QColor(26, 37, 47, 255))
        brush3.setStyle(Qt.BrushStyle.SolidPattern)
        palette4.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText, brush3)
        brush4 = QBrush(QColor(207, 216, 220, 255))
        brush4.setStyle(Qt.BrushStyle.SolidPattern)
        palette4.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Button, brush4)
        palette4.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Text, brush3)
        palette4.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.ButtonText, brush3)
        palette4.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Base, brush4)
        palette4.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Window, brush4)
        palette4.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.Shadow, brush)
        brush5 = QBrush(QColor(26, 37, 47, 128))
        brush5.setStyle(Qt.BrushStyle.SolidPattern)
#if QT_VERSION >= QT_VERSION_CHECK(5, 12, 0)
        palette4.setBrush(QPalette.ColorGroup.Active, QPalette.ColorRole.PlaceholderText, brush5)
#endif
        palette4.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.WindowText, brush3)
        palette4.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Button, brush4)
        palette4.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Text, brush3)
        palette4.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.ButtonText, brush3)
        palette4.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Base, brush4)
        palette4.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Window, brush4)
#if QT_VERSION >= QT_VERSION_CHECK(5, 12, 0)
        palette4.setBrush(QPalette.ColorGroup.Inactive, QPalette.ColorRole.PlaceholderText, brush5)
#endif
        palette4.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, brush3)
        palette4.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Button, brush4)
        palette4.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, brush3)
        palette4.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, brush3)
        palette4.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Base, brush4)
        palette4.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Window, brush4)
#if QT_VERSION >= QT_VERSION_CHECK(5, 12, 0)
        palette4.setBrush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.PlaceholderText, brush5)
#endif
        self.entry_consultar.setPalette(palette4)
        font3 = QFont()
        font3.setFamilies([u"Calibri"])
        font3.setPointSize(15)
        font3.setWeight(QFont.Black)
        font3.setItalic(False)
        self.entry_consultar.setFont(font3)
        self.entry_consultar.setFocusPolicy(Qt.FocusPolicy.WheelFocus)
        self.entry_consultar.setAcceptDrops(False)
        self.entry_consultar.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.entry_consultar.setAutoFillBackground(False)
        self.entry_consultar.setStyleSheet(u"QLineEdit {\n"
"    background-color: #cfd8dc;\n"
"    border: 1px solid #455a64;\n"
"\n"
"\n"
"    color: #1a252f;\n"
"\n"
"    /* relieve simulado */\n"
"    border-top-color: #a7b1b7;   /* borde superior m\u00e1s claro */\n"
"    border-left-color: #a7b1b7;  /* borde izquierdo m\u00e1s claro */\n"
"    border-right-color: #2e3d45; /* borde derecho m\u00e1s oscuro */\n"
"    border-bottom-color: #2e3d45;\n"
"}\n"
"\n"
"QLineEdit:focus {\n"
"    background-color: #b0bec5;\n"
"    border: 2px solid #2e4053;\n"
"    color: #0f1419;\n"
"    outline: none;\n"
"}")
        self.entry_consultar.setInputMethodHints(Qt.InputMethodHint.ImhNone)
        self.entry_consultar.setMaxLength(32768)
        self.entry_consultar.setFrame(True)
        self.entry_consultar.setEchoMode(QLineEdit.EchoMode.Normal)
        self.entry_consultar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.entry_consultar.setDragEnabled(True)
        self.entry_consultar.setCursorMoveStyle(Qt.CursorMoveStyle.VisualMoveStyle)

        self.gridLayout_2.addWidget(self.entry_consultar, 18, 4, 1, 3)

        self.line_3 = QFrame(self.centralwidget)
        self.line_3.setObjectName(u"line_3")
        sizePolicy4 = QSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        sizePolicy4.setHorizontalStretch(0)
        sizePolicy4.setVerticalStretch(0)
        sizePolicy4.setHeightForWidth(self.line_3.sizePolicy().hasHeightForWidth())
        self.line_3.setSizePolicy(sizePolicy4)
        self.line_3.setMinimumSize(QSize(0, 10))
        self.line_3.setLineWidth(100)
        self.line_3.setFrameShape(QFrame.Shape.HLine)
        self.line_3.setFrameShadow(QFrame.Shadow.Sunken)

        self.gridLayout_2.addWidget(self.line_3, 19, 1, 1, 7)

        MainWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(MainWindow)

        self.tabwidget_resultados_consulta.setCurrentIndex(-1)
        self.toolBox.setCurrentIndex(2)


        QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"Base de Datos", None))
        self.menu_ayuda.setText(QCoreApplication.translate("MainWindow", u"Datcorr", None))
        self.actionManejo_de_Usuarios.setText(QCoreApplication.translate("MainWindow", u"Manejo de Usuarios", None))
        self.actionSalir.setText(QCoreApplication.translate("MainWindow", u"Salir", None))
        self.actionVersion_1_0.setText(QCoreApplication.translate("MainWindow", u"Version: 1.0", None))
        self.actionImagenes.setText(QCoreApplication.translate("MainWindow", u"Imagenes", None))
        self.actionBase_De_Datos.setText(QCoreApplication.translate("MainWindow", u"Base De Datos", None))
        self.actionDatcorr.setText(QCoreApplication.translate("MainWindow", u"Datcorr", None))
        self.actionDatcorr_2.setText(QCoreApplication.translate("MainWindow", u"Datcorr", None))
#if QT_CONFIG(tooltip)
        self.pushButton_exportar_a_excel.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">Exportar selecci\u00f3n a Excel</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_exportar_a_excel.setText(QCoreApplication.translate("MainWindow", u"Exportar a excel", None))
#if QT_CONFIG(tooltip)
        self.pushButton_carga_datos.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">INICIAR SESION <br/>DE <br/>CARGA DE DATOS</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_carga_datos.setText(QCoreApplication.translate("MainWindow", u"Carga de Datos", None))
#if QT_CONFIG(tooltip)
        self.pushButton_consulta_bases.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">BASE DE<br/>DATOS<br/>DATCORR</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_consulta_bases.setText(QCoreApplication.translate("MainWindow", u"Base de Datos", None))
        self.toolBox.setItemText(self.toolBox.indexOf(self.Cotidiano), QCoreApplication.translate("MainWindow", u"Acciones Diarias", None))
#if QT_CONFIG(tooltip)
        self.toolBox.setItemToolTip(self.toolBox.indexOf(self.Cotidiano), QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">BASES Y CARGAS DE DATOS</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.pushButton_respaldar_bases.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">INICIAR SESION <br/>DE <br/>CARGA DE DATOS</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_respaldar_bases.setText(QCoreApplication.translate("MainWindow", u"Respaldo de Bases", None))
#if QT_CONFIG(tooltip)
        self.pushButton_restaurar_bases.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">BASE DE<br/>DATOS<br/>DATCORR</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_restaurar_bases.setText(QCoreApplication.translate("MainWindow", u"Restaurar Base", None))
        self.toolBox.setItemText(self.toolBox.indexOf(self.Backups), QCoreApplication.translate("MainWindow", u"Backups", None))
#if QT_CONFIG(tooltip)
        self.toolBox.setItemToolTip(self.toolBox.indexOf(self.Backups), QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">RESPALDAR Y RESTAURAR BASES</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.pushButton_estadisticas.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">CREAR ESTADISTICAS </p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_estadisticas.setText(QCoreApplication.translate("MainWindow", u"Estadisticas", None))
#if QT_CONFIG(tooltip)
        self.pushButton_exportar_a_excel_2.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">Crear una nueva </span><span style=\" font-weight:700; text-decoration: underline;\">Plantilla</span><span style=\" font-weight:700;\"/><span style=\" font-weight:700;\">de Carga de Datos</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_exportar_a_excel_2.setText(QCoreApplication.translate("MainWindow", u"Crear Plantilla", None))
        self.toolBox.setItemText(self.toolBox.indexOf(self.Periodico), QCoreApplication.translate("MainWindow", u"Aciones Periodica", None))
#if QT_CONFIG(tooltip)
        self.toolBox.setItemToolTip(self.toolBox.indexOf(self.Periodico), QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">ESTADISTICAS CREAR PLANTILLAS</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.combo_bases.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">SELECCIONAR BASE <br/>DE DATOS</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.mi_data_cons.setText(QCoreApplication.translate("MainWindow", u"Dato de Consulta                           ", None))
#if QT_CONFIG(tooltip)
        self.entry_consultar.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">DATO DE CONSULTA</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.entry_consultar.setText("")
    # retranslateUi


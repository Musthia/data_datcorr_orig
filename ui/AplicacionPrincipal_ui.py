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
    QSizePolicy, QTabWidget, QWidget)

from utils import ruta_recurso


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
        icon = QIcon()
        icon.addFile(ruta_recurso("img/Datcorr.ico"), QSize(), QIcon.Mode.Normal, QIcon.State.Off)
        MainWindow.setWindowIcon(icon)
        MainWindow.setWindowOpacity(99.000000000000000)
        self.menu_ayuda = QAction(MainWindow)
        self.menu_ayuda.setObjectName(u"menu_ayuda")
        icon1 = QIcon()
        icon1.addFile(ruta_recurso("img/Musthia.png"), QSize(), QIcon.Mode.Normal, QIcon.State.Off)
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
        font = QFont()
        font.setBold(True)
        self.centralwidget.setFont(font)
        self.gridLayout_2 = QGridLayout(self.centralwidget)
        self.gridLayout_2.setSpacing(2)
        self.gridLayout_2.setContentsMargins(2, 2, 2, 2)
        self.gridLayout_2.setObjectName(u"gridLayout_2")
        self.pushButton_consulta_bases = QPushButton(self.centralwidget)
        self.pushButton_consulta_bases.setObjectName(u"pushButton_consulta_bases")
        self.pushButton_consulta_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.gridLayout_2.addWidget(self.pushButton_consulta_bases, 19, 3, 1, 1)

        self.mi_data_cons = QLabel(self.centralwidget)
        self.mi_data_cons.setObjectName(u"mi_data_cons")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.mi_data_cons.sizePolicy().hasHeightForWidth())
        self.mi_data_cons.setSizePolicy(sizePolicy1)
        self.mi_data_cons.setMaximumSize(QSize(303, 20))
        font1 = QFont()
        font1.setPointSize(12)
        font1.setBold(False)
        self.mi_data_cons.setFont(font1)
        self.mi_data_cons.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.mi_data_cons.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gridLayout_2.addWidget(self.mi_data_cons, 17, 3, 1, 1)

        self.pushButton_estadisticas = QPushButton(self.centralwidget)
        self.pushButton_estadisticas.setObjectName(u"pushButton_estadisticas")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy2.setHorizontalStretch(0)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.pushButton_estadisticas.sizePolicy().hasHeightForWidth())
        self.pushButton_estadisticas.setSizePolicy(sizePolicy2)
        self.pushButton_estadisticas.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.gridLayout_2.addWidget(self.pushButton_estadisticas, 19, 4, 1, 1)

        self.line = QFrame(self.centralwidget)
        self.line.setObjectName(u"line")
        self.line.setMinimumSize(QSize(2, 0))
        self.line.setMidLineWidth(11)
        self.line.setFrameShape(QFrame.Shape.HLine)
        self.line.setFrameShadow(QFrame.Shadow.Sunken)

        self.gridLayout_2.addWidget(self.line, 0, 1, 1, 7)

        self.pushButton_carga_datos = QPushButton(self.centralwidget)
        self.pushButton_carga_datos.setObjectName(u"pushButton_carga_datos")
        self.pushButton_carga_datos.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.gridLayout_2.addWidget(self.pushButton_carga_datos, 19, 1, 1, 1)

        self.line_3 = QFrame(self.centralwidget)
        self.line_3.setObjectName(u"line_3")
        sizePolicy3 = QSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        sizePolicy3.setHorizontalStretch(0)
        sizePolicy3.setVerticalStretch(0)
        sizePolicy3.setHeightForWidth(self.line_3.sizePolicy().hasHeightForWidth())
        self.line_3.setSizePolicy(sizePolicy3)
        self.line_3.setMinimumSize(QSize(0, 10))
        self.line_3.setLineWidth(100)
        self.line_3.setFrameShape(QFrame.Shape.HLine)
        self.line_3.setFrameShadow(QFrame.Shadow.Sunken)

        self.gridLayout_2.addWidget(self.line_3, 18, 1, 1, 7)

        self.gridLayout_8 = QGridLayout()
        self.gridLayout_8.setSpacing(2)
        self.gridLayout_8.setObjectName(u"gridLayout_8")
        self.tabwidget_resultados_consulta = QTabWidget(self.centralwidget)
        self.tabwidget_resultados_consulta.setObjectName(u"tabwidget_resultados_consulta")
        sizePolicy4 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        sizePolicy4.setHorizontalStretch(0)
        sizePolicy4.setVerticalStretch(0)
        sizePolicy4.setHeightForWidth(self.tabwidget_resultados_consulta.sizePolicy().hasHeightForWidth())
        self.tabwidget_resultados_consulta.setSizePolicy(sizePolicy4)
        self.tabwidget_resultados_consulta.setMaximumSize(QSize(16777215, 16777215))
        font2 = QFont()
        font2.setFamilies([u"Tahoma"])
        font2.setPointSize(11)
        font2.setBold(True)
        self.tabwidget_resultados_consulta.setFont(font2)
        self.tabwidget_resultados_consulta.setTabPosition(QTabWidget.TabPosition.North)
        self.tabwidget_resultados_consulta.setTabShape(QTabWidget.TabShape.Triangular)
        self.tabwidget_resultados_consulta.setElideMode(Qt.TextElideMode.ElideLeft)
        self.tabwidget_resultados_consulta.setUsesScrollButtons(False)
        self.tabwidget_resultados_consulta.setDocumentMode(True)
        self.tabwidget_resultados_consulta.setMovable(False)
        self.tabwidget_resultados_consulta.setTabBarAutoHide(False)

        self.gridLayout_8.addWidget(self.tabwidget_resultados_consulta, 0, 0, 1, 1)


        self.gridLayout_2.addLayout(self.gridLayout_8, 23, 1, 1, 7)

        self.pushButton_restaurar_bases = QPushButton(self.centralwidget)
        self.pushButton_restaurar_bases.setObjectName(u"pushButton_restaurar_bases")
        self.pushButton_restaurar_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.gridLayout_2.addWidget(self.pushButton_restaurar_bases, 19, 6, 1, 1)

        self.combo_bases = QComboBox(self.centralwidget)
        self.combo_bases.setObjectName(u"combo_bases")
        sizePolicy2.setHeightForWidth(self.combo_bases.sizePolicy().hasHeightForWidth())
        self.combo_bases.setSizePolicy(sizePolicy2)

        self.gridLayout_2.addWidget(self.combo_bases, 17, 1, 1, 2)

        self.pushButton_respaldar_bases = QPushButton(self.centralwidget)
        self.pushButton_respaldar_bases.setObjectName(u"pushButton_respaldar_bases")
        self.pushButton_respaldar_bases.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.gridLayout_2.addWidget(self.pushButton_respaldar_bases, 19, 5, 1, 1)

        self.entry_consultar = QLineEdit(self.centralwidget)
        self.entry_consultar.setObjectName(u"entry_consultar")
        sizePolicy2.setHeightForWidth(self.entry_consultar.sizePolicy().hasHeightForWidth())
        self.entry_consultar.setSizePolicy(sizePolicy2)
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
        self.entry_consultar.setInputMethodHints(Qt.InputMethodHint.ImhNone)
        self.entry_consultar.setMaxLength(32768)
        self.entry_consultar.setFrame(True)
        self.entry_consultar.setEchoMode(QLineEdit.EchoMode.Normal)
        self.entry_consultar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.entry_consultar.setDragEnabled(True)
        self.entry_consultar.setCursorMoveStyle(Qt.CursorMoveStyle.VisualMoveStyle)

        self.gridLayout_2.addWidget(self.entry_consultar, 17, 4, 1, 1)

        self.pushButton_exportar_a_excel = QPushButton(self.centralwidget)
        self.pushButton_exportar_a_excel.setObjectName(u"pushButton_exportar_a_excel")
        self.pushButton_exportar_a_excel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self.gridLayout_2.addWidget(self.pushButton_exportar_a_excel, 17, 5, 1, 1)

        MainWindow.setCentralWidget(self.centralwidget)

        self.retranslateUi(MainWindow)

        self.tabwidget_resultados_consulta.setCurrentIndex(-1)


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
        self.pushButton_consulta_bases.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">BASE DE<br/>DATOS<br/>DATCORR</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_consulta_bases.setText(QCoreApplication.translate("MainWindow", u"Base de Datos", None))
        self.mi_data_cons.setText(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">Dato de Consulta</p></body></html>", None))
#if QT_CONFIG(tooltip)
        self.pushButton_estadisticas.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">CREAR ESTADISTICAS </p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_estadisticas.setText(QCoreApplication.translate("MainWindow", u"Estadisticas", None))
#if QT_CONFIG(tooltip)
        self.pushButton_carga_datos.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">INICIAR SESION <br/>DE <br/>CARGA DE DATOS</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_carga_datos.setText(QCoreApplication.translate("MainWindow", u"Carga de Datos", None))
#if QT_CONFIG(tooltip)
        self.pushButton_restaurar_bases.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">BASE DE<br/>DATOS<br/>DATCORR</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_restaurar_bases.setText(QCoreApplication.translate("MainWindow", u"Restaurar Base", None))
#if QT_CONFIG(tooltip)
        self.combo_bases.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">SELECCIONAR BASE <br/>DE DATOS</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.pushButton_respaldar_bases.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">INICIAR SESION <br/>DE <br/>CARGA DE DATOS</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_respaldar_bases.setText(QCoreApplication.translate("MainWindow", u"Respaldo de Bases", None))
#if QT_CONFIG(tooltip)
        self.entry_consultar.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\"><span style=\" font-weight:700;\">DATO DE CONSULTA</span></p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.entry_consultar.setText("")
#if QT_CONFIG(tooltip)
        self.pushButton_exportar_a_excel.setToolTip(QCoreApplication.translate("MainWindow", u"<html><head/><body><p align=\"center\">Exportar selecci\u00f3n a Excel</p></body></html>", None))
#endif // QT_CONFIG(tooltip)
        self.pushButton_exportar_a_excel.setText(QCoreApplication.translate("MainWindow", u"Exportar a excel", None))
    # retranslateUi


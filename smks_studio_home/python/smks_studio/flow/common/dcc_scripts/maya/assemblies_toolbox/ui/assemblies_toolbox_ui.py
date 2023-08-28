# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'assemblies_toolbox.ui'
##
## Created by: Qt User Interface Compiler version 5.14.0
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from qtpy import QtCore, QtGui, QtWidgets


class Ui_MainWindow(object):

    def setupUi(self, MainWindow):
        if MainWindow.objectName():
            MainWindow.setObjectName("MainWindow")
        MainWindow.resize(300, 310)
        MainWindow.setMinimumSize(QtCore.QSize(300, 310))
        MainWindow.setMaximumSize(QtCore.QSize(300, 310))
        self.centralwidget = QtWidgets.QWidget(MainWindow)
        self.centralwidget.setObjectName("centralwidget")
        self.verticalLayout = QtWidgets.QVBoxLayout(self.centralwidget)
        self.verticalLayout.setObjectName("verticalLayout")

        self.l_helpTool = QtWidgets.QLabel(self.centralwidget)
        self.l_helpTool.setObjectName("l_helpTool")
        self.l_warning = QtWidgets.QLabel(self.centralwidget)
        self.l_warning.setObjectName("l_warning")
        self.l_warning.setFont(QtGui.QFont("Times", weight=QtGui.QFont.Bold))

        self.verticalLayout.addWidget(self.l_helpTool)
        self.verticalLayout.addWidget(self.l_warning)

        self.formLayout_2 = QtWidgets.QFormLayout()
        self.formLayout_2.setObjectName("formLayout_2")
        self.l_operateOn = QtWidgets.QLabel(self.centralwidget)
        self.l_operateOn.setObjectName("l_operateOn")

        self.formLayout_2.setWidget(0, QtWidgets.QFormLayout.LabelRole, self.l_operateOn)

        self.horizontalLayout = QtWidgets.QHBoxLayout()
        self.horizontalLayout.setObjectName("horizontalLayout")
        self.rb_selection = QtWidgets.QRadioButton(self.centralwidget)
        self.rb_selection.setObjectName("rb_selection")

        self.horizontalLayout.addWidget(self.rb_selection)

        self.rb_all = QtWidgets.QRadioButton(self.centralwidget)
        self.rb_all.setObjectName("rb_all")

        self.horizontalLayout.addWidget(self.rb_all)


        self.formLayout_2.setLayout(0, QtWidgets.QFormLayout.FieldRole, self.horizontalLayout)


        self.verticalLayout.addLayout(self.formLayout_2)

        self.groupBox_2 = QtWidgets.QGroupBox(self.centralwidget)
        self.groupBox_2.setObjectName("groupBox_2")
        self.verticalLayout_4 = QtWidgets.QVBoxLayout(self.groupBox_2)
        self.verticalLayout_4.setObjectName("verticalLayout_4")
        self.formLayout = QtWidgets.QFormLayout()
        self.formLayout.setObjectName("formLayout")
        self.l_actorType = QtWidgets.QLabel(self.groupBox_2)
        self.l_actorType.setObjectName("l_actorType")

        self.formLayout.setWidget(0, QtWidgets.QFormLayout.LabelRole, self.l_actorType)

        self.cb_actorSwitch = QtWidgets.QComboBox(self.groupBox_2)
        self.cb_actorSwitch.setObjectName("cb_actorSwitch")

        self.formLayout.setWidget(0, QtWidgets.QFormLayout.FieldRole, self.cb_actorSwitch)


        self.verticalLayout_4.addLayout(self.formLayout)

        self.pb_switchActor = QtWidgets.QPushButton(self.groupBox_2)
        self.pb_switchActor.setObjectName("pb_switchActor")

        self.verticalLayout_4.addWidget(self.pb_switchActor)


        self.verticalLayout.addWidget(self.groupBox_2)

        self.groupBox = QtWidgets.QGroupBox(self.centralwidget)
        self.groupBox.setObjectName("groupBox")
        self.verticalLayout_3 = QtWidgets.QVBoxLayout(self.groupBox)
        self.verticalLayout_3.setObjectName("verticalLayout_3")
        self.pb_visibleCtrls = QtWidgets.QPushButton(self.groupBox)
        self.pb_visibleCtrls.setObjectName("pb_visibleCtrls")

        self.verticalLayout_3.addWidget(self.pb_visibleCtrls)

        self.pb_selectability = QtWidgets.QPushButton(self.groupBox)
        self.pb_selectability.setObjectName("pb_selectability")

        self.verticalLayout_3.addWidget(self.pb_selectability)


        self.verticalLayout.addWidget(self.groupBox)

        MainWindow.setCentralWidget(self.centralwidget)
        self.menubar = QtWidgets.QMenuBar(MainWindow)
        self.menubar.setObjectName("menubar")
        self.menubar.setGeometry(QtCore.QRect(0, 0, 300, 21))
        MainWindow.setMenuBar(self.menubar)
        self.statusbar = QtWidgets.QStatusBar(MainWindow)
        self.statusbar.setObjectName("statusbar")
        MainWindow.setStatusBar(self.statusbar)

        self.retranslateUi(MainWindow)

        QtCore.QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        _translate = QtCore.QCoreApplication.translate
        MainWindow.setWindowTitle(_translate("MainWindow", "Actor Manager", None))
        self.l_helpTool.setText(_translate("MainWindow", "Help : select an asset element and choose\n"
                                                         " the new actor you want\n", None))
        self.l_warning.setText(_translate("MainWindow", "WARNING : it must be a reference\n", None))
        self.l_operateOn.setText(_translate("MainWindow", "Operate on", None))
        self.rb_selection.setText(_translate("MainWindow", "Selection", None))
        self.rb_all.setText(_translate("MainWindow", "All", None))
        self.groupBox_2.setTitle(_translate("MainWindow", "Switch actor", None))
        self.l_actorType.setText(_translate("MainWindow", "Actor type", None))
        self.pb_switchActor.setText(_translate("MainWindow", "Switch actor", None))
        self.groupBox.setTitle(_translate("MainWindow", "Viewport", None))
        self.pb_visibleCtrls.setText(_translate("MainWindow", "Show/hide controlers", None))
        self.pb_selectability.setText(_translate("MainWindow", "Switch shape selectability", None))
    # retranslateUi


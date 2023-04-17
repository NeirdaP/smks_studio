from qtpy import QtWidgets, QtGui, QtCore
from smks_studio.flow.common.action import sanity_check_model as SCModel


class UIColors:

    dark_gray = "#303233"
    mid_gray = "#595C5E"
    light_gray = "#8A8E91"


class UIFonts:

    tree_font = QtGui.QFont()
    tree_font.setPointSize(10)
    tree_font.setBold(True)

    log_font = QtGui.QFont()
    log_font.setPointSize(8)


class SanityUI(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.__init_ui()

    def __init_ui(self):
        self.setWindowTitle("Sanity Checks")
        self.setMinimumSize(300, 500)

        self.sanity_tree_list = SanityTreeList()
        self.run_checks = QtWidgets.QPushButton("Run Checks")

        self.main_layout = QtWidgets.QVBoxLayout()
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.sanity_tree_list)
        self.main_layout.addWidget(self.run_checks)

        self.setLayout(self.main_layout)


class SanityTreeList(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.__init_ui()
        self._populate_tree()

    def __init_ui(self):
        self.tree_list = QtWidgets.QTreeWidget()
        self.tree_list.setHeaderHidden(True)
        self.tree_list.setFont(UIFonts.tree_font)
        self.tree_list.setStyleSheet(
            """
            QTreeView {{
                background-color: {dark};
                border: none;
            }}
            """.format(dark=UIColors.dark_gray)
        )

        self.tree_layout = QtWidgets.QVBoxLayout()
        self.tree_layout.addWidget(self.tree_list)

        self.setLayout(self.tree_layout)

    def _populate_tree(self):

        for category, check_list in SCModel.to_check_list().items():
            category_group = QtWidgets.QTreeWidgetItem(self.tree_list, [category])
            category_group.setCheckState(0, QtCore.Qt.CheckState.Checked)
            category_group.setFlags(category_group.flags()&~QtCore.Qt.ItemIsSelectable)
            for check in check_list:
                for check_name, function_call in check.items():
                    check_group = QtWidgets.QTreeWidgetItem(category_group, [check_name])
                    check_group.setCheckState(0, QtCore.Qt.CheckState.Checked)


# class RunChecks(QtWidgets.QWidget):
#     def __int__(self, parent=None):
#         super().__int__(parent)
#
#         self.__init_ui()
#         self.__init_signal()
#
#     def __init_ui(self):
#         self.run_checks = QtWidgets.QPushButton("Run Checks")
#         self.core_layout.addWidget(self.run_checks)
#
#     def _checks_exec(self):
#         for checkbox, function_call in self.checkbox_items.items():
#             if checkbox.isChecked():
#                 function_call()
#
#     def __init_signal(self):
#         self.run_checks.clicked.connect(self._on_button_clicked)
#
#     def _on_button_clicked(self):
#         self._checks_exec()

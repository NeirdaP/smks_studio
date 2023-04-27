from qtpy import QtWidgets, QtGui, QtCore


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

    def __init__(self, to_check, parent=None):
        super().__init__(parent)

        self.to_check = to_check

        self.__init_ui()

    def __init_ui(self):
        self.setWindowTitle("Sanity Checks")
        self.setMinimumSize(300, 500)

        self.sanity_tree_list = SanityTreeList(self.to_check)
        self.run_checks = QtWidgets.QPushButton("Run Checks")

        self.main_layout = QtWidgets.QVBoxLayout()
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.sanity_tree_list)
        self.main_layout.addWidget(self.run_checks)

        self.setLayout(self.main_layout)


class SanityTreeList(QtWidgets.QWidget):

    def __init__(self, to_check, parent=None):
        super().__init__(parent)

        self.to_check = to_check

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
        self.checkbox_actor = dict()

        for category, check_list in self.to_check.items():
            category_item = QtWidgets.QTreeWidgetItem(self.tree_list, [category])
            self.tree_list.addTopLevelItem(category_item)

            category_item.setCheckState(0, QtCore.Qt.CheckState.Checked)
            category_item.setFlags(category_item.flags()&~QtCore.Qt.ItemIsSelectable)

            for check in check_list:
                for check_name, function_call in check.items():
                    check_item = QtWidgets.QTreeWidgetItem(category_item, [check_name])
                    check_item.setCheckState(0, QtCore.Qt.CheckState.Checked)
                    category_item.addChild(check_item)

                    self.checkbox_actor[check_item] = function_call

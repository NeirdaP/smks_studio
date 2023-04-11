from qtpy import QtWidgets
from smks_studio.flow.common.action import sanity_check_model as SCModel


class SanityUI(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.__init_ui()

    def __init_ui(self):
        self.core_layout = QtWidgets.QVBoxLayout()
        self.setLayout(self.core_layout)
        self.setWindowTitle("Sanity Checks")
        self.setMinimumSize(300, 500)

        sanity_tree_list = SanityTreeList()
        self.core_layout.addWidget(sanity_tree_list)

        self.run_checks = QtWidgets.QPushButton("Run Checks")
        self.core_layout.addWidget(self.run_checks)


class SanityTreeList(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.__init_ui()

    def __init_ui(self):
        core_layout = QtWidgets.QVBoxLayout()
        self.setLayout(core_layout)

        tree = QtWidgets.QTreeWidget()
        core_layout.addWidget(tree)

    def _populate_tree(self):
        self.checkbox_items = dict()

        for category, check_list in SCModel.to_check_list().items():
            key_group = QtWidgets.QGroupBox(category)
            key_group.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                    QtWidgets.QSizePolicy.Maximum)
            key_group_layout = QtWidgets.QVBoxLayout()

            key_group.setLayout(key_group_layout)
            self.core_layout.addWidget(key_group)

            for check in check_list:
                for check_name, function_call in check.items():
                    check_actor = QtWidgets.QCheckBox(check_name)
                    check_actor.setChecked(True)
                    self.checkbox_items[check_actor] = function_call

                    key_group_layout.addWidget(check_actor)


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

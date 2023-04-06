import shiboken2
from qtpy import QtWidgets
import maya.OpenMayaUI as apiUI
from smks_studio_home.python.smks_studio.flow.common.action import sanity_check_model as SCModel


class SanityChecksUI(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self._construct_ui()
        self.__init_signal()

    def _construct_ui(self):
        core_layout = QtWidgets.QVBoxLayout()
        self.checkbox_items = dict()

        for category, check_list in SCModel.to_check_list().items():
            key_group = QtWidgets.QGroupBox(category)
            key_group.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                    QtWidgets.QSizePolicy.Maximum)
            key_group_layout = QtWidgets.QVBoxLayout()

            key_group.setLayout(key_group_layout)
            core_layout.addWidget(key_group)

            for check in check_list:
                for check_name, function_call in check.items():
                    check_actor = QtWidgets.QCheckBox(check_name)
                    check_actor.setChecked(True)
                    self.checkbox_items[check_actor] = function_call

                    key_group_layout.addWidget(check_actor)

        self.run_checks = QtWidgets.QPushButton("Run Checks")
        core_layout.addWidget(self.run_checks)

        self.setLayout(core_layout)
        self.setWindowTitle("Sanity Checks")

    def _checks_exec(self):
        for checkbox, function_call in self.checkbox_items.items():
            if checkbox.isChecked():
                function_call()

    def __init_signal(self):
        self.run_checks.clicked.connect(self._on_button_clicked)

    def _on_button_clicked(self):
        self._checks_exec()


# def get_maya_window():
#     """
#     Get the main Maya window as a QtWidgets.QMainWindow instance
#     @return: QtWidgets.QMainWindow instance of the top level Maya windows
#     """
#     ptr = apiUI.MQtUtil.mainWindow()
#     if ptr is not None:
#         return shiboken2.wrapInstance(int(ptr), QtWidgets.QWidget)


# maya_window = get_maya_window()
# window_show = SanityChecksUI(maya_window)
#
# window_show.show()
# window_show.setFixedSize(window_show.size())

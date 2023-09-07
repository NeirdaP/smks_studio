import maya.cmds as cmds

from qtpy import QtWidgets, QtCore, QtGui
from qtpy.QtWidgets import QProgressDialog
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.view import check_view, infos_view
from smks_studio.flow.burrow.sanity_check.view.check_view import UIColors

"""
The main sanity check's window that gather all the different parts together.
"""


class LongOperation(QtCore.QThread):
    """
    Use to long operation
    """
    info = QtCore.Signal(int)  # update on progress

    def __init__(self, parent=None):
        super().__init__(parent)


class MainWindow(MayaQWidgetDockableMixin, QtWidgets.QMainWindow):
    TOOL_NAME = "Sanity Check"

    def __init__(self, sanity_check_model, parent=None):
        self.delete_workspace_control(self.TOOL_NAME + "WorkspaceControl")

        super().__init__(parent=parent)

        self.sanity_check_model = sanity_check_model

        self.long_operation = None
        self.progress_dialog = None

        self.setObjectName(self.TOOL_NAME)
        self.setWindowTitle(self.TOOL_NAME)
        self.setMinimumSize(500, 500)

        self._init_widgets()
        self._build_ui()
        self._init_signals()

    @classmethod
    def delete_workspace_control(cls, control):
        if cmds.workspaceControl(control, q=True, exists=True):
            cmds.workspaceControl(control, e=True, close=True)
            cmds.deleteUI(control, control=True)

    def _init_widgets(self):
        self.main_widget = QtWidgets.QWidget()
        self.main_layout = QtWidgets.QVBoxLayout(self.main_widget)

        self.body_parts = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.infos_view = infos_view.InfosView(self.sanity_check_model)
        self.check_view = check_view.CheckView(self.sanity_check_model, self.infos_view)

    def _build_ui(self):
        self.setCentralWidget(self.main_widget)

        self.body_parts.addWidget(self.check_view)
        self.body_parts.addWidget(self.infos_view)

        self.main_layout.addWidget(self.body_parts)

    def _init_signals(self):
        self.check_view.run_all_button.clicked.connect(self.check)

    @QtCore.Slot(bool)
    def check(self, ok=False):
        """
        Launch of sanity checks
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        with utils.excluded_from_context():
            number_of_sanity_check = self.check_view.tree.get_number_of_checked()
            if number_of_sanity_check > 0:
                if self.long_operation is None or not self.long_operation.isRunning():
                    # Initialize progress dialog
                    self.progress_dialog = QProgressDialog("Checks in progress...", None, 0,
                                                           number_of_sanity_check, self)
                    self.progress_dialog.setWindowModality(QtCore.Qt.WindowModal)
                    self.progress_dialog.show()
                    self.progress_dialog.setValue(0)
                    # Initialize thread
                    self.long_operation = LongOperation()
                    self.long_operation.info.connect(self.progression)
                    self.run_all_action()

    @QtCore.Slot(int)
    def progression(self, i):
        """
        Refresh progression
        """
        self.progress_dialog.setValue(i)
        QtCore.QCoreApplication.processEvents()  # force refresh

    @QtCore.Slot(str)
    def refresh_name(self, name):
        """
        Refresh check name
        """
        self.progress_dialog.setLabelText(str(name) + " processing ...")
        QtCore.QCoreApplication.processEvents()  # force refresh

    def run_all_action(self):
        index = 0
        for check_object, check_widget in self.check_view.tree.checks_objects.items():
            if check_widget.checkState(0) == self.check_view.tree.checked:
                self.refresh_name(check_object.name)
                index = index + 1
                check_object.run_function(self.sanity_check_model.set_list)
                if check_object.result.state == State.VALID:
                    check_widget.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.green)))
                    check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                elif check_object.result.state == State.WARNING:
                    check_widget.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.orange)))
                    check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                elif check_object.result.state == State.BLOCKING:
                    check_widget.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.dark_red)))
                    check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                else:
                    check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor(UIColors.light_gray)))
                self.progression(index)




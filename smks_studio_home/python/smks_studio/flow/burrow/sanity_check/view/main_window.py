import maya.cmds as cmds

from qtpy import QtWidgets, QtCore
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from smks_studio.flow.burrow.sanity_check.view import check_view, infos_view

"""
The main sanity check's window that gather all the different parts together.
"""


class MainWindow(MayaQWidgetDockableMixin, QtWidgets.QMainWindow):
    TOOL_NAME = "Sanity Check"

    def __init__(self, sanity_check_model, parent=None):
        self.delete_workspace_control(self.TOOL_NAME + "WorkspaceControl")

        super().__init__(parent=parent)

        self.sanity_check_model = sanity_check_model

        self.setObjectName(self.TOOL_NAME)
        self.setWindowTitle(self.TOOL_NAME)
        self.setMinimumSize(500, 500)

        self._init_widgets()
        self._build_ui()

    @classmethod
    def delete_workspace_control(cls, control):
        if cmds.workspaceControl(control, q=True, exists=True):
            cmds.workspaceControl(control, e=True, close=True)
            cmds.deleteUI(control, control=True)

    def _init_widgets(self):
        self.main_widget = QtWidgets.QWidget()
        self.main_layout = QtWidgets.QVBoxLayout(self.main_widget)

        self.body_parts = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.infos_view = infos_view.InfosView()
        self.check_view = check_view.CheckView(self.sanity_check_model, self.infos_view)

    def _build_ui(self):
        self.setCentralWidget(self.main_widget)

        self.body_parts.addWidget(self.check_view)
        self.body_parts.addWidget(self.infos_view)

        self.main_layout.addWidget(self.body_parts)

import maya.cmds as cmds
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

from qtpy import QtWidgets, QtCore
from qtpy.QtWidgets import QMessageBox
from smks_studio.flow.burrow.sanity_check.view.style import icons


class MayaErrorPopUp(QMessageBox):

    def __init__(self, text):
        super().__init__()
        self.setWindowTitle("Error Maya")
        self.setText(text)
        self.exec_()


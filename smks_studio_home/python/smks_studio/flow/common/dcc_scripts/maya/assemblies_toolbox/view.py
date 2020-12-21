## coding: utf-8

__author__ = 'PHILIPART Boris'
__maintainer__ = 'PHILIPART Boris'
__email__ = 'boris.prt@gmail.com'

import sys

from PySide2 import QtCore, QtGui, QtWidgets
from .ui import assemblies_toolbox_ui as main_ui_py_file
from . import maya_functions as mf

reload(main_ui_py_file)
reload(mf)


class ViewInterface(QtWidgets.QMainWindow, main_ui_py_file.Ui_MainWindow):

    ################################################################################
    def __init__(self, parent=None, name=None):
        QtWidgets.QMainWindow.__init__(self, parent)

        # Default
        self.setupUi(self)

        self.events = {}

        self.pb_actor_gpu.clicked.connect(self.switch_to_actor_gpu)
        self.pb_actor_layout.clicked.connect(self.switch_to_actor_layout)
        """
        self.pb_convertToAssemblies.clicked.connect(self.assembliesConversionProcess)
        self.pb_modelingMode.clicked.connect(self.modelingModeClicked)

        self.updateWithModifications.clicked.connect(self.updateAssetWithModifications)
        self.validateModifications.clicked.connect(self.validateAssetModifications)

        self.pb_setCurrent.clicked.connect(self.setCurrentAsModeling)

        # self.ass_version.setText(version.get())

        self.pb_modelingMode.setEnabled(False)
        self.updateWithModifications.setEnabled(False)
        self.validateModifications.setEnabled(False)
        self.pb_setCurrent.setEnabled(False)
        """

    def switch_to_actor_gpu(self):
        assemblySelection = mf.get_selection()
        curveSelection = mf.get_selection(returnType='curve')

        mf.switch_assembly(assemblySelection, actor='ACTOR_GPU')
        mf.activate_override(assemblySelection)
        mf.switch_selectability(assemblySelection, is_selectable=False)

        mf.switch_viewport_visibility(curveSelection, state=False)


    def switch_to_actor_layout(self):
        assemblySelection = mf.get_selection()
        curveSelection = mf.get_selection(returnType='curve')

        mf.switch_assembly(assemblySelection, actor='ACTOR_LAYOUT')
        mf.activate_override(assemblySelection)
        mf.switch_selectability(assemblySelection, is_selectable=False)

        mf.switch_viewport_visibility(curveSelection, state=True)

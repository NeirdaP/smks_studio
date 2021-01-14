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

        self.rb_selection.setChecked(True)

        self.cb_actorSwitch.addItems(["", "GPU", "Layout", "Anim"])
        self.pb_switchActor.clicked.connect(self.switch_actor)

        self.pb_visibleCtrls.clicked.connect(self.switch_visibility)
        self.pb_selectability.clicked.connect(self.switch_selectability)

    def switch_actor(self):
        actor = self.cb_actorSwitch.currentText()
        is_selection = self.rb_selection.isChecked()

        if not actor:
            raise ValueError("Please choose an actor")

        for ref in mf.get_reference(selection=is_selection):
            mf.replace_reference(ref, actor=actor)

        # curveSelection, shapeSelection = mf.get_selection(all=is_selection)

        # mf.activate_override(shapeSelection)
        # mf.switch_selectability(shapeSelection, is_selectable=False)

        # mf.switch_viewport_visibility(curveSelection, state=False)

    def switch_visibility(self):
        get_all = self.rb_all.isChecked()
        shape_selection, curve_selection = mf.get_selection(all=get_all)

        mf.switch_viewport_visibility(curve_selection)

    def switch_selectability(self):
        get_all = self.rb_all.isChecked()
        shape_selection, curve_selection = mf.get_selection(all=get_all)

        mf.switch_selectability(shape_selection)

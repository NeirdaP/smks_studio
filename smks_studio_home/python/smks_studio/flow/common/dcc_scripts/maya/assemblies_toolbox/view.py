## coding: utf-8

__author__ = 'PHILIPART Boris'
__maintainer__ = 'PHILIPART Boris and DURAND Zoe'
__email__ = 'boris.prt@gmail.com'

import sys

from qtpy import QtWidgets, QtCore
from .ui import assemblies_toolbox_ui as main_ui_py_file
from . import maya_functions as mf

from .controller import AssemblyController


class ViewInterface(QtWidgets.QMainWindow, main_ui_py_file.Ui_MainWindow):

    ################################################################################
    def __init__(self, controller, parent=None, name=None):
        """
        :param (AssemblyController) controller:
        :param parent:
        :param name:
        """
        QtWidgets.QMainWindow.__init__(self, parent)

        # Default
        self.setupUi(self)

        self.events = {}
        self.controller = controller

        self.rb_selection.setChecked(True)

        # actors_scroll = QtWidgets.QScrollArea()
        # for actor in controller.get_actors_namespaces():
        #     # add actor line

        self.cb_actorSwitch.addItems([""] + controller.available_actors_type())
        self.pb_switchActor.clicked.connect(self.switch_actor)

        self.pb_visibleCtrls.clicked.connect(self.switch_visibility)
        self.pb_selectability.clicked.connect(self.switch_selectability)

        self.rb_selection.toggled.connect(self.switch_select_help_text)

    def switch_actor(self):
        from maya import cmds

        actor = self.cb_actorSwitch.currentText()
        is_selection = self.rb_selection.isChecked()

        if not actor:
            return

        errors = []
        for ref in mf.get_reference(selection=is_selection):
            namespace = cmds.referenceQuery(ref, namespace=True)
            available_actors = self.controller.available_actors_types_for(namespace)
            try:
                if actor in available_actors:
                    self.controller.switch_actor(ref, namespace, actor)
                else:
                    errors.append("Cannot find this actor for %s" % namespace)
            except Exception as e:
                errors.append("Error when changing actor %s: %s" % (namespace, str(e)))
        if errors:
            mf.error_message_box("Error", '\n'.join(errors))

    def switch_visibility(self):
        get_all = self.rb_all.isChecked()
        shape_selection, curve_selection = mf.get_selection(all=get_all)

        mf.switch_viewport_visibility(curve_selection)

    def switch_selectability(self):
        get_all = self.rb_all.isChecked()
        shape_selection, curve_selection = mf.get_selection(all=get_all)

        mf.switch_selectability(shape_selection)

    def switch_select_help_text(self):
        _translate = QtCore.QCoreApplication.translate
        if self.rb_selection.isChecked():
            self.l_helpTool.setText(_translate("MainWindow", "Help : select an asset element and choose\n"
                                                             " the new actor you want\n", None))
            self.l_warning.setText(_translate("MainWindow", "WARNING : it must be a reference \n", None))
        else:
            self.l_helpTool.setText(_translate("MainWindow", "Help : choose the new actor you want\n", None))
            self.l_warning.setText(_translate("MainWindow", "WARNING : every assets will change\n", None))

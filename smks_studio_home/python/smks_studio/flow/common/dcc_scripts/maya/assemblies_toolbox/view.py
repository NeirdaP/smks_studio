## coding: utf-8

__author__ = 'PHILIPART Boris'
__maintainer__ = 'PHILIPART Boris and DURAND Zoe'
__email__ = 'boris.prt@gmail.com'

import logging
import sys

from qtpy import QtWidgets, QtCore
from .controller import AssemblyController


class ViewInterface(QtWidgets.QDialog):

    ################################################################################
    def __init__(self, controller, parent=None):
        """
        :param AssemblyController controller:
        :param QWidgets.QWidget parent:
        """
        import maya.OpenMaya as OpenMaya

        super(ViewInterface, self).__init__(parent)

        self._main_layout = QtWidgets.QVBoxLayout()
        self.help_label = QtWidgets.QLabel()
        # self.l_warning = QtWidgets.QLabel(self.centralwidget)
        # self._form_layout = QtWidgets.QFormLayout(self)
        # self.l_operateOn = QtWidgets.QLabel(self.centralwidget)
        # self.horizontalLayout = QtWidgets.QHBoxLayout()
        self.selection_choice = QtWidgets.QRadioButton("Selection")
        self.all_choice = QtWidgets.QRadioButton("All")
        self._scope_choices = QtWidgets.QButtonGroup()
        self._scope_choices.addButton(self.selection_choice)
        self._scope_choices.addButton(self.all_choice)

        self.actor_type_group = QtWidgets.QGroupBox()
        self.actor_type_label = QtWidgets.QLabel()
        self.actors_box = QtWidgets.QComboBox()

        self.switch_button = QtWidgets.QPushButton("Switch Actor")

        # Default
        self.setupUi()

        self._selection_callback_id = OpenMaya.MEventMessage.addEventCallback(
            "SelectionChanged", self.update_labels
        )
        self.controller = controller

        self.help_label.setText(
            "<strong>Help:</strong> Select an asset and choose the actor type you want"
        )
        self.selection_choice.setChecked(True)
        self.actors_box.addItems([""] + controller.available_actors_type())
        self._scope_choices.buttonToggled.connect(self.update_labels)
        self.switch_button.clicked.connect(self.switch_actor)
        self.update_labels()

    def __del__(self):
        import maya.OpenMaya as OpenMaya
        OpenMaya.MEventMessage.removeCallback(
            self._selection_callback_id
        )

    def setupUi(self):
        self.setObjectName("Actor Manager")
        self.setWindowTitle("Actor Manager")
        self.setLayout(self._main_layout)

        self._main_layout.addWidget(self.help_label)

        layout = QtWidgets.QHBoxLayout()
        self._main_layout.addLayout(layout)

        layout.addWidget(QtWidgets.QLabel("Operate On:"))
        layout.addStretch()
        layout.addWidget(self.selection_choice)
        layout.addWidget(self.all_choice)

        self._main_layout.addWidget(self.actor_type_group)

        group_layout = QtWidgets.QVBoxLayout()
        self.actor_type_group.setLayout(group_layout)

        layout = QtWidgets.QHBoxLayout()
        group_layout.addLayout(layout)
        layout.addWidget(self.actor_type_label)
        layout.addWidget(self.actors_box)

        group_layout.addWidget(self.switch_button)

    def update_labels(self, *args):
        from .. import utils

        self.actors_box.setEnabled(True)
        if self.selection_choice.isChecked():
            selected_refs = utils.get_reference_of(utils.get_selection())
            if len(selected_refs) > 1:
                self.actor_type_label.setText("{} Assets".format(len(selected_refs)))
            elif selected_refs:
                self.actor_type_label.setText(selected_refs[0][:-2])
            else:
                self.actor_type_label.setText("Nothing selected")
                self.actors_box.setEnabled(False)
        else:
            self.actor_type_label.setText("All Assets")

    def switch_actor(self):
        from maya import cmds
        from .. import utils

        actor = self.actors_box.currentText()
        is_selection = self.selection_choice.isChecked()
        selection = []
        if not actor:
            return

        errors = []
        if is_selection:
            selection = utils.get_selection()
            refs = utils.get_reference_of(selection)
        else:
            refs = utils.get_all_references()

        changed = []

        for ref in refs:
            try:
                namespace = cmds.referenceQuery(ref, namespace=True)
            except RuntimeError as e:
                print(ref, e)
                continue
            try:
                available_actors = self.controller.available_actors_types_for(namespace)
            except RuntimeError as e:
                logger = logging.getLogger("kabaret.smks_studio")
                logger.warning("{}, Skipping".format(e))
                continue
            if available_actors:
                try:
                    if actor in available_actors:
                        self.controller.switch_actor(ref, namespace, actor)
                        changed.append(ref)
                    else:
                        errors.append("Cannot find this actor for %s" % namespace)
                except Exception as e:
                    errors.append("Error when changing actor %s: %s" % (namespace, str(e)))
            else:
                print("No actors for {}".format(namespace))
        if selection:
            try:
                cmds.select(selection, r=True)
            except Exception:
                pass
        if errors:
            QtWidgets.QMessageBox.critical(self, "Error", '\n'.join(errors))
        else:
            QtWidgets.QMessageBox.information(
                self, "Success", "{} Actor(s) changed.".format(len(changed))
            )

    def switch_visibility(self):
        get_all = self.all_choice.isChecked()
        shape_selection, curve_selection = maya_functions.get_selection(all=get_all)

        maya_functions.switch_viewport_visibility(curve_selection)

    def switch_selectability(self):
        get_all = self.all_choice.isChecked()
        shape_selection, curve_selection = maya_functions.get_selection(all=get_all)

        maya_functions.switch_selectability(shape_selection)

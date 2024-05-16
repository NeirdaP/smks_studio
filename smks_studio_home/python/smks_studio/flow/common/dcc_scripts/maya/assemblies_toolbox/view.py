## coding: utf-8

__author__ = 'PHILIPART Boris'
__maintainer__ = 'PHILIPART Boris and DURAND Zoe'
__email__ = 'boris.prt@gmail.com'

import logging
import sys

from qtpy import QtWidgets, QtCore
from .controller import AssemblyController
from smks_studio.utils import color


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
        self._main_layout.setSizeConstraint(QtWidgets.QLayout.SetFixedSize)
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

        self.actor_group = QtWidgets.QGroupBox()

        self.actor_label = QtWidgets.QLabel()

        self.actor_type_label = QtWidgets.QLabel("Type")
        self.actor_version_label = QtWidgets.QLabel("Version")

        self.actor_type_label.setAlignment(QtCore.Qt.AlignCenter)
        self.actor_version_label.setAlignment(QtCore.Qt.AlignCenter)

        self.actors_types_combo_box = QtWidgets.QComboBox()
        self.actors_versions_combo_box = QtWidgets.QComboBox()

        self.actors_types_combo_box.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding,
            QtWidgets.QSizePolicy.Expanding
        )

        self.actors_versions_combo_box.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding,
            QtWidgets.QSizePolicy.Expanding
        )

        self.switch_type_button = QtWidgets.QPushButton("Switch")
        self.switch_version_button = QtWidgets.QPushButton("Switch")

        for button in [self.switch_type_button, self.switch_version_button]:
            button.setStyleSheet(
                """
                background-color: {};
                """.format(color.INFO_COLOR)
            )

            button.setSizePolicy(
                QtWidgets.QSizePolicy.Maximum,
                QtWidgets.QSizePolicy.Maximum
            )

        # Default
        self.setup_ui()

        self._selection_callback_id = OpenMaya.MEventMessage.addEventCallback(
            "SelectionChanged", self.update_labels
        )
        self.controller = controller

        self.help_label.setText(
            "<strong>Help:</strong> Select an asset and choose the actor type <br/> and version you want"
        )
        self.help_label.setAlignment(QtCore.Qt.AlignCenter)
        self.selection_choice.setChecked(True)
        self.actors_types_combo_box.addItems(controller.available_actors_types())

        self._scope_choices.buttonToggled.connect(self.update_labels)
        self.switch_type_button.clicked.connect(self.switch_actor_type)
        self.switch_version_button.clicked.connect(self.switch_actor_version)
        self.update_labels()

    def closeEvent(self, event):
        import maya.OpenMaya as OpenMaya
        OpenMaya.MEventMessage.removeCallback(
            self._selection_callback_id
        )
        super().closeEvent(event)

    def setup_ui(self):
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

        self._main_layout.addWidget(self.actor_group)

        group_layout = QtWidgets.QVBoxLayout()
        self.actor_group.setLayout(group_layout)

        grid_layout = QtWidgets.QGridLayout()
        group_layout.addWidget(self.actor_label)
        group_layout.addLayout(grid_layout)
        grid_layout.addWidget(self.actor_type_label, 0, 0)
        grid_layout.addWidget(self.actors_types_combo_box, 0, 1)
        grid_layout.addWidget(self.switch_type_button, 0, 2)

        grid_layout.addWidget(self.actor_version_label, 1, 0)
        grid_layout.addWidget(self.actors_versions_combo_box, 1, 1)
        grid_layout.addWidget(self.switch_version_button, 1, 2)

    def update_labels(self, *args):
        from .. import utils

        self.actors_types_combo_box.setEnabled(True)
        self.actors_versions_combo_box.setEnabled(True)

        if self.selection_choice.isChecked():

            selected_refs = utils.get_reference_of(utils.get_selection())
            if not selected_refs:
                self.actor_label.setText("<font color='orange'><b>Nothing selected</b></font>")
                self.actors_types_combo_box.setEnabled(False)
                self.actors_versions_combo_box.setEnabled(False)
                self.actors_types_combo_box.clear()
                self.actors_versions_combo_box.clear()
            else:
                self.update_types_choices(selected_refs)
                self.update_version_choices(selected_refs)

                if len(selected_refs) > 1:
                    self.actor_label.setText("<b>{} Assets</b>".format(len(selected_refs)))
                elif selected_refs:
                    self.actor_label.setText("<b>{}</b>".format(selected_refs[0][:-2]))

                namespace = utils.cmds.referenceQuery(selected_refs[-1], namespace=True)
                self.actors_types_combo_box.setCurrentText(self.controller.get_actor_type(namespace))
                self.actors_versions_combo_box.setCurrentText(self.controller.get_actor_version(namespace))
        else:
            self.actor_label.setText("<b>All Assets</b>")

    def update_types_choices(self, refs):
        self.actors_types_combo_box.clear()
        self.actors_types_combo_box.addItems(self.controller.available_actors_types())

    def update_version_choices(self, refs):
        from .. import utils
        self.actors_versions_combo_box.clear()
        version_choices = set()

        for ref in refs:
            namespace = utils.cmds.referenceQuery(ref, namespace=True)
            versions = self.controller.available_actors_versions_for(namespace)
            version_choices.update(versions)

        version_choices = [version for version in list(version_choices) if version.startswith("V")]
        self.actors_versions_combo_box.addItems(sorted(version_choices, reverse=True))

    def switch_actor_type(self):
        from maya import cmds
        from .. import utils

        actor = self.actors_types_combo_box.currentText()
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
                        self.controller.switch_actor_type(ref, namespace, actor)
                        changed.append(ref)
                    else:
                        errors.append("Cannot find this actor for %s" % namespace)
                except Exception as e:
                    errors.append("Error when changing actor %s: %s" % (namespace, str(e)))
            else:
                print("No actors for {}".format(namespace))
        if selection:
            try:
                utils.cmds.select(selection, r=True)
            except Exception:
                logger = logging.getLogger("kabaret.smks_studio")
                logger.info("Selection {} does not exist anymore, skipping selection".format(selection))

        if errors:
            QtWidgets.QMessageBox.critical(self, "Error", '\n'.join(errors))
        else:
            QtWidgets.QMessageBox.information(
                self, "Success", "{} Actor(s) changed.".format(len(changed))
            )

    def switch_actor_version(self):
        from maya import cmds
        from .. import utils

        version = self.actors_versions_combo_box.currentText()
        is_selection = self.selection_choice.isChecked()
        selection = []
        if not version:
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
            available_versions = self.controller.available_actors_versions_for(namespace)
            if available_versions:
                try:
                    if version in available_versions:
                        self.controller.switch_actor_version(ref, namespace, version)
                        changed.append(ref)
                    else:
                        errors.append("Cannot find this version for %s" % namespace)
                except Exception as e:
                    errors.append("Error when changing version %s: %s" % (namespace, str(e)))
            else:
                print("No actors for {}".format(namespace))

        if selection:
            try:
                utils.cmds.select(selection, r=True)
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

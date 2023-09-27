import os
import maya.cmds as cmds

from qtpy import QtWidgets, QtCore, QtGui
from qtpy.QtWidgets import QProgressDialog
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

from smks_studio.flow.burrow.sanity_check.view.infos_view import Link
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.view.style import (icons,
                                                             themes)
from smks_studio.flow.burrow.sanity_check.view import (check_view,
                                                       infos_view,
                                                       utils, mutual_widgets)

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
    check_ended = QtCore.Signal()

    def __init__(self, sanity_check_model, parent=None):
        """Main frame of the sanity check's GUI that act like the controller for view stuff.

        :param sanity_check_model: Model that contain all the information about
            check and category objects
        :param parent: Parent of the widget
        """
        self.delete_workspace_control(self.TOOL_NAME + "WorkspaceControl")

        super().__init__(parent=parent)

        self.sanity_check_model = sanity_check_model

        self.long_operation = None
        self.progress_dialog = None
        self._extra_buttons = []

        self.reset_button_state = False

        self.setObjectName(self.TOOL_NAME)
        self.setWindowTitle(self.TOOL_NAME)
        self.setMinimumSize(500, 500)

        self._init_widgets()
        self._build_ui()
        self._init_style_sheet()
        self._init_signals()

    @classmethod
    def delete_workspace_control(cls, control):
        """Detect if any previous instance of the program exists and kills it.

        :param control: ID of the program
        """
        if cmds.workspaceControl(control, q=True, exists=True):
            cmds.workspaceControl(control, e=True, close=True)
            cmds.deleteUI(control, control=True)

    def _init_widgets(self):
        self.spacer_item = QtWidgets.QSpacerItem(0, 10)
        self.main_widget = QtWidgets.QWidget()
        self.main_layout = QtWidgets.QVBoxLayout(self.main_widget)

        self.body_parts = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.infos_view = infos_view.InfosView(self.sanity_check_model)
        self.check_view = check_view.CheckView(self, self.sanity_check_model, self.infos_view)

    def add_extra_button(self, title, callback, icon=""):
        button = mutual_widgets.ButtonModel(title=title, icon=icon)
        self.main_layout.addWidget(button)
        button.clicked.connect(callback)
        return button

    def _build_ui(self):
        self.main_widget.setContentsMargins(0, 0, 0, 0)

        self.setCentralWidget(self.main_widget)

        self.body_parts.addWidget(self.check_view)
        self.body_parts.addWidget(self.infos_view)
        self.body_parts.setSizes([self.body_parts.size().width() * 1.0,
                                  self.body_parts.size().width() * 1.0])

        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.body_parts)

    def _init_style_sheet(self):
        css_style_sheet = "{path}/style/stylesheet.css".format(
            path=os.path.dirname(os.path.realpath(__file__))
        )

        with open(css_style_sheet, "r") as f:
            self.setStyleSheet(f.read())

    def _init_signals(self):
        self.check_view.run_all_button.clicked.connect(self.check)
        self.check_view.tree.currentItemChanged.connect(self.update_view)
        self.check_view.reset_all_button.clicked.connect(self.reset_all_action)
        self.infos_view.auto_fix_button.clicked.connect(self.fix)

    @QtCore.Slot(bool)  # TODO: see if necessary
    def check(self):
        """
        Launch of sanity checks
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils

        with utils.excluded_from_context():
            number_of_sanity_check = self.check_view.tree.get_number_of_checked()

            if number_of_sanity_check > 0:
                if self.long_operation is None or not self.long_operation.isRunning():

                    # Initialize progress dialog
                    self.progress_dialog = QProgressDialog("Checks in progress...", "", 0,
                                                           number_of_sanity_check, self)
                    self.progress_dialog.setWindowModality(QtCore.Qt.WindowModal)
                    self.progress_dialog.show()
                    self.progress_dialog.setValue(0)

                    # Initialize thread
                    self.long_operation = LongOperation()
                    self.long_operation.info.connect(self.progression)

                    self.run_all_action()

            self.reset_button_state = True
            self.update_disable_button_state()
            self.check_ended.emit()

    def update_run_button_state(self):
        status_list = []

        for check_item in self.check_view.tree.checks_objects.values():
            status_list.append(check_item.checkState(0) == utils.WidgetStates.checked())

        self.check_view.run_all_button.setDisabled(not any(status_list))

    def update_disable_button_state(self):
        if self.reset_button_state:
            self.check_view.reset_all_button.setDisabled(False)
        else:
            self.check_view.reset_all_button.setDisabled(True)

    @QtCore.Slot(int)
    def progression(self, i):
        """
        Refresh progression
        """
        self.progress_dialog.setValue(i)
        # force refresh
        QtCore.QCoreApplication.processEvents()

    @QtCore.Slot(str)
    def refresh_name(self, name):
        """
        Refresh check name
        """
        self.progress_dialog.setLabelText(str(name) + " processing ...")
        # force refresh
        QtCore.QCoreApplication.processEvents()

    def run_all_action(self):
        index = 0
        # Run no parent check
        for check in self.sanity_check_model.ordered_checks:
            for check_object, check_item in self.check_view.tree.checks_objects.items():
                if check == check_object and \
                        check_item.checkState(0) == utils.WidgetStates.checked():
                    index = index + 1
                    self.check_action(check_object, check_item)
                    self.progression(index)

    def check_action(self, check_object, check_item):
        self.refresh_name(check_object.name)

        item_icon = check_view.TreeItemWidget(False)

        check_object.run_function(self.sanity_check_model.set_list)

        if check_object.result.state == State.VALID:
            item_icon.set_icon(icons.IconGUI.check_valid())
            check_item.setForeground(0, self.check_view.tree.row_original_foreground)
        elif check_object.result.state == State.WARNING:
            item_icon.set_icon(icons.IconGUI.check_warning())
            check_item.setForeground(0, self.check_view.tree.row_original_foreground)
        elif check_object.result.state == State.BLOCKING:
            item_icon.set_icon(icons.IconGUI.check_blocking())
            check_item.setForeground(0, self.check_view.tree.row_original_foreground)
        else:
            check_item.setForeground(0, QtGui.QBrush(QtGui.QColor(themes.UITheme.light_gray())))

        self.check_view.tree.setItemWidget(check_item, 1, item_icon)

        self.update_view()

    def display_solo_run(self, event):
        """
        Display the run check button for solo check run interaction (CURRENTLY UNUSED)
        :param event: Recorded event
        """
        if self.check_view.tree.hovered_item:
            self.check_view.tree.hovered_item.setText(1, "")

        self.check_view.tree.hovered_item = self.check_view.tree.get_hovered_item(event.pos())
        self.check_view.tree.hovered_item.setText(1, "caca")

    def update_view(self):
        for check_object, check_item in self.check_view.tree.checks_objects.items():
            if self.check_view.tree.currentItem() == check_item:
                self.update_description_check(check_object)

        for category_object, category_item in self.check_view.tree.categories_objects.items():
            if self.check_view.tree.currentItem() == category_item:
                self.update_description_category(category_object)

    def reset_all_action(self):
        for check_object, check_item in self.check_view.tree.checks_objects.items():
            if check_item.checkState(0) == utils.WidgetStates.checked():
                check_object.reset_result()
                self.check_view.tree.removeItemWidget(check_item, 1)
                check_item.setForeground(0, self.check_view.tree.row_original_foreground)
                self.reset_button_state = False
                self.update_disable_button_state()
                self.update_view()

    def update_description_check(self, check):
        self.infos_view.title.setText(check.name)
        self.infos_view.item_description.setText(check.description)
        self.display_rapport_check(check.result)
        self.infos_view.check = check
        self.infos_view.select_all_button.setVisible(False)
        self.infos_view.auto_fix_button.setVisible(False)
        if self.infos_view.check:
            if len(self.infos_view.check.result.found_items) > 0:
                self.infos_view.select_all_button.setVisible(True)
                if self.infos_view.check.has_a_fix():
                    self.infos_view.auto_fix_button.setVisible(True)
                    self.infos_view.auto_fix_button.setEnabled(True)

    def update_description_category(self, category):
        self.infos_view.title.setText(category.name)
        self.infos_view.item_description.setText(category.description)
        self.display_rapport_category(category)
        self.infos_view.select_all_button.setVisible(False)
        self.infos_view.auto_fix_button.setVisible(False)

    def display_rapport_check(self, check_result):
        self.infos_view.rapport.clean()

        check_state_value = QtWidgets.QLabel(check_result.state.value)

        if check_result.state.value == State.VALID.value:
            check_state_value.setProperty("cssProperty", "status_valid")
        elif check_result.state.value == State.WARNING.value:
            check_state_value.setProperty("cssProperty", "status_warning")
        elif check_result.state.value == State.BLOCKING.value:
            check_state_value.setProperty("cssProperty", "status_blocking")
        elif check_result.state.value == State.ERROR.value:
            check_state_value.setProperty("cssProperty", "status_error")

        check_message = QtWidgets.QLabel(check_result.message)
        check_message.setWordWrap(True)

        self.infos_view.rapport.layout.addWidget(check_state_value)
        self.infos_view.rapport.layout.addSpacerItem(self.spacer_item)
        self.infos_view.rapport.layout.addWidget(check_message)
        self.infos_view.rapport.layout.addSpacerItem(self.spacer_item)
        for item in check_result.found_items:
            self.infos_view.rapport.layout.addWidget(
                Link(self.infos_view.rapport.select_item, item, self.infos_view))
        self.infos_view.rapport.setLayout(self.infos_view.rapport.layout)
        self.infos_view.rapport.layout.addStretch(1)

    def display_rapport_category(self, category):
        self.infos_view.rapport.clean()
        results_dict = category.get_result_dict()
        nb_result = 0
        for name, result in results_dict.items():
            if result:
                if nb_result == 0:
                    category_message = QtWidgets.QLabel("Summary of checks status:")
                    self.infos_view.rapport.layout.addWidget(category_message)
                    self.infos_view.rapport.layout.addSpacerItem(self.spacer_item)
                    nb_result = nb_result+1
                line_widget = QtWidgets.QWidget()
                line_layout = QtWidgets.QHBoxLayout()
                status_message = QtWidgets.QLabel(str(result.value))

                if result.value == State.VALID.value:
                    status_message.setProperty("cssProperty", "status_valid")
                elif result.value == State.WARNING.value:
                    status_message.setProperty("cssProperty", "status_warning")
                elif result.value == State.BLOCKING.value:
                    status_message.setProperty("cssProperty", "status_blocking")
                elif result.value == State.ERROR.value:
                    status_message.setProperty("cssProperty", "status_error")

                line_layout.addWidget(Link(self.check_view.tree.selected_item, name, self))
                line_layout.addWidget(status_message)
                line_widget.setLayout(line_layout)
                self.infos_view.rapport.layout.addWidget(line_widget)
        self.infos_view.rapport.setLayout(self.infos_view.rapport.layout)
        self.infos_view.rapport.layout.addStretch(1)

    def fix(self):
        self.infos_view.check.run_fix_function(self.sanity_check_model.set_list)
        self.display_rapport_check(self.infos_view.check.result)
        self.infos_view.auto_fix_button.setEnabled(False)

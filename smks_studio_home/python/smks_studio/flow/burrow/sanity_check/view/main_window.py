import os
import math

from qtpy import QtWidgets, QtCore
from qtpy.QtWidgets import QProgressDialog

from smks_studio.flow.burrow.sanity_check.view.infos_view import Link
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.view import (
    check_view, infos_view, mutual_widgets, utils
)

try:
    import maya.cmds as cmds
    from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
except ImportError:
    cmds = MayaQWidgetDockableMixin = None

"""The main sanity check's window that gather all the different parts together."""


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
        self.reset_button_state = False

        self.total_active_checks = None
        self.valid_checks = None

        self.setObjectName(self.TOOL_NAME)
        self.setWindowTitle(self.TOOL_NAME)
        self.setMinimumSize(500, 500)
        self.vertical_item_space = 10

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
        self.main_widget = QtWidgets.QWidget()
        self.main_layout = QtWidgets.QVBoxLayout(self.main_widget)

        self.body_parts = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.infos_view = infos_view.InfosView(self.sanity_check_model)
        self.check_view = check_view.CheckView(self, self.sanity_check_model, self.infos_view)

        self.publish_region = PublishArea(
            "Publish Area",
            self.valid_checks,
            self.total_active_checks
        )

    def _build_ui(self):
        self.setCentralWidget(self.main_widget)

        self.publish_region.setVisible(False)

        self.body_parts.addWidget(self.check_view)
        self.body_parts.addWidget(self.infos_view)
        self.body_parts.setStretchFactor(1, 1)
        self.body_parts.setSizes([self.body_parts.size().width() * 0.5,
                                  self.body_parts.size().width() * 1.0])
        self.body_parts.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding,
            QtWidgets.QSizePolicy.Expanding
        )

        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.body_parts)
        self.main_layout.addWidget(self.publish_region)

    def _init_style_sheet(self):
        css_style_sheet = "{path}/style/stylesheet.css".format(
            path=os.path.dirname(os.path.realpath(__file__))
        )

        with open(css_style_sheet, "r", encoding="utf-8") as f:
            self.setStyleSheet(f.read())

    def _init_signals(self):
        self.check_view.run_all_button.clicked.connect(self.check)
        self.check_view.tree.currentItemChanged.connect(self.update_current_item_view)
        self.check_view.reset_all_button.clicked.connect(self.reset_all_action)
        self.infos_view.auto_fix_button.clicked.connect(self.fix)
        self.check_view.reset_initial_state_button.clicked.connect(self.reset_initial_state)

        for item in self.check_view.tree.checks_objects:
            item.check_item_widget.checkbox_item.stateChanged.connect(
                self.update_reset_initial_state_button_state
            )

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
                    self.progress_dialog = QProgressDialog("Checks in progress...", "cancel", 0,
                                                           number_of_sanity_check, self)
                    self.progress_dialog.setCancelButton(None)
                    self.progress_dialog.setWindowModality(QtCore.Qt.WindowModal)
                    self.progress_dialog.show()
                    self.progress_dialog.setValue(0)

                    # Initialize thread
                    self.long_operation = LongOperation()
                    self.long_operation.info.connect(self.progression)

                    self.run_all_action()

            self.reset_button_state = True
            self.update_reset_button_state()

            number_of_valid_checks = self.check_view.result_per_status()
            self.publish_region.update_score(
                len(number_of_valid_checks.get(State.VALID.value)),
                number_of_sanity_check
            )

            self.check_ended.emit()

    def update_run_button_state(self):
        status_list = []

        for check_item in self.check_view.tree.checks_objects:
            status_list.append(check_item.is_checked())

        self.check_view.run_all_button.setDisabled(not any(status_list))

    def update_reset_button_state(self):
        self.check_view.reset_all_button.setDisabled(not self.reset_button_state)

    def update_reset_initial_state_button_state(self):
        state_list = []

        for item in self.check_view.tree.checks_objects:
            current_state = item.check_item_widget.checkbox_item.checkState()
            initial_state = item.check.initial_state
            state_list.append(current_state == initial_state)

        with utils.block_method_signals(self):
            self.check_view.reset_initial_state_button.setEnabled(not all(state_list))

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
            if self.check_view.tree.get_check_object(check).is_checked():
                index = index + 1

                self.check_action(self.check_view.tree.get_check_object(check))
                self.progression(index)

        self.update_checked_category_view()

    def check_action(self, check_object):
        self.refresh_name(check_object.get_name())
        check_object.check.run_function(self.sanity_check_model.set_list)
        check_object.update_check_icon()
        self.update_checked_check_view()

    def display_solo_run(self, event):
        """
        Display the run check button for solo check run interaction (CURRENTLY UNUSED)
        :param event: Recorded event
        """
        if self.check_view.tree.hovered_item:
            self.check_view.tree.hovered_item.setText(1, "")

        self.check_view.tree.hovered_item = self.check_view.tree.get_hovered_item(event.pos())
        self.check_view.tree.hovered_item.setText(1, "caca")

    def update_checked_check_view(self):
        current_item = self.check_view.tree.currentItem()
        for check_object in self.check_view.tree.checks_objects:
            if check_object.is_checked() and current_item == check_object.tree_widget:
                self.update_description_check(check_object.check)
                return

    def update_checked_category_view(self):
        current_item = self.check_view.tree.currentItem()
        for category_object in self.check_view.tree.categories_objects:
            if current_item == category_object.tree_widget:
                self.update_description_category(category_object.category)
                return

    def update_current_item_view(self):
        current_item = self.check_view.tree.currentItem()
        for check_object in self.check_view.tree.checks_objects:
            if current_item == check_object.tree_widget:
                self.update_description_check(check_object.check)
                return

        for category_object in self.check_view.tree.categories_objects:
            if current_item == category_object.tree_widget:
                self.update_description_category(category_object.category)
                return

    def reset_all_action(self):
        self.check_view.tree.reset_all_action()
        self.reset_button_state = False
        self.update_reset_button_state()
        self.update_checked_check_view()
        self.update_checked_category_view()
        self.publish_region.score_label.setText("")

    def reset_initial_state(self):
        self.check_view.tree.init_checks_states()
        self.check_view.reset_initial_state_button.setDisabled(True)

    def update_description_check(self, check):
        self.infos_view.title.setText(check.name)
        self.infos_view.item_description.setText(check.description)
        self.display_rapport_check(check.result)
        self.infos_view.check = check
        self.infos_view.footer_widget.setVisible(False)
        self.infos_view.select_all_button.setVisible(False)
        self.infos_view.auto_fix_button.setVisible(False)

        if self.infos_view.check:
            if len(self.infos_view.check.result.found_items) > 0:
                self.infos_view.footer_widget.setVisible(True)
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
        self.infos_view.footer_widget.setVisible(False)

        if self.infos_view.check:
            if len(self.infos_view.check.result.found_items) > 0:
                self.infos_view.select_all_button.setVisible(True)

                if self.infos_view.check.has_a_fix():
                    self.infos_view.auto_fix_button.setVisible(True)
                    self.infos_view.auto_fix_button.setEnabled(True)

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
        spacer_item = QtWidgets.QSpacerItem(0, self.vertical_item_space)
        self.infos_view.rapport.layout.addSpacerItem(spacer_item)  # each item should be unique in a layout

        self.infos_view.rapport.layout.addWidget(check_message)

        spacer_item = QtWidgets.QSpacerItem(0, self.vertical_item_space)
        self.infos_view.rapport.layout.addSpacerItem(spacer_item)  # each item should be unique in a layout

        for item in check_result.found_items:
            self.infos_view.rapport.layout.addWidget(
                Link(self.infos_view.rapport.select_item, item, self.infos_view)
            )

        # self.infos_view.rapport.setLayout(self.infos_view.rapport.layout)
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
                    self.infos_view.rapport.layout.addSpacerItem(QtWidgets.QSpacerItem(0, self.vertical_item_space))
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
        check_name = self.infos_view.check.name
        self.check_view.tree.get_check_object_by_name(check_name).update_check_icon()
        self.display_rapport_check(self.infos_view.check.result)
        self.infos_view.auto_fix_button.setEnabled(False)


class PublishArea(QtWidgets.QWidget):

    def __init__(self, header_title, valid_checks, total_active, parent=None):
        """Generate a publish header that display the percentage of valid checks.

        :param str header_title: The title of the header.
        :param int valid_checks: The total number of valid checks.
        :param int total_active: The total number of active checks.
        """
        super().__init__(parent)

        self.header_title = header_title
        self.valid_checks = valid_checks
        self.total_active = total_active

        self._init_widgets()
        self._build_ui()

    def _init_widgets(self):
        self.title_label = QtWidgets.QLabel()
        self.progress_bar = QtWidgets.QProgressBar()
        self.score_label = QtWidgets.QLabel()

        self.header_widget = QtWidgets.QWidget()
        self.header_layout = QtWidgets.QHBoxLayout()

        self.progress_widget = QtWidgets.QWidget()
        self.progress_layout = QtWidgets.QHBoxLayout()

        self.main_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.title_label.setObjectName("title")
        self.title_label.setText(self.header_title)
        self.title_label.setSizePolicy(
            QtWidgets.QSizePolicy.Fixed,
            QtWidgets.QSizePolicy.Fixed
        )

        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)

        self.score_label.setObjectName("description")
        self.score_label.setSizePolicy(
            QtWidgets.QSizePolicy.Fixed,
            QtWidgets.QSizePolicy.Fixed
        )

        self.header_widget.setLayout(self.header_layout)

        self.header_layout.setContentsMargins(5, 5, 5, 0)
        self.header_layout.addWidget(self.title_label)
        self.header_layout.addStretch(1)

        self.progress_widget.setLayout(self.progress_layout)

        self.progress_layout.setContentsMargins(5, 0, 5, 0)
        self.progress_layout.addWidget(self.progress_bar)
        self.progress_layout.addWidget(self.score_label)

        self.main_layout.setContentsMargins(5, 0, 5, 5)
        self.main_layout.addWidget(self.header_widget)
        self.main_layout.addWidget(self.progress_widget)

    def update_score(self, valid_checks, total_active):
        self.valid_checks = valid_checks
        self.total_active = total_active

        self.score_value(self.valid_checks, self.total_active)

    def score_value(self, valid_checks, total_active):
        score_value = "{}/{}".format(valid_checks, total_active)
        progress_value = math.ceil(valid_checks / total_active * 100)

        self.progress_bar.setValue(progress_value)
        self.score_label.setText(score_value)

    def extra_button(self, title, callback, icon=""):
        self.setVisible(True)

        button = mutual_widgets.ButtonModel(title=title, icon=icon)
        self.main_layout.addWidget(button)
        button.clicked.connect(callback)

        return button

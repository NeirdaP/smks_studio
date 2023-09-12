from qtpy import QtWidgets, QtCore, QtGui

from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
from smks_studio.flow.burrow.sanity_check.view.style import icons
from smks_studio.flow.burrow.sanity_check.view import (mutual_widgets,
                                                       utils)

"""
Display the check tree to run and all the check's interactions (selection, run, reset, etc).
"""


class UIColors:
    dark_gray = "#303233"
    mid_gray = "#474A4C"
    light_gray = "#5F6366"
    light_red = "#DF5441"
    dark_red = "#AA3F31"
    green = "#51AA31"
    orange = "#AA7631"
    white = "#FFFFFF"


class CheckView(QtWidgets.QWidget):

    def __init__(self, window, sanity_check_model, infos_view, parent=None):
        super().__init__(parent=parent)

        self.window = window
        self.sanity_check_model = sanity_check_model
        self.infos_view = infos_view

        self._init_widgets()
        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.check_all_button.clicked.connect(self.tree.check_all_action)
        self.uncheck_all_button.clicked.connect(self.tree.uncheck_all_action)
        self.expand_all_button.clicked.connect(self.tree.expand_all_action)
        self.collapse_all_button.clicked.connect(self.tree.collapse_all_action)
        self.reset_all_button.clicked.connect(self.tree.reset_all_action)

    def _init_widgets(self):
        self.tree = TreeModel(self.window, self.sanity_check_model, self.infos_view)

        self.check_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.CHECK_ALL)
        self.uncheck_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.UNCHECK_ALL)
        self.expand_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.EXPAND_ALL)
        self.collapse_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.COLLAPSE_ALL)
        self.reset_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.RESET_ALL)
        self.run_all_button = mutual_widgets.ButtonModel("Run Check(s)",
                                                         icon=icons.IconGUI.RUN_CHECK)

        self.separator_header = mutual_widgets.LineModel()

        self.header_widget = QtWidgets.QWidget()
        self.footer_widget = QtWidgets.QWidget()

        self.header_layout = QtWidgets.QHBoxLayout()
        self.footer_layout = QtWidgets.QHBoxLayout()
        self.main_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.run_all_button.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                          QtWidgets.QSizePolicy.Preferred)

        self.header_layout.addWidget(self.check_all_button)
        self.header_layout.addWidget(self.uncheck_all_button)
        self.header_layout.addWidget(self.separator_header)
        self.header_layout.addWidget(self.expand_all_button)
        self.header_layout.addWidget(self.collapse_all_button)

        self.header_widget.setLayout(self.header_layout)

        self.footer_layout.addWidget(self.reset_all_button)
        self.footer_layout.addWidget(self.run_all_button)

        self.footer_widget.setLayout(self.footer_layout)

        self.main_layout.addWidget(self.header_widget)
        self.main_layout.addWidget(self.tree)
        self.main_layout.addWidget(self.footer_widget)


class TreeModel(QtWidgets.QTreeWidget):

    def __init__(self, window, sanity_check_model, infos_view, parent=None):
        super().__init__(parent=parent)

        self.setObjectName("prout")

        self.window = window
        self.sanity_check_model = sanity_check_model
        self.infos_view = infos_view

        self.categories_objects = {}
        self.checks_objects = {}

        self.unchecked = QtCore.Qt.CheckState.Unchecked
        self.checked = QtCore.Qt.CheckState.Checked

        self.long_operation = None
        self.progress_dialog = None
        self.hovered_item = None

        self.setMouseTracking(True)

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.itemChanged.connect(self._update_checks_states)
        self.currentItemChanged.connect(self.update_view)

    def get_hovered_item(self, cursor_position):
        return self.itemFromIndex(self.indexAt(cursor_position))

    def mouseMoveEvent(self, event):
        self.window.display_solo_run(event)

    def _build_ui(self):
        self.setHeaderHidden(True)
        self.setColumnCount(2)
        self.setAlternatingRowColors(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setStyleSheet(
            """
            QTreeView::item {
                padding: 5px;
            }
            """
        )

        self._populate_model()
        self.resizeColumnToContents(0)

    def _populate_model(self):
        for category in self.sanity_check_model.categories:
            category_item = QtWidgets.QTreeWidgetItem(self, [category.name])
            category_item.setExpanded(True)
            category_item.setFlags(category_item.flags() | QtCore.Qt.ItemIsTristate)

            self.categories_objects[category] = category_item

            for check in category.all_sanity:
                check_item = QtWidgets.QTreeWidgetItem(category_item, [check.name])

                self.checks_objects[check] = check_item

        self._init_checks_states()

    def _init_checks_states(self):
        for check_object, check_item in self.checks_objects.items():
            initial_state = check_object.initial_state
            parent_initial_state = True
            parent_object = self.sanity_check_model.get_parent_object(check_object.name)

            if parent_object is not None:
                parent_initial_state = parent_object.initial_state

            check_state = initial_state and parent_initial_state

            check_item.setCheckState(0, self.checked if check_state else self.unchecked)
            check_item.setDisabled(not parent_initial_state)

    def _update_checks_states(self):
        with utils.block_method_signals(self):
            for check in self.sanity_check_model.ordered_checks:
                if check in self.sanity_check_model.family_tree.keys():
                    for check_object, check_item in self.checks_objects.items():
                        if check == check_object:
                            for child in self.sanity_check_model.family_tree[check]:
                                if self.checks_objects[check].checkState(0) == self.unchecked:
                                    self.checks_objects[child].setCheckState(0, self.unchecked)
                                    self.checks_objects[child].setDisabled(True)
                                else:
                                    self.checks_objects[child].setDisabled(False)

    def update_view(self):
        for check_object, check_item in self.checks_objects.items():
            if self.currentItem() == check_item:
                self.infos_view.update_description_check(check_object)

        for category_object, category_item in self.categories_objects.items():
            if self.currentItem() == category_item:
                self.infos_view.update_description(category_object.name,
                                                   category_object.description,
                                                   SanityCheckResult(State.INIT, "", []))

    def check_all_action(self):
        for check in self.sanity_check_model.ordered_checks:
            for check_object, check_item in self.checks_objects.items():
                if check == check_object:
                    check_item.setCheckState(0, self.checked)

    def uncheck_all_action(self):
        for check_item in self.checks_objects.values():
            check_item.setCheckState(0, self.unchecked)

    def expand_all_action(self):
        for category_item in self.categories_objects.values():
            category_item.setExpanded(True)

    def collapse_all_action(self):
        for category_item in self.categories_objects.values():
            category_item.setExpanded(False)

    def reset_all_action(self):
        for check_object, check_item in self.checks_objects.items():
            if check_item.checkState(0) == self.checked:
                check_object.reset_result()
                self.removeItemWidget(check_item, 1)
                self.update_view()

    def get_number_of_checked(self):
        result = 0
        for check_item in self.checks_objects.values():
            if check_item.checkState(0) == self.checked:
                result = result + 1
        return result


class TreeItemWidget(QtWidgets.QWidget):

    def __init__(self, is_hovered, parent=None):
        super().__init__(parent=parent)

        self.is_hovered = is_hovered

        self._init_widgets()
        self._build_ui()

    def _init_widgets(self):
        if not self.is_hovered:
            self.item_widget = QtWidgets.QLabel()
        else:
            self.item_widget = mutual_widgets.ButtonModel(icon=icons.IconGUI.RUN_CHECK)

        self.main_layout = QtWidgets.QHBoxLayout(self)

    def _build_ui(self):
        if type(self.item_widget) is QtWidgets.QLabel:
            self.item_widget.setAlignment(QtCore.Qt.AlignCenter)

        self.main_layout.addWidget(self.item_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

    def set_icon(self, icon):
        self.item_widget.setPixmap(icon.scaled(12, 12, QtCore.Qt.IgnoreAspectRatio))

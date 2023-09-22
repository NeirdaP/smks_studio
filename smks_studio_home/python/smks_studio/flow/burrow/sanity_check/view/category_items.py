from qtpy import QtWidgets, QtCore
from smks_studio.flow.burrow.sanity_check.view.check_view import CheckState


class CategoryItem:

    def __init__(self, category, tree_category_item_widget, tree_widget):
        self.category = category
        self.tree_category_item_widget = tree_category_item_widget
        self.tree_widget = tree_widget

    def is_check(self):
        return self.tree_category_item_widget.checkbox_state() == CheckState.CHECKED.value

    def get_name(self):
        return self.category.name

    def connect_to(self, function):
        self.tree_category_item_widget.state_category_changed.connect(function)

    def initialize(self, all_check):
        if all_check == len(self.category.all_sanity):
            self.tree_category_item_widget.checkbox_item.setCheckState(CheckState.CHECKED.value)
        elif all_check == 0:
            self.tree_category_item_widget.checkbox_item.setCheckState(CheckState.UNCHECKED.value)
        else:
            self.tree_category_item_widget.checkbox_item.setCheckState(CheckState.PARTIAL.value)

    def get_state(self):
        return self.tree_category_item_widget.checkbox_item.checkState()


class TreeCategoryItemWidget(QtWidgets.QWidget):
    state_category_changed = QtCore.Signal(str)

    def __init__(self, title, parent=None):
        """Define the TreeModel item to be dispatched as check item.

        :param title: Define the actual name of the item
        :type title: str
        :param is_a_check: Define if the element is a check or a category
        :type is_a_check: bool
        """

        super().__init__(parent=parent)

        self.checkbox_item = QtWidgets.QCheckBox()
        self.checkbox_item.setTristate(True)
        self.name = title
        self.checkbox_item.setText(title)

        self.main_layout = QtWidgets.QHBoxLayout(self)

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.checkbox_item.clicked.connect(self.on_state_changed)

    def on_state_changed(self):
        self.state_category_changed.emit(self.name)

    def _build_ui(self):
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.checkbox_item)

    def checkbox_state(self):
        return self.checkbox_item.checkState()

    def force_checkbox_check(self):
        self.checkbox_item.setCheckState(CheckState.CHECKED.value)

    def force_checkbox_partial(self):
        self.checkbox_item.setCheckState(CheckState.PARTIAL.value)

    def force_checkbox_uncheck(self):
        self.checkbox_item.setCheckState(CheckState.UNCHECKED.value)

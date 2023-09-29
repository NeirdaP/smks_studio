from qtpy import QtWidgets, QtCore
from smks_studio.flow.burrow.sanity_check.view.utils import CheckState


class CategoryItem:

    def __init__(self, category, category_item_widget, tree_widget):
        """
        Define the check model use by the view.
           :param category: the category data
           :type category: Category
           :param category_item_widget: Define all visuel elements
           :type category_item_widget: CategoryItemWidget
           :param tree_widget: tree element
           :type tree_widget: QTreeWidgetItem
        """
        self.category = category
        self.category_item_widget = category_item_widget
        self.tree_widget = tree_widget

    def connect_to(self, function):
        """
        Connect category_item_widget to the check_view's function
        """
        self.category_item_widget.state_category_changed.connect(function)

    def initialize(self, all_check):
        """
        Initialize the checkbox
        :param all_check: number of category's check item checked
        :type all_check: int
        """
        if all_check == len(self.category.all_sanity):
            self.category_item_widget.checkbox_item.setCheckState(CheckState.CHECKED.value)
        elif all_check == 0:
            self.category_item_widget.checkbox_item.setCheckState(CheckState.UNCHECKED.value)
        else:
            self.category_item_widget.checkbox_item.setCheckState(CheckState.PARTIAL.value)

    def is_check(self):
        """
        Return if the checkbox is checked
        """
        return self.category_item_widget.checkbox_state() == CheckState.CHECKED.value

    def get_name(self):
        """
        Return Category name
        """
        return self.category.name

    def get_state(self):
        """
        Return the checkbox state
        """
        return self.category_item_widget.checkbox_item.checkState()

    def get_all_sanity(self):
        """
        Return the list of all check of this categaory
        """
        return self.category.all_sanity

    def set_check(self):
        """
        Force checkbox to check
        """
        self.category_item_widget.force_checkbox_check()

    def set_partial(self):
        """
        Force checkbox to partial
        """
        self.category_item_widget.force_checkbox_partial()

    def set_uncheck(self):
        """
        Force checkbox to uncheck
        """
        self.category_item_widget.force_checkbox_uncheck()

    def set_expanded(self, is_expanded):
        """
        Expended or not tree widget
        :param is_expanded:
        :type is_expanded: bool
        """
        self.tree_widget.setExpanded(is_expanded)

    def pass_partial(self, is_check):
        """
        If is_check :
            Force from partial to un check if all enable checkbox are already check
        else :
            Force from uncheck to check if all checkbox are enable
        :param is_check: Define what case is the current case
        :type is_check: bool
        """
        if is_check:
            self.set_uncheck()
        else:
            self.set_check()
        self.category_item_widget.on_state_changed()


class CategoryItemWidget(QtWidgets.QWidget):
    state_category_changed = QtCore.Signal(str)

    def __init__(self, name, parent=None):
        """
        Define all visual elements use in the check line.
        :param name: Define the category name
        :type name: str
        """

        super().__init__(parent=parent)

        self.name = name

        self.checkbox_item = QtWidgets.QCheckBox()
        self.checkbox_item.setTristate(True)
        self.text = QtWidgets.QLabel(name)

        self.main_layout = QtWidgets.QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.checkbox_item)
        self.main_layout.addWidget(self.text)
        self.main_layout.setAlignment(QtCore.Qt.AlignLeft)

        self.checkbox_item.clicked.connect(self.on_state_changed)

    def on_state_changed(self):
        """
        Emits a signal to announce a change for the category
        """
        self.state_category_changed.emit(self.name)

    def checkbox_state(self):
        """
        Return check box state
        """
        return self.checkbox_item.checkState()

    def force_checkbox_check(self):
        """
        Force checkbox to check
        """
        self.checkbox_item.setCheckState(CheckState.CHECKED.value)

    def force_checkbox_partial(self):
        """
        Force checkbox to partial
        """
        self.checkbox_item.setCheckState(CheckState.PARTIAL.value)

    def force_checkbox_uncheck(self):
        """
        Force checkbox to uncheck
        """
        self.checkbox_item.setCheckState(CheckState.UNCHECKED.value)

from qtpy import QtWidgets, QtCore
from smks_studio.flow.burrow.sanity_check.view import (mutual_widgets,
                                                       main_window)

"""
Display all the information about the selected check or category
(output log, item's information, options, etc).
"""


class InfosView(QtWidgets.QWidget):

    def __init__(self, sanity_check_model, parent=None):
        super().__init__(parent=parent)

        self.sanity_check_model = sanity_check_model
        self._init_widgets()
        self._build_ui()
        self.check = None
        self.select_all_button.clicked.connect(self.select_all)
        self.fix_selected_button.clicked.connect(self.fix)

    def _init_widgets(self):
        self.tabs = TabModel()
        self.rapport = RapportTabContentModel()
        self.tabs.addTab(self.rapport, "Rapport")
        self.tabs.addTab(InfosTabContentModel("Not implemented yet."), "Information")

        self.title = TitleModel()
        self.item_description = DescriptionModel("Select a check to see its description.")

        self.select_all_button = mutual_widgets.ButtonModel(icon=main_window.IconGUI.SELECT_ALL)
        self.fix_selected_button = mutual_widgets.ButtonModel("Fix Selected",
                                                              icon=main_window.IconGUI.CHECK_VALID)
        self.select_all_button.setEnabled(False)
        self.fix_selected_button.setEnabled(False)
        self.fix_selected_button.setVisible(False)
        self.fix_selected_button.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                               QtWidgets.QSizePolicy.Preferred)

        self.header_widget = QtWidgets.QWidget()
        self.footer_widget = QtWidgets.QWidget()

        self.header_layout = QtWidgets.QVBoxLayout()
        self.footer_layout = QtWidgets.QHBoxLayout()
        self.main_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.header_layout.addWidget(self.title)
        self.header_layout.addWidget(self.item_description)

        self.header_widget.setLayout(self.header_layout)

        self.title.setAlignment(QtCore.Qt.AlignCenter)

        self.footer_layout.addWidget(self.select_all_button)
        self.footer_layout.addWidget(self.fix_selected_button)

        self.footer_widget.setLayout(self.footer_layout)

        self.main_layout.addWidget(self.header_widget)
        self.main_layout.addWidget(self.tabs)
        self.main_layout.addWidget(self.footer_widget)

    def update_description(self, title, description, result):
        self.title.setText(title)
        self.item_description.setText(description)
        self.rapport.display_rapport(result)

    def update_description_check(self, check):
        self.title.setText(check.name)
        self.item_description.setText(check.description)
        self.rapport.display_rapport(check.result)
        self.check = check
        self.select_all_button.setEnabled(False)
        self.fix_selected_button.setVisible(False)
        if len(self.check.result.found_items) > 0:
            self.select_all_button.setEnabled(True)
            if self.check.has_a_fix():
                self.fix_selected_button.setVisible(True)
                self.fix_selected_button.setEnabled(True)

    def select_all(self):
        import maya.cmds as cmds
        cmds.select(self.check.result.found_items)

    def fix(self):
        self.check.run_fix_function(self.sanity_check_model.set_list)
        self.rapport.display_rapport(self.check.result)
        self.fix_selected_button.setEnabled(False)


class TitleModel(QtWidgets.QLabel):

    def __init__(self, parent=None):
        """Define the title of the visualized check.

        :param text: Define the actual text to display as the title
        :type text: str
        """
        super().__init__(parent=parent)


class DescriptionModel(QtWidgets.QLabel):

    def __init__(self, default_text, parent=None):
        """Define the description of the visualized check.
        """
        super().__init__(parent=parent)

        self.setText(default_text)
        self.setWordWrap(True)


class TabModel(QtWidgets.QTabWidget):

    def __init__(self, parent=None):
        super().__init__(parent=parent)


class RapportTabContentModel(QtWidgets.QWidget):

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.layout = QtWidgets.QVBoxLayout()

    def display_rapport(self, check_result):
        self.clean()
        check_state_value = QtWidgets.QLabel(check_result.state.value)
        check_message = QtWidgets.QLabel(check_result.message)
        check_message.setWordWrap(True)
        self.layout.addWidget(check_state_value)
        self.layout.addWidget(check_message)
        for item in check_result.found_items:
            self.layout.addWidget(Link(self.clickable, item, self))
        self.setLayout(self.layout)

    def clickable(self, name):
        import maya.cmds as cmds
        # Help to select with focus
        cmds.outlinerEditor('outlinerPanel1', edit=True, showSelected=True)
        cmds.select(name)

    def clean(self):
        while True:
            child = self.layout.takeAt(0)
            if not child:
                break
            child.widget().deleteLater()


class InfosTabContentModel(QtWidgets.QTextEdit):

    def __init__(self, text, parent=None):
        super().__init__(parent=parent)
        self.setText(text)


class Link(QtWidgets.QLabel):

    def __init__(self, when_clicked, text, parent=None):
        super().__init__("", parent)
        self.setText("<a href=\".\">" + text.split("|")[-1] + "</a>")
        self.name = text
        self._when_clicked = when_clicked

    def mouseReleaseEvent(self, event):
        self._when_clicked(self.name)

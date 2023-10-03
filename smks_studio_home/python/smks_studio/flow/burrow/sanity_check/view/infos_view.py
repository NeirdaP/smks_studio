from qtpy import QtWidgets, QtCore
from smks_studio.flow.burrow.sanity_check.view import mutual_widgets
from smks_studio.flow.burrow.sanity_check.view.style import (icons,
                                                             fonts)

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

    def _init_widgets(self):
        self.item_font = fonts.FontsGUI()

        self.tabs = TabModel()
        self.tabs.setObjectName("tabs-widget")
        self.rapport = RapportTabContentModel()
        self.rapport.setAttribute(QtCore.Qt.WA_StyledBackground)
        self.rapport_scroll = QtWidgets.QScrollArea()
        self.rapport_scroll.setObjectName("rapport-scrollArea")
        self.rapport_scroll.setFocusPolicy(QtCore.Qt.NoFocus)
        self.rapport_scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        self.rapport_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.rapport_scroll.setWidgetResizable(True)
        self.rapport_scroll.setWidget(self.rapport)

        self.tabs.addTab(self.rapport_scroll, "Rapport")

        self.title = TitleModel()
        self.title.setObjectName("title")
        self.item_description = DescriptionModel("Select a check to see its description.")
        self.item_description.setObjectName("description")
        self.header_spacer = QtWidgets.QSpacerItem(0, 10)

        self.select_all_button = mutual_widgets.ButtonModel("Select All",
                                                            icon=icons.IconGUI.select_all())
        self.auto_fix_button = mutual_widgets.ButtonModel("Auto Fix",
                                                          icon=icons.IconGUI.auto_fix())
        self.select_all_button.setVisible(False)
        self.auto_fix_button.setVisible(False)
        self.auto_fix_button.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                               QtWidgets.QSizePolicy.Preferred)

        self.header_widget = QtWidgets.QWidget()
        self.footer_widget = QtWidgets.QWidget()

        self.header_layout = QtWidgets.QVBoxLayout()
        self.footer_layout = QtWidgets.QVBoxLayout()
        self.main_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.auto_fix_button.setObjectName("fix_button")

        self.tabs.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                QtWidgets.QSizePolicy.Expanding)

        self.title.setAlignment(QtCore.Qt.AlignCenter)

        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.addWidget(self.title)
        self.header_layout.addWidget(self.item_description)
        self.header_layout.addSpacerItem(self.header_spacer)

        self.header_widget.setLayout(self.header_layout)

        self.footer_layout.setContentsMargins(0, 0, 0, 0)
        self.footer_layout.addWidget(self.auto_fix_button)
        self.footer_layout.addWidget(self.select_all_button)

        self.footer_widget.setLayout(self.footer_layout)
        self.footer_widget.setVisible(False)

        self.main_layout.setContentsMargins(0, 5, 5, 5)
        self.main_layout.addWidget(self.header_widget)
        self.main_layout.addWidget(self.tabs)
        self.main_layout.addWidget(self.footer_widget)

    def select_all(self):
        import maya.cmds as cmds
        cmds.select(self.check.result.found_items)

    def selected_item(self, name):
        for check_object, check_item in self.checks_objects.items():
            if check_object.name == name:
                self.setCurrentItem(check_item)


class TitleModel(QtWidgets.QLabel):

    def __init__(self, parent=None):
        """Define the title of the visualized check.
        :param text: Define the actual text to display as the title
        :type text: str
        """
        super().__init__(parent=parent)


class DescriptionModel(QtWidgets.QLabel):

    def __init__(self, default_text, parent=None):
        """
        Define the description of the visualized check.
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

        self._init_widgets()

    def _init_widgets(self):
        self.layout = QtWidgets.QVBoxLayout(self)

    @staticmethod
    def select_item(name):
        """
        Select item by its name in Maya's outliner panel
        """
        import maya.cmds as cmds
        # Help to select with focus
        cmds.outlinerEditor('outlinerPanel1', edit=True, showSelected=True)
        cmds.select(name)
        cmds.select(name)

    def clean(self):
        while True:
            child = self.layout.takeAt(0)
            if not child:
                break

            widget = child.widget()
            if widget:
                widget.deleteLater()


class InfosTabContentModel(QtWidgets.QTextEdit):

    def __init__(self, text, parent=None):
        super().__init__(parent=parent)
        self.setText(text)


class Link(QtWidgets.QLabel):
    """
    Define label like url link (blue, underlined and clickable)
    """

    def __init__(self, when_clicked, text, parent=None):
        super().__init__("", parent)

        self.name = text
        self._when_clicked = when_clicked

        self._build_ui()

    def _build_ui(self):
        self.setText("<a href=\".\">" + self.name.split("|")[-1] + "</a>")
        self.setSizePolicy(QtWidgets.QSizePolicy.Fixed,
                           QtWidgets.QSizePolicy.Fixed)

    def mouseReleaseEvent(self, event):
        """
        Define what happens when user click on link
        """
        self._when_clicked(self.name)

from qtpy import QtWidgets, QtCore
import maya.cmds as cmds
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin


class ButtonModel(QtWidgets.QPushButton):

    def __init__(self, title, parent=None):
        super().__init__(parent)

        self.setText(title)


class TreeModel(QtWidgets.QTreeWidget):

    def __init__(self, parent=None):
        super().__init__(parent)


class CheckView(QtWidgets.QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self._init_widgets()
        self._build_ui()

    def _init_widgets(self):
        self.tree = TreeModel()

        self.check_all_button = ButtonModel("Check All")
        self.uncheck_all_button = ButtonModel("Uncheck All")
        self.reset_all_button = ButtonModel("Reset All")
        self.run_all_button = ButtonModel("Run Check(s)")

        self.check_buttons_widget = QtWidgets.QWidget()
        self.run_buttons_widget = QtWidgets.QWidget()

        self.check_buttons_layout = QtWidgets.QHBoxLayout()
        self.run_buttons_layout = QtWidgets.QHBoxLayout()
        self.check_view_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.check_buttons_layout.addWidget(self.check_all_button)
        self.check_buttons_layout.addWidget(self.uncheck_all_button)

        self.check_buttons_widget.setLayout(self.check_buttons_layout)

        self.run_buttons_layout.addWidget(self.reset_all_button)
        self.run_buttons_layout.addWidget(self.run_all_button)

        self.run_buttons_widget.setLayout(self.run_buttons_layout)

        self.check_view_layout.addWidget(self.check_buttons_widget)
        self.check_view_layout.addWidget(self.tree)
        self.check_view_layout.addWidget(self.run_buttons_widget)


class TitleModel(QtWidgets.QLabel):

    def __init__(self, text, parent=None):
        super().__init__(parent)

        self.setText(text)


class TabModel(QtWidgets.QTabWidget):

    def __init__(self, parent=None):
        super().__init__(parent)


class TabContentModel(QtWidgets.QTextEdit):

    def __init__(self, parent=None):
        super().__init__(parent)


class InfosView(QtWidgets.QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self._init_widgets()
        self._build_ui()

    def _init_widgets(self):
        self.tabs = TabModel()
        self.title = TitleModel("Super Title !")

        self.options_menu_button = ButtonModel("Options")
        self.select_all_button = ButtonModel("Select All")
        self.fix_selected_button = ButtonModel("Fix Selected")

        self.header_widget = QtWidgets.QWidget()
        self.footer_widget = QtWidgets.QWidget()

        self.header_layout = QtWidgets.QHBoxLayout()
        self.footer_layout = QtWidgets.QHBoxLayout()
        self.infos_view_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.header_layout.addWidget(self.title)
        self.header_layout.addWidget(self.options_menu_button)

        self.header_widget.setLayout(self.header_layout)

        self.footer_layout.addWidget(self.select_all_button)
        self.footer_layout.addWidget(self.fix_selected_button)

        self.footer_widget.setLayout(self.footer_layout)

        self.infos_view_layout.addWidget(self.header_widget)
        self.infos_view_layout.addWidget(self.tabs)
        self.infos_view_layout.addWidget(self.footer_widget)


class MainWindow(MayaQWidgetDockableMixin, QtWidgets.QMainWindow):
    TOOL_NAME = "Sanity Check"

    def __init__(self, parent=None):
        self.delete_workspace_control(self.TOOL_NAME + 'WorkspaceControl')

        super().__init__(parent)

        self.setObjectName(self.TOOL_NAME)
        self.setWindowFlags(QtCore.Qt.Window)
        self.setWindowTitle(self.TOOL_NAME)

        self._init_widgets()
        self._build_ui()

    @classmethod
    def delete_workspace_control(cls, control):
        if cmds.workspaceControl(control, q=True, exists=True):
            cmds.workspaceControl(control, e=True, close=True)
            cmds.deleteUI(control, control=True)

    def _init_widgets(self):
        self.main_widget = QtWidgets.QWidget()
        self.main_layout = QtWidgets.QVBoxLayout(self.main_widget)

        self.body_parts = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.check_view = CheckView()
        self.infos_view = InfosView()

    def _build_ui(self):
        self.setCentralWidget(self.main_widget)

        self.body_parts.addWidget(self.check_view)
        self.body_parts.addWidget(self.infos_view)

        self.main_layout.addWidget(self.body_parts)


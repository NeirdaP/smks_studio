
import sys, os
import re

from kabaret.app.ui import gui
from kabaret.app import resources

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses
from smks_studio.resources import font as _

# from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView
from kabaret.app.ui.gui.styles import Style, StylesManager
from kabaret.app.ui.gui.widgets.main_window import MainWindowManager, DockWidget, DockTitleBar
from qtpy import QtWidgets, QtGui, QtCore

from smks_studio._gui import flow_view

class MyStyle(Style):
    '''
    This is to show how to add a style to the app, and make it the default one.
    Beware that a style needs more than this to be readable (tabbed dock window and
    splitters need some luvin'!)

    '''

    STYLE_NAME = 'Kabaret_2_Default'

    def __init__(self):
        super(MyStyle, self).__init__(MyStyle.STYLE_NAME)

    def apply(self, widget=None):
        widget = widget or QtWidgets.QApplication.instance()

        # setup the palette
        palette = QtWidgets.QApplication.palette()
        # A color to indicate a selected item or the current item. By default, the highlight color is Qt.darkBlue.
        palette.setColor(QtGui.QPalette.Highlight, QtGui.QColor(148, 125, 255))
        palette.setColor(QtGui.QPalette.HighlightedText, QtGui.QColor(12, 20, 20))
        palette.setColor(QtGui.QPalette.WindowText, QtGui.QColor(12, 20, 20))
        palette.setColor(QtGui.QPalette.Window, QtGui.QColor(240, 240, 240, 120))
        palette.setColor(QtGui.QPalette.AlternateBase, QtGui.QColor(240, 230, 230))
        palette.setColor(QtGui.QPalette.Text, QtGui.QColor(12, 20, 20))
        palette.setColor(QtGui.QPalette.Base, QtGui.QColor(250, 250, 250))
        palette.setColor(QtGui.QPalette.Dark, QtGui.QColor(110, 110, 110))
        palette.setColor(QtGui.QPalette.Light, QtGui.QColor(255, 230, 238))
        palette.setColor(QtGui.QPalette.Mid, QtGui.QColor(156, 28, 35))
        palette.setColor(QtGui.QPalette.Midlight, QtGui.QColor(215, 180, 195))

        widget.setPalette(palette)

        widget.setStyleSheet(self.getCSS())

        id = QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'ropa-sans'))
        font = QtGui.QFont(QtGui.QFontDatabase.applicationFontFamilies(id)[0], 14)
        widget.setFont(font)

    def getCSS(self):
        this_folder = os.path.dirname(__file__)
        css_file = os.path.join(this_folder, 'default.css')
        with open(css_file, 'r') as r:
            css = r.read()
        return css

    def applyCSS(self, widget):
        css = self.getCSS()
        widget_class = widget.__class__.__name__
        m = re.search("%s\s*([^{}]+{\s*[^{}]+\s*})" % widget_class, css)
        if m is not None:
            widget_css = m.group(1)
            widget.setStyleSheet("QWidget %s" % widget_css)

class Banner(QtWidgets.QToolBar):

    @classmethod
    def view_type_name(cls):
        return 'Banner'

    def __init__(self, session, parent=None):
        super(Banner, self).__init__(parent, QtCore.Qt.Widget)
        self.session = session

        self.setObjectName("banner")
        self.setAutoFillBackground(True)

        icon = resources.get_icon(('icons.gui', 'kabaret_icon'))
        icon_lbl = QtWidgets.QLabel(self)
        icon_lbl.setPixmap(icon.pixmap(50, 50))
        icon_lbl.setMinimumHeight(55)
        self.addWidget(icon_lbl)

        session_lbl = QtWidgets.QLabel(self)
        session_lbl.setText(self.session.session_uid())
        session_lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        sans_font = QtWidgets.QApplication.instance().font()
        sans_font.setPointSize(13)
        session_lbl.setFont(sans_font)
        self.addWidget(session_lbl)

        self.setMinimumHeight(50)
        self.setMovable(False)
        self.setFloatable(False)


class CustomTitleBar(DockTitleBar):

    def __init__(self, main_window_manager, dock, view):
        self.title_lbl = None
        super(CustomTitleBar, self).__init__(main_window_manager, dock, view)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)

    def install_tools(self):
        if not self.installed:
            if self.layout():
                layout = self.layout()
            else:
                layout = QtWidgets.QHBoxLayout(self)

            self.setLayout(layout)
            self.title_lbl = QtWidgets.QLabel(self)
            self.title_lbl.setText(self.parent().windowTitle())
            layout.addWidget(self.title_lbl, alignment=QtCore.Qt.AlignBottom)
            layout.addSpacerItem(QtWidgets.QSpacerItem(35, 35, QtWidgets.QSizePolicy.MinimumExpanding))
            duplicate_btn = QtWidgets.QPushButton()
            duplicate_btn.clicked.connect(self.duplicate_view)
            duplicate_btn.setIcon(resources.get_icon(('icons.gui', 'duplicate')))
            layout.addWidget(duplicate_btn, alignment=QtCore.Qt.AlignBottom)
            self.maximize_butt = QtWidgets.QPushButton()
            self.maximize_butt.clicked.connect(self.toggle_maximized)
            self.maximize_butt.setIcon(resources.get_icon(('icons.gui', 'maximize')))
            layout.addWidget(self.maximize_butt, alignment=QtCore.Qt.AlignBottom)
            close_btn = QtWidgets.QPushButton()
            close_btn.clicked.connect(self.parent().close)
            close_btn.setIcon(resources.get_icon(('icons.gui', 'remove-button')))
            layout.addWidget(close_btn, alignment=QtCore.Qt.AlignBottom)

            layout.setContentsMargins(4, 0, 4, 4)
            layout.setSpacing(0)

            self.installed = True

    def on_view_title_change(self):
        super(CustomTitleBar, self).on_view_title_change()
        if self.title_lbl:
            self.title_lbl.setText(self.parent().windowTitle())

    def uninstall_tools(self):
        if self.installed:
            if self.layout():
                layout = self.layout()
            else:
                layout = QtWidgets.QHBoxLayout(self)
            child = layout.takeAt(0)
            while child:
                layout.removeWidget(child.widget())
                child = layout.takeAt(0)
            self.installed = False

    def sizeHint(self):
        return QtCore.QSize(self.width(), 35)

    def on_floating(self, b):
        if b:
            self.uninstall_tools()
            self.dock.setTitleBarWidget(None)
        else:
            self.dock.setTitleBarWidget(self)
            self.install_tools()

    def duplicate_view(self):
        if self.view:
            self.view.create_view()

    def toggle_maximized(self):
        if self.maximize_butt:
            if self.mwm._maximised_to_restore:
                self.maximize_butt.setIcon(resources.get_icon(('icons.gui', 'maximize')))
                self.mwm.toggle_maximized_dock(self)
            else:
                self.maximize_butt.setIcon(resources.get_icon(('icons.gui', 'minimize')))
                self.mwm.toggle_maximized_dock(self)
            self.maximize_butt.setText("")


class CustomWindowManager(MainWindowManager):

    def _create_dock_widget(self, dock_closed_callback, title, parent, view):
        dock = DockWidget(dock_closed_callback, title, parent)
        tb = CustomTitleBar(self, dock, view)
        dock.setTitleBarWidget(tb)
        dock.setWidget(view)
        return dock


class MyStudioGUISession(gui.KabaretStandaloneGUISession):

    def __init__(self, session_name='Standalone', tick_every_ms=10):
        super(MyStudioGUISession, self).__init__(session_name, tick_every_ms)

    def create_window_manager(self):
        return CustomWindowManager.create_window(self)

    def register_view_types(self):
        mw = self.main_window_manager.main_window

        style = MyStyle()
        StylesManager.get().apply_style(MyStyle.STYLE_NAME)
        style.apply(mw)

        banner = Banner(session, mw)
        mw.addToolBar(banner)

        type_name = self.main_window_manager.register_view_type(flow_view.SmksFlowView)
        self.main_window_manager.add_view(type_name)


if __name__ == '__main__':
    argv = sys.argv[1:]  # get ride of first args wich is script filename
    session_name, host, port, cluster_name, db, password, remaining_args = MyStudioGUISession.parse_command_line_args(
        argv
    )
    session = MyStudioGUISession(session_name=session_name)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()
    session.close()

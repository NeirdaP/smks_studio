
import sys, os
import logging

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
from kabaret.script_view import ScriptView

class MyStyle(Style):
    '''
    This is to show how to add a style to the app, and make it the default one.
    Beware that a style needs more than this to be readable (tabbed dock window and
    splitters need some luvin'!)
    '''

    STYLE_NAME = 'Kabaret_2_Default'

    def __init__(self):
        super(MyStyle, self).__init__(MyStyle.STYLE_NAME)
        self.targets = set()

    def apply(self, widget=None):
        widget = widget or QtWidgets.QApplication.instance()

        settings = QtCore.QSettings()

        if settings.value('style', ''):
            QtWidgets.QApplication.setStyle(QtWidgets.QStyleFactory.create(settings.value('style')))

        settings.beginGroup('colors')

        # setup the palette
        palette = QtWidgets.QApplication.palette()
        # A color to indicate a selected item or the current item. By default, the highlight color is Qt.darkBlue.
        palette.setColor(QtGui.QPalette.Highlight, settings.value('highlight', QtGui.QColor(148, 125, 255)))
        palette.setColor(QtGui.QPalette.HighlightedText, settings.value('highlighted_text', QtGui.QColor(12, 20, 20)))
        palette.setColor(QtGui.QPalette.WindowText, settings.value('window_text', QtGui.QColor(12, 20, 20)))
        palette.setColor(QtGui.QPalette.Window, settings.value('window', QtGui.QColor(240, 240, 240)))
        palette.setColor(QtGui.QPalette.Text, settings.value('text', QtGui.QColor(12, 20, 20)))
        palette.setColor(QtGui.QPalette.Base, settings.value('base', QtGui.QColor(250, 250, 250)))
        palette.setColor(QtGui.QPalette.Dark, settings.value('dark', QtGui.QColor(158, 147, 150)))
        palette.setColor(QtGui.QPalette.Light, settings.value('light', QtGui.QColor(255, 230, 238)))
        palette.setColor(QtGui.QPalette.Mid, settings.value('mid', QtGui.QColor(156, 28, 35)))
        palette.setColor(QtGui.QPalette.Midlight, settings.value('midlight', QtGui.QColor(225, 210, 215)))
        palette.setColor(QtGui.QPalette.Button, settings.value('button', QtGui.QColor(225, 220, 225)))
        palette.setColor(QtGui.QPalette.ButtonText, settings.value('button_text', QtGui.QColor(12, 20, 20)))

        settings.endGroup()

        widget.setPalette(palette)

        if widget is QtWidgets.QApplication.instance():
            self.apply_css(widget, self.get_css())

        QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'cooper-hewitt'))
        QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'exo-2-0'))
        QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'neris'))
        QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'inconsolata'))
        id = QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'ropa-sans'))
        font = QtGui.QFont(QtGui.QFontDatabase.applicationFontFamilies(id)[0], 14)
        font = settings.value('font', font)
        widget.setFont(font)

        self.targets.add(widget)

    def update(self):
        for target in self.targets:
            self.apply(target)

    def get_css(self):
        this_folder = os.path.dirname(__file__)
        settings = QtCore.QSettings()
        css_file = settings.value('css_file', os.path.join(this_folder, 'default.css'))
        with open(css_file, 'r') as r:
            css = r.read()
        global_css = os.path.join(this_folder, 'global.css')
        with open(global_css, 'r') as r:
            css = '\n'.join((r.read(), css))
        return css


class StyleDialog(QtWidgets.QDialog):

    def __init__(self, parent):
        super(StyleDialog, self).__init__(parent)
        layout = QtWidgets.QFormLayout()
        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().addLayout(layout)
        self.choices = QtWidgets.QComboBox(self)
        for key in QtWidgets.QStyleFactory.keys():
            self.choices.addItem(key)
        layout.addRow("Style", self.choices)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel |
                                             QtWidgets.QDialogButtonBox.Apply)
        buttons.clicked.connect(lambda button: button == buttons.button(QtWidgets.QDialogButtonBox.Apply)
                                               and self.apply())
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.layout().addWidget(buttons)
        self.apply_callback = []

    def add_apply_callback(self, callback):
        self.apply_callback.append(callback)

    def apply(self):
        for callback in self.apply_callback:
            callback()


class Banner(QtWidgets.QToolBar):

    @classmethod
    def view_type_name(cls):
        return 'Banner'

    def __init__(self, session, parent=None):
        super(Banner, self).__init__(parent)
        self.session = session

        self.setObjectName("banner")

        username = self.session.session_uid().split(':')[0]

        self.icon_lbl = QtWidgets.QLabel(self)
        self.icon_lbl.setMinimumHeight(55)
        self.icon_lbl.setProperty("image", True)
        self.update_user_picture()
        self.addWidget(self.icon_lbl)

        session_lbl = QtWidgets.QLabel(self)

        session_lbl.setText(username)
        session_lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        sans_font = QtWidgets.QApplication.instance().font()
        sans_font.setPointSize(13)
        session_lbl.setFont(sans_font)
        self.addWidget(session_lbl)

        self.setMinimumHeight(50)
        self.setMovable(False)
        self.setFloatable(False)

        self.show_color_dialog_action = QtWidgets.QAction(self)
        self.show_color_dialog_action.setText("Customize Colors...")

        self.change_profile_action = QtWidgets.QAction(self)
        self.change_profile_action.setText("Change Picture...")

        self.change_style_action = QtWidgets.QAction(self)
        self.change_style_action.setText("Change Style...")

        self.change_css_action = QtWidgets.QAction(self)
        self.change_css_action.setText("Change CSS...")

        self.change_font_action = QtWidgets.QAction(self)
        self.change_font_action.setText("Change Font...")

        self.reset_settings_action = QtWidgets.QAction(self)
        self.reset_settings_action.setText("Reset Settings")

        self.save_settings_action = QtWidgets.QAction(self)
        self.save_settings_action.setText("Save Settings...")

        self.load_settings_action = QtWidgets.QAction(self)
        self.load_settings_action.setText("Load Settings...")

        self.reset_settings_action = QtWidgets.QAction(self)
        self.reset_settings_action.setText("Reset Settings")

        self.menu = QtWidgets.QMenu(self)
        self.menu.addAction(self.show_color_dialog_action)
        self.menu.addAction(self.change_profile_action)
        self.menu.addAction(self.change_style_action)
        self.menu.addAction(self.change_css_action)
        self.menu.addAction(self.change_font_action)
        self.menu.addAction(self.save_settings_action)
        self.menu.addAction(self.load_settings_action)
        self.menu.addAction(self.reset_settings_action)


        self.show_color_dialog_action.triggered.connect(self.show_color_dialog)
        self.change_profile_action.triggered.connect(self.change_profile)
        self.change_css_action.triggered.connect(self.change_css)
        self.save_settings_action.triggered.connect(self.save_settings)
        self.load_settings_action.triggered.connect(self.load_settings)
        self.reset_settings_action.triggered.connect(self.reset_settings)
        self.change_font_action.triggered.connect(self.change_font)
        self.change_style_action.triggered.connect(self.change_style)

    def update_user_picture(self):
        username = self.session.session_uid().split(':')[0]
        settings = QtCore.QSettings()
        settings.beginGroup('user_image')
        icon_path = settings.value(username, '')
        settings.endGroup()

        if icon_path and os.path.exists(icon_path):
            icon = QtGui.QIcon(icon_path)
        else:
            icon = resources.get_icon(('icons.flow', 'default_profile'))

        painter = QtGui.QPainter()

        mask = QtGui.QPixmap(200, 200)
        mask.fill(QtGui.QColor(255,255,255))
        painter.begin(mask)
        painter.setBrush(QtGui.QColor(0,0,0))
        painter.drawEllipse(20,20,160,160)
        painter.end()

        mask = mask.createMaskFromColor(QtGui.QColor(0,0,0), QtCore.Qt.MaskOutColor)
        image = icon.pixmap(225,225)

        pix = QtGui.QPixmap(200, 200)
        pix.fill(QtGui.QColor(255,255,255,0))
        painter.begin(pix)
        painter.setClipRegion(QtGui.QRegion(mask))
        painter.drawPixmap(QtCore.QPoint(pix.width() * 0.5 - image.width() * 0.5,
                                         pix.height() * 0.5 - image.height() * 0.5), image)
        painter.end()

        self.icon_lbl.setPixmap(pix.scaled(50, 50, QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation))

    def contextMenuEvent(self, event):
        self.menu.exec_(self.mapToGlobal(event.pos()))
        event.accept()

    def handle_color_dialog(self, dialog):
        settings = QtCore.QSettings()
        settings.beginGroup('colors')
        color = dialog.palette.color(QtGui.QPalette.Light)
        settings.setValue('light', color)
        color = dialog.palette.color(QtGui.QPalette.Highlight)
        settings.setValue('highlight', color)
        color = dialog.palette.color(QtGui.QPalette.Mid)
        settings.setValue('mid', color)
        color = dialog.palette.color(QtGui.QPalette.Midlight)
        settings.setValue('midlight', color)
        color = dialog.palette.color(QtGui.QPalette.Dark)
        settings.setValue('dark', color)
        color = dialog.palette.color(QtGui.QPalette.Window)
        settings.setValue('window', color)
        color = dialog.palette.color(QtGui.QPalette.Button)
        settings.setValue('button', color)
        color = dialog.palette.color(QtGui.QPalette.ButtonText)
        settings.setValue('button_text', color)
        color = dialog.palette.color(QtGui.QPalette.Text)
        settings.setValue('text', color)
        color = dialog.palette.color(QtGui.QPalette.Base)
        settings.setValue('base', color)
        color = dialog.palette.color(QtGui.QPalette.WindowText)
        settings.setValue('window_text', color)
        settings.endGroup()
        StylesManager.get().get_style(MyStyle.STYLE_NAME).update()
        self.update_user_picture()

    def handle_style_dialog(self, dialog):
        settings = QtCore.QSettings()
        settings.setValue('style', dialog.choices.currentText())
        StylesManager.get().get_style(MyStyle.STYLE_NAME).update()
        self.update_user_picture()

    def show_color_dialog(self):
        # NOTE: Hack because palette_dialog module disapear i don't know why --'
        import platform
        from smks_studio._gui import palette_dialog
        if platform.python_version().startswith('3'):
            import importlib
            importlib.reload(palette_dialog)
        else:
            reload(palette_dialog)
        dialog = palette_dialog.PaletteDialog(self)
        dialog.setPalette(self.palette())
        dialog.add_apply_callback(lambda: self.handle_color_dialog(dialog))
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.handle_color_dialog(dialog)

    def change_style(self):
        dialog = StyleDialog(self)
        dialog.add_apply_callback(lambda: self.handle_style_dialog(dialog))
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.handle_style_dialog(dialog)

    def change_profile(self):
        username = self.session.session_uid().split(':')[0]
        settings = QtCore.QSettings()
        settings.beginGroup('user_image')
        picture = settings.value(username, resources.get('icons.flow', 'default_profile2'))
        filename = QtWidgets.QFileDialog.getOpenFileName(self, "Open Image", picture,
                                                         "Image Files (*.png *.jpg *.bmp)")
        if filename[0]:
            settings.setValue(username, filename[0])
        settings.endGroup()
        self.update_user_picture()

    def change_css(self):
        settings = QtCore.QSettings()
        this_folder = os.path.dirname(__file__)
        css_file = settings.value('css_file', os.path.join(this_folder, 'default.css'))
        filename = QtWidgets.QFileDialog.getOpenFileName(self, "Open CSS File",
                                                         css_file,
                                                         "CSS Files (*.css)")
        if filename[0]:
            settings.setValue('css_file', filename[0])
        StylesManager.get().get_style(MyStyle.STYLE_NAME).update()

    def change_font(self):
        settings = QtCore.QSettings()
        font = settings.value('font', QtWidgets.QApplication.font())
        font, ok = QtWidgets.QFontDialog.getFont(font, self, "Change CSS")
        if ok:
            settings.setValue('font', font)
        StylesManager.get().get_style(MyStyle.STYLE_NAME).update()

    def load_settings(self):
        filename = QtWidgets.QFileDialog.getOpenFileName(self, "Open Settings File",
                                                         '',
                                                         "Settings Files (*.ini)")
        if filename[0]:
            settings = QtCore.QSettings(filename[0], QtCore.QSettings.IniFormat)
            own_settings = QtCore.QSettings()
            for key in settings.allKeys():
                own_settings.setValue(key, settings.value(key))
        StylesManager.get().get_style(MyStyle.STYLE_NAME).update()

    def save_settings(self):
        filename = QtWidgets.QFileDialog.getSaveFileName(self, "Save Settings File",
                                                         '',
                                                         "Settings Files (*.ini)")
        if filename[0]:
            settings = QtCore.QSettings(filename[0], QtCore.QSettings.IniFormat)
            own_settings = QtCore.QSettings()
            for key in own_settings.allKeys():
                settings.setValue(key, own_settings.value(key))

    def reset_settings(self):
        settings = QtCore.QSettings()
        settings.clear()
        StylesManager.get().get_style(MyStyle.STYLE_NAME).update()


class CustomTitleBar(DockTitleBar):

    def __init__(self, main_window_manager, dock, view):
        self.title_lbl = None
        self.maximize_butt = None
        self.duplicate_btn = None
        self.close_btn = None
        super(CustomTitleBar, self).__init__(main_window_manager, dock, view)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)

    def install_tools(self):
        if not self.installed:
            if self.layout():
                layout = self.layout()
            else:
                layout = QtWidgets.QHBoxLayout(self)
                self.setLayout(layout)

            if not self.title_lbl:
                self.title_lbl = QtWidgets.QLabel(self)
                self.duplicate_btn = QtWidgets.QPushButton(self)
                self.duplicate_btn.clicked.connect(self.duplicate_view)
                self.duplicate_btn.setIcon(resources.get_icon(('icons.gui', 'duplicate')))

                self.maximize_butt = QtWidgets.QPushButton(self)
                self.maximize_butt.clicked.connect(self.toggle_maximized)
                self.maximize_butt.setIcon(resources.get_icon(('icons.gui', 'maximize')))

                self.close_btn = QtWidgets.QPushButton(self)
                self.close_btn.clicked.connect(self.parentWidget().close)
                self.close_btn.setIcon(resources.get_icon(('icons.gui', 'remove-button')))

            self.title_lbl.setText(self.parentWidget().windowTitle())

            layout.addWidget(self.title_lbl, alignment=QtCore.Qt.AlignBottom)
            layout.addStretch()
            layout.addWidget(self.maximize_butt, alignment=QtCore.Qt.AlignBottom)
            layout.addWidget(self.duplicate_btn, alignment=QtCore.Qt.AlignBottom)
            layout.addWidget(self.close_btn, alignment=QtCore.Qt.AlignBottom)

            layout.setContentsMargins(4, 0, 4, 4)
            layout.setSpacing(0)

            self.installed = True

    def on_view_title_change(self):
        super(CustomTitleBar, self).on_view_title_change()
        if self.title_lbl:
            self.title_lbl.setText(self.parentWidget().windowTitle())

    def uninstall_tools(self):
        if self.installed:
            if self.layout():
                layout = self.layout()
            else:
                layout = QtWidgets.QHBoxLayout(self)
            child = layout.takeAt(0)
            while child:
                layout.removeItem(child)
                child = layout.takeAt(0)
            self.installed = False

    def sizeHint(self):
        return QtCore.QSize(self.width(), 35)

    def on_floating(self, b):
        if b:
            self.uninstall_tools()
        else:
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

    def __init__(self, session_name='Standalone', tick_every_ms=10, debug=False):
        super(MyStudioGUISession, self).__init__(session_name, tick_every_ms, debug)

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
        type_name = self.main_window_manager.register_view_type(ScriptView)
        self.main_window_manager.add_view(type_name, visible=False, area=QtCore.Qt.RightDockWidgetArea)


if __name__ == '__main__':
    argv = sys.argv[1:]  # get ride of first args wich is script filename
    session_name, host, port, cluster_name, db, password, debug, remaining_args\
        = MyStudioGUISession.parse_command_line_args(argv)
    session = MyStudioGUISession(session_name=session_name, debug=debug)
    session.add_log_file("Debug.log", logging.DEBUG)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()
    session.close()

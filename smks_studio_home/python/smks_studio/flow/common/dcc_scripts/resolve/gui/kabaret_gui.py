import logging
import os
import tempfile
import threading
import time
from kabaret.app import resources
from qtpy import QtWidgets, QtGui

from qtpy.QtGui import QWindow
from qtpy.QtWidgets import QApplication, QWidget

from smks_kabaret.app.ui.gui.widgets.main_window import SmksWindowManager


APP = None  # type: qtpy.QtWidgets.QApplication|None
MAIN_WINDOW = None  # type: qtpy.QtWidgets.QApplication|None


class ResolveWindowManager(SmksWindowManager):

    def __init__(self, session):
        import DaVinciResolveScript as bmd
        from .. import utils

        self._dialogs = []
        self._resolve_thread = None
        self.main_window = None
        fusion = utils.get_fusion_object()

        ui = fusion.UIManager
        self.ui_dispatcher = bmd.UIDispatcher(ui)
        super(ResolveWindowManager, self).__init__(session, self.find_main_window())

    def make_window(self, window_id):
        self._resolve_thread = threading.Thread(target=self._synchrone_make_window, args=[window_id])
        self._resolve_thread.start()
        time.sleep(1)
        return None

    def _synchrone_make_window(self, window_id):
        import DaVinciResolveScript as bmd
        from .. import utils

        fusion = utils.get_fusion_object()

        ui = fusion.UIManager
        ui_dispatcher = bmd.UIDispatcher(ui)

        self.main_window = {
            'ID': window_id,
            'WindowTitle': window_id,
            'Geometry': {1: 150, 2: 150, 3: 400, 4: 200},
            1: ui.VGroup({})
        }
        self.main_window = ui_dispatcher.AddWindow(self.main_window)

        def on_close(*args):
            self.main_window.Hide()
            self.ui_dispatcher.ExitLoop()

        self.main_window.On[self.main_window.ID].Close = on_close
        self.main_window.Show()

    def find_main_window(self):
        from qt_utils.get_main_window import get_process_hwnds
        global APP, MAIN_WINDOW

        if not APP:
            APP = QApplication()

        # does not work correctly
        # if not MAIN_WINDOW:
        #     with open(os.path.join(tempfile.gettempdir(), "resolve_id"), 'r') as fp:
        #         pid = int(fp.read())
        #     # self.make_window("Kabaret Context")
        #     windows_id = get_process_hwnds(pid)
        #     if windows_id:
        #         MAIN_WINDOW = QWidget.createWindowContainer(QWindow.fromWinId(windows_id[0].hwnd))
        return MAIN_WINDOW

    def dock_closed(self, dock, view):
        return

    def apply_dialog_skin(self, dialog):
        from qtpy import QtGui

        from .utils import get_resolve_stylesheet
        from smks_studio.resources import font as _  # mandatory for getting lexend

        palette = QtWidgets.QApplication.palette()

        palette.setColor(QtGui.QPalette.Highlight, QtGui.QColor("#ad4e5c"))
        palette.setColor(QtGui.QPalette.HighlightedText, QtGui.QColor("#42314a"))
        palette.setColor(QtGui.QPalette.WindowText, QtGui.QColor("#929292"))
        palette.setColor(QtGui.QPalette.Window, QtGui.QColor("#28282e"))
        palette.setColor(QtGui.QPalette.Text, QtGui.QColor(" #929292"))
        palette.setColor(QtGui.QPalette.Base, QtGui.QColor("#1f1f1f"))
        palette.setColor(QtGui.QPalette.Dark, QtGui.QColor("#22222b"))
        palette.setColor(QtGui.QPalette.Light, QtGui.QColor("#ffe6ee"))
        palette.setColor(QtGui.QPalette.Midlight, QtGui.QColor("#911f36"))
        palette.setColor(QtGui.QPalette.Mid, QtGui.QColor("#4b1b1f"))
        palette.setColor(QtGui.QPalette.Button, QtGui.QColor("#28282e"))
        palette.setColor(QtGui.QPalette.ButtonText, QtGui.QColor("#929292"))

        QtWidgets.QApplication.setPalette(palette)
        dialog.setPalette(palette)

        id = QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'lexend'))
        font = QtGui.QFont(QtGui.QFontDatabase.applicationFontFamilies(id)[0], 9)
        dialog.setFont(font)
        QtWidgets.QApplication.setFont(font)

        dialog.setStyleSheet(get_resolve_stylesheet())

    def make_message_box(self):
        message_box = super(ResolveWindowManager, self).make_message_box()
        font = QtGui.QFont("lexend", 11)
        message_box.setFont(font)
        return message_box

    def create_docked_view_dock(self, view, hidden=False, area=None):
        from qtpy.QtWidgets import QDialog, QVBoxLayout

        dialog = self.main_window
        if not dialog:
            dialog = self.find_main_window() or QDialog()
            self.main_window = dialog

        dialog.setWindowIcon(resources.get_icon(('icons.flow', 'resolve'), dialog))
        dialog.setWindowTitle("Resolve - Kabaret Context")
        dialog.setLayout(QVBoxLayout())
        dialog.layout().addWidget(view)
        dialog.show()
        self.apply_dialog_skin(dialog)
        self._dialogs.append(dialog)
        return dialog

    def install(self):
        self.session.register_view_types()

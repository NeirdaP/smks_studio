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


class ResolveMessageBoxLogger(logging.Handler):

    def __init__(self, window_manager=None):
        import re

        super(ResolveMessageBoxLogger, self).__init__()
        self.window_parent = window_manager
        self.progress_finder = re.compile(r"progress:(\d*\.?\d+)")

    def set_window_manager(self, manager):
        self.window_parent = manager

    def message_box(self, msg, info_level, namespace):
        import datetime
        match = self.progress_finder.search(msg)
        if match:
            return

        else:
            progress = None

        msg = "%s:<br/>%s" % (datetime.datetime.now().strftime('%b %d %Hh%M'), msg)
        if self.window_parent:
            self.window_parent.message_box(msg.replace('\n', '<br/>'), None, progress, info_level,
                                           id=namespace)

    def emit(self, record):
        import threading
        """
        Emit a record.
        """
        try:
            try:
                msg = record.message % record.args
            except:
                try:
                    msg = record.message
                except:
                    msg = self.format(record)

            if record.threadName != threading.current_thread().name:
                return
            self.message_box(msg, record.levelno, record.name)

        except (KeyboardInterrupt, SystemExit):
            raise
        except:
            self.handleError(record)
            raise


class ResolveWindowManager(SmksWindowManager):

    def __init__(self, session):
        import DaVinciResolveScript as bmd
        from .. import utils

        self._dialogs = []
        self._resolve_thread = None
        self._window = None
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

        self._window = {
            'ID': window_id,
            'WindowTitle': window_id,
            'Geometry': {1: 150, 2: 150, 3: 400, 4: 200},
            1: ui.VGroup({})
        }
        self._window = ui_dispatcher.AddWindow(self._window)

        def on_close(*args):
            self._window.Hide()
            self.ui_dispatcher.ExitLoop()

        self._window.On[self._window.ID].Close = on_close
        self._window.Show()

    def find_main_window(self):
        from qt_utils.get_main_window import get_process_hwnds
        global APP, MAIN_WINDOW

        if not APP:
            APP = QApplication()

        # does not work correctly
        # if not MAIN_WINDOW:
        #     with open(os.path.join(tempfile.gettempdir(), "resolve_id"), 'r') as fp:
        #         pid = int(fp.read())
        #     # elf.make_window("Kabaret Context")
        #     windows_id = get_process_hwnds(pid)
        #     if windows_id:
        #         MAIN_WINDOW = QWidget.createWindowContainer(QWindow.fromWinId(windows_id[0].hwnd))
        return MAIN_WINDOW

    def dock_closed(self, dock, view):
        return

    def apply_dialog_skin(self, dialog):
        from .utils import get_resolve_stylesheet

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
        palette.setColor(QtGui.QPalette.ButtonText, QtGui.QColor(" #929292"))

        QtWidgets.QApplication.setPalette(palette)
        dialog.setPalette(palette)
        dialog.setStyleSheet(get_resolve_stylesheet())

    def create_docked_view_dock(self, view, hidden=False, area=None):
        from qtpy.QtWidgets import QDialog, QVBoxLayout

        dialog = self.find_main_window()
        if not dialog:
            dialog = QDialog()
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

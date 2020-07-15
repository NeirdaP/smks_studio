"""
Main GUI Application
"""

import sys
import os
import getpass
import logging
from logging.handlers import SMTPHandler

from qtpy import QtWidgets, QtCore, QtGui

from kabaret import flow

from kabaret.app.actors.flow.generic_home_flow import ProjectsMap, CreateProjectAction, ProjectStatusChoiceValue
from kabaret.app.actors.flow.actor import Actor
from kabaret.app.ui.gui.widgets.main_window import MainWindowManager, MainWindow
from kabaret.app.ui.gui.styles import StylesManager
from kabaret.app.ui import gui

from kabaret.app.ui.gui.widgets.editors import editor_factory

from smks_kabaret.editors.path_editor import PathEditor
from smks_kabaret.flow.actors import SmksFlow

from .style import SmksStyle
from .subtitlebar import CustomTitleBar
from .toolbar import SmksSessionToolBar
from .smks_news_feed import SmksNewsFeed

from smks_studio.resources import gui as _  # Import resources, Do not remove
from smks_studio.resources import flow as _
from smks_studio.resources import status as _


try:
    from kabaret.script_view import ScriptView
except ImportError:
    script_view = None
else:
    script_view = ScriptView


try:
    from browser_view.view import BrowserView
except ImportError:
    browser_view = None
else:
    browser_view = BrowserView


try:
    from kabaret.ingrid.ingrid_view import InGridView
except ImportError:
    ingrid_view = InGridView
else:
    ingrid_view = InGridView


class SmksMainWindow(MainWindow):

    def __init__(self, parent=None):
        super(MainWindow, self).__init__(parent)
        self._middle_space = QtWidgets.QWidget()
        self._middle_space.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Minimum)
        self._middle_space.setMaximumWidth(1)

        self.setCentralWidget(self._middle_space)
        # self._middle_space.setVisible(False)

    def resizeEvent(self, event):
        super(MainWindow, self).resizeEvent(event)

        for child in self.children():
            if isinstance(child, QtWidgets.QDockWidget):
                self.resizeDocks([child], [child.maximumWidth()], QtCore.Qt.Horizontal)
                if child.maximumSize().height() <= child.height():
                    self.resizeDocks([child], [child.maximumHeight()], QtCore.Qt.Vertical)


class CustomWindowManager(MainWindowManager):

    @classmethod
    def create_window(cls, session, parent=None):
        main_window = SmksMainWindow(parent)
        manager = cls(session, main_window, False)
        return manager

    def __init__(self, session, main_window, embed_mode=False):
        super(CustomWindowManager, self).__init__(session, main_window, embed_mode)
        self._tbs = []

        self.level_to_icon = {
            logging.NOTSET: QtWidgets.QMessageBox.NoIcon,
            logging.DEBUG: QtWidgets.QMessageBox.Information,
            logging.INFO: QtWidgets.QMessageBox.Information,
            logging.WARN: QtWidgets.QMessageBox.Warning,
            logging.ERROR: QtWidgets.QMessageBox.Critical,
            logging.CRITICAL: QtWidgets.QMessageBox.Critical,
        }

        self.dialogs = dict()
        self.progress_dialogs = dict()
        self._messages = []

    def create_docked_view_dock(self, view, hidden=False, area=None):
        dock = super(CustomWindowManager, self).create_docked_view_dock(view, hidden, area)
        self._tbs.append(CustomTitleBar(self, dock, view))
        view.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        dock.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        dock.setFeatures(dock.features() | dock.DockWidgetFloatable)
        return dock

    def make_message_box(self):
        dialog = QtWidgets.QMessageBox(self.main_window)
        dialog.setStandardButtons(QtWidgets.QMessageBox.Ok)
        StylesManager.get().apply_default_style(dialog)
        return dialog

    def make_progress_dialog(self):
        progress_dialog = QtWidgets.QProgressDialog(self.main_window)
        StylesManager.get().apply_default_style(progress_dialog)
        return progress_dialog

    def message_box(self, msg, progress=None, info_level=None, id="0"):
        self._messages.append((msg, progress, info_level, id))

    def _message_box(self, msg, progress=None, info_level=None, id="0"):
        from qtpy import QtWidgets

        icon = self.level_to_icon[info_level]

        if progress is not None:
            if id in self.progress_dialogs:
                dialog = self.progress_dialogs[id]
            else:
                dialog = self.make_progress_dialog()
                self.progress_dialogs[id] = dialog
            dialog.setValue(int(progress))
            dialog.setLabelText(msg)
            dialog.setCancelButton(None)
            dialog.update()
            QtWidgets.QApplication.instance().processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
            if progress >= 100:
                dialog.close()
                return None
        else:
            if id in self.dialogs and self.dialogs[id].isVisible():
                dialog = self.dialogs[id]
                msg = dialog.text() + "<br/>\n" + msg
            else:
                dialog = self.make_message_box()
                self.dialogs[id] = dialog
            dialog.setText(msg)
            if icon:
                dialog.setIcon(icon)

        dialog.adjustSize()
        dialog.show()
        dialog.raise_()
        if self.main_window:
            self.main_window.raise_()
        return dialog

    def show_messages(self):
        for message_args in self._messages:
            self._message_box(*message_args)
        self._messages = []


class MessageBoxLogger(logging.Handler):

    def __init__(self, window_manager=None):
        import re

        super(MessageBoxLogger, self).__init__()
        self.window_parent = window_manager
        self.progress_finder = re.compile(r"progress:(\d*\.?\d+)")

    def message_box(self, msg, info_level):
        match = self.progress_finder.search(msg)
        if match:
            msg = msg.replace(match.group(), '')
            progress = float(match.group(1))
        else:
            progress = None
        self.window_parent.message_box(msg, progress, info_level)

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
            self.message_box(msg, record.levelno)

        except (KeyboardInterrupt, SystemExit):
            raise
        except:
            self.handleError(record)
            raise


class StreamRedirection(object):
    LOG_PATH = './.logs'

    def __init__(self, original_stream):
        import os
        import time

        name = ''
        for c in original_stream.name:
            if c.isalpha():
                name = name + c

        self._orig = original_stream
        self._cache = []
        self.cache_limit = (10, 20)
        self.log_file = os.path.join(self.LOG_PATH, "%s_%s_%s_.log" % (name, getpass.getuser(), int(time.time())))

        try:
            os.makedirs(self.LOG_PATH)
        except OSError:
            pass

    def __del__(self):
        self.flush(True)

    def write(self, data):
        # self._orig.write(data)
        self._cache.append(data)
        if len(self._cache) > self.cache_limit[1]:
            self.flush()

    def writelines(self, sequence_of_strings):
        self.write('\n'.join([str(arg) for arg in sequence_of_strings]))

    def flush(self, force=False):
        if force or len(self._cache) > self.cache_limit[0]:
            with open(self.log_file, 'a') as fp:
                fp.write(' '.join([str(arg) for arg in self._cache]))
            self._cache = []

    def close(self):
        self.flush(True)

    def fileno(self):
        return self._orig.fileno()


class MailLogger(SMTPHandler):

    def __init__(self, mailhost, fromaddr, toaddrs, subject,
                 credentials=None, secure=None):
        super(MailLogger, self).__init__(mailhost, fromaddr, toaddrs, subject, credentials, secure)
        self._timeout = 20.0

    def send_mail(self, msg):
        import smtplib
        try:
            smtp = smtplib.SMTP_SSL(self.mailhost, self.mailport, timeout=self._timeout)

            if self.username:
                smtp.ehlo()
                smtp.login(self.username, self.password)
            smtp.sendmail(self.fromaddr, self.toaddrs, msg)
            smtp.quit()
        except (KeyboardInterrupt, SystemExit, smtplib.SMTPException) as e:
            logging.getLogger('kabaret.smks_studio').warning(str(e))
            raise

    def emit(self, record):
        from email.utils import formatdate
        import smtplib
        import threading

        if not self.mailport:
            self.mailport = smtplib.SMTP_PORT

        msg = self.format(record)
        traceback = ""
        try:
            traceback = record.traceback
        except AttributeError:
            pass
        msg = "From: %s\r\nTo: %s\r\nSubject: %s\r\nDate: %s\r\n\r\n%s\r\n\r\n%s" % (
            self.fromaddr, ", ".join(self.toaddrs), self.getSubject(record), formatdate(), msg, traceback)
        threading.Thread(target=self.send_mail, args=[msg]).start()


class MessageHandlerActor(Actor):

    def __init__(self, session):
        super(MessageHandlerActor, self).__init__(session)
        self.touch_unsubscribe = None
        self.logger = logging.getLogger('kabaret.smks_studio.messenger')

    def _create_cmds(self):
        pass

    def _on_message(self, packet):
        import json
        import getpass

        data = json.loads(packet['data'])
        if 'user' not in data:
            self.logger.debug("Cannot handle data %r" % data)
            return
        user = data['user']
        try:
            current_user = self.session().cmds.Flow.current_user()
        except AttributeError:
            current_user = None

        for dst in user.split(';'):
            if current_user and ':' in dst:
                key, value = dst.split(':', 1)
                if current_user.get(key) == value:
                    self.logger.info(data['content'])
            elif dst == '*' or getpass.getuser() == dst:
                self.logger.info(data['content'])

    def on_session_connected(self):
        self.log('Subcribing to flow_touched messages.')
        self.touch_unsubscribe = self.session().channels_subscribe(
            message=self._on_message
        )

    def die(self):
        if self.touch_unsubscribe is not None:
            self.touch_unsubscribe()


class SmksGuiSession(gui.KabaretStandaloneGUISession):
    """
    Kabaret Session for Supamonks
    """
    LOG_PATH = './.errors'

    def __init__(self, session_name='Standalone', tick_every_ms=10, debug=False):
        super(SmksGuiSession, self).__init__(session_name, tick_every_ms, debug)
        self._orig_stdout = sys.stdout
        self._orig_stderr = sys.stderr
        self._current_view = None
        try:
            os.makedirs(self.LOG_PATH)
        except OSError:
            pass

    def start_log(self, debug):
        import logging
        import time
        import os
        import getpass
        import sys

        if not debug:
            sys.stdout = StreamRedirection(sys.stdout)
            sys.stderr = StreamRedirection(sys.stderr)

        try:
            os.makedirs(self.LOG_PATH)
        except OSError:
            pass

        k_logger = logging.getLogger('kabaret')
        smks_logger = logging.getLogger('kabaret.smks_studio')
        formatter = logging.Formatter("%(asctime)-15s " + self.session_uid() + " :\n%(message)s\n")

        if not debug:
            handler = MessageBoxLogger(self.main_window_manager)
            handler.setLevel(logging.INFO)
            smks_logger.addHandler(handler)
            handler = logging.StreamHandler(
                open(os.path.join(self.LOG_PATH, "%s_%s_.log" % (getpass.getuser(), int(time.time()))), 'w'))
            handler.setLevel(logging.WARN)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)
            handler = MailLogger(("smtp.gmail.com", 465), 'supa.bugs@gmail.com', ['tickets@supamonks.com'],
                                 'Error Occurred !', credentials=('supa.bugs@gmail.com', 'supamonk09,'))
            handler.setLevel(logging.ERROR)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)
        else:
            class ExceptionRaiser(logging.StreamHandler):

                def __init__(self):
                    super(ExceptionRaiser, self).__init__(sys.stderr)
                    self.setLevel(logging.WARN)

                def emit(self, record):
                    super(ExceptionRaiser, self).emit(record)
                    raise RuntimeWarning(record)

            class DebugStreamLog(logging.StreamHandler):

                def __init__(self, file_path=None):
                    if file_path is None:
                        file_path = sys.stderr
                    super(DebugStreamLog, self).__init__(file_path)
                    self.setLevel(logging.DEBUG)

                def emit(self, record):
                    super(DebugStreamLog, self).emit(record)
                    try:
                        print(record.traceback)
                    except AttributeError:
                        pass
            #
            # handler = logging.StreamHandler(
            #     open(os.path.join(self.LOG_PATH, "%s_%s_.log" % (getpass.getuser(), int(time.time()))), 'w'))
            # handler.setLevel(logging.DEBUG)
            # handler.setFormatter(formatter)
            # k_logger.addHandler(handler)

            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s')
            handler = DebugStreamLog()
            handler.setLevel(logging.WARN)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)

        k_logger.info("LOGGING START -> %s" % os.path.abspath(self.LOG_PATH))

    def end_log(self):
        sys.stdout.close()
        sys.stderr.close()
        sys.stdout = self._orig_stdout
        sys.stderr = self._orig_stderr
        
    def create_window_manager(self):
        return CustomWindowManager.create_window(self)

    def start(self):
        import logging
        from qtpy import QtWidgets

        app = QtWidgets.QApplication(sys.argv)

        QtWidgets.QApplication.setOrganizationName("Supamonks")
        QtWidgets.QApplication.setApplicationName("Kabaret")
        self.main_window_manager = self.create_window_manager()
        mw = self.main_window_manager.main_window

        style = SmksStyle()
        StylesManager.get().apply_style(SmksStyle.STYLE_NAME)
        style.apply(mw)
        self.main_window_manager.install()

        desktop_geometry = app.desktop().availableGeometry()

        mw.resize(desktop_geometry.width()*0.7, desktop_geometry.height()*0.75)
        mw.setGeometry(
            QtWidgets.QStyle.alignedRect(
                QtCore.Qt.LeftToRight,
                QtCore.Qt.AlignCenter,
                mw.size(),
                desktop_geometry
            )
        )

        self.start_log(self.debug_mode)
        timer = QtCore.QTimer(self.main_window_manager.main_window)
        timer.timeout.connect(self.tick)
        timer.start(self.tick_every_ms)

        mw.setFocusPolicy(QtCore.Qt.StrongFocus)
        QtWidgets.QApplication.instance().focusChanged.connect(self.watch_focus)

        editor_factory().register_editor_type(PathEditor)

        while 1:
            try:
                app.exec_()
            except Exception as e:
                logging.getLogger('kabaret.smks_studio').critical(repr(e))
            else:
                break
        self.close()

    def tick(self):
        super(SmksGuiSession, self).tick()
        self.main_window_manager.show_messages()

    def watch_focus(self, old, new):
        from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView

        current_view = None
        if not new:
            return

        view_type_name = FlowView.view_type_name()
        for _, view in self._views.items():
            if view.view_type_name() != view_type_name:
                continue
            if new is view:
                current_view = view
                break
            children = view.findChildren(type(new), new.objectName())
            if children and new in children:
                current_view = view
                break

        if not current_view:
            return

        try:
            if self._current_view and self._current_view != current_view:
                self._current_view.setProperty("current", False)
                self._current_view.style().polish(self._current_view)
            self._current_view = current_view
            if self._current_view:
                self._current_view.setProperty("current", True)
                self._current_view.style().polish(self._current_view)
        except RuntimeError:
            # Internal C++ object already deleted :/
            self._current_view = None

    def current_view(self):
        from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView

        if not self._current_view:
            return self.find_view(FlowView.view_type_name())
        return self._current_view

    def close(self):
        if not self.debug_mode:
            self.end_log()
        try:
            super(SmksGuiSession, self).close()
        except Exception:
            pass

    def register_view_types(self):
        from .flow_view import SmksFlowView
        type_name = self.register_view_type(SmksFlowView)
        self.add_view(type_name)

        type_name = self.register_view_type(SmksSessionToolBar)
        self.add_view(type_name)
        type_name = self.register_view_type(SmksNewsFeed)
        self.add_view(type_name)

        if script_view:
            type_name = self.register_view_type(script_view)
            self.add_view(type_name, hidden=True)

        if browser_view:
            type_name = self.register_view_type(browser_view)
            self.add_view(type_name, hidden=True)

        if ingrid_view:
            type_name = self.register_view_type(ingrid_view)
            self.add_view(type_name, hidden=True)

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        SmksFlow(self)
        SmksNewsFeed.Actor(self)
        MessageHandlerActor(self)

    def _on_cluster_connected(self):
        super(SmksGuiSession, self)._on_cluster_connected()

    def log(self, context, *words):
        if 'cluster' in context.lower():
            return
        super(SmksGuiSession, self).log(context, *words)


def configuration_from_preset(preset_name):
    host = "192.168.1.215"
    port = "6379"
    cluster = "SMKS"
    session = "Supamonks"
    password = None
    database = '0'
    debug = False

    if preset_name == 'BETA':
        debug = True
        session = "TEST_BETA"

    return session, host, port, cluster, database, password, debug


def run_session(session_name, host, port, cluster_name, db, password, debug):
    session = SmksGuiSession(session_name=session_name, debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()


if __name__ == '__main__':
    argv = sys.argv[1:]
    session_name, host, port, cluster_name, db, password, debug = configuration_from_preset(argv[0] if argv else '')
    run_session(session_name, host, port, cluster_name, db, password, debug)


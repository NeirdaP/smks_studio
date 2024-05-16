"""
Main GUI Application
"""
import ctypes
import argparse
import sys
import os
import getpass
import time
import logging
from logging.handlers import SMTPHandler

import cProfile
import pstats
import io
from smks_studio.utils.python.install_env import install_standalone_python_environment


try:
    import gazu  # check if we can import smks_studio dependencies, otherwise, auto install
    import kabaret  # the packages
except ImportError:
    install_standalone_python_environment()

from six import text_type

from qtpy import QtCore, QtWidgets

try:
    from kabaret.app.actors.user import User
except ImportError:
    pass
from kabaret.app.ui.gui.styles import StylesManager
from kabaret.app.ui import gui


from smks_kabaret.app.ui.gui.widgets.main_window import SmksWindowManager
from smks_kabaret.flow.actors import SmksFlow, MessageHandlerActor, JobHandlerActor
from smks_kabaret.flow.cluster import ClusterWithCredentials

from .style import SmksStyle
from .toolbar import SmksSessionToolBar
from .smks_news_feed import SmksNewsFeed
from .message_box_logger import MessageBoxLogger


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
    ingrid_view = None
else:
    ingrid_view = InGridView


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
        self.log_file = os.path.join(self.LOG_PATH, "%s_%s_%s_.log" % (name, getpass.getuser().lower(), int(time.time())))

        try:
            os.makedirs(self.LOG_PATH)
        except OSError:
            pass

    def write(self, data):
        self._cache.append(data)
        if len(self._cache) > self.cache_limit[1]:
            self.flush()

    def writelines(self, sequence_of_strings):
        self.write('\n'.join([text_type(arg) for arg in sequence_of_strings]))

    def flush(self, force=False):
        if not self.log_file:
            return
        if force or len(self._cache) > self.cache_limit[0]:
            data = ' '.join([text_type(arg) for arg in self._cache])
            try:
                data = data.encode('UTF-8')
            except UnicodeError:
                pass
            else:
                with open(self.log_file, 'ab') as fp:
                    fp.write(data)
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

        return   # disable for now, gmail does not allow anymore mail from unsecure app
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
        from email.mime.text import MIMEText

        import smtplib
        import threading

        if not self.mailport:
            self.mailport = smtplib.SMTP_PORT

        msg = self.format(record)

        traceback = ""
        try:
            traceback = record.traceback.replace('\n', '<br/>\n')
        except AttributeError:
            pass

        msg = MIMEText("%s\n\n%s" % (msg,  traceback), 'html')
        msg['Subject'] = self.getSubject(record)
        msg['From'] = self.fromaddr
        msg['To'] = ",".join(self.toaddrs)
        msg['Date'] = formatdate()

        threading.Thread(target=self.send_mail, args=[msg.as_string()]).start()


class SmksGuiSession(gui.KabaretStandaloneGUISession):
    """
    Kabaret Session for Supamonks
    """
    LOG_PATH = './.errors'

    def __init__(self, session_name='Standalone', tick_every_ms=500, debug=False):
        super(SmksGuiSession, self).__init__(session_name, tick_every_ms, False)
        self.debug_mode = debug
        self._orig_stdout = sys.stdout
        self._orig_stderr = sys.stderr
        self._current_view = None
        self.tool_bar = None
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling)

        for h in list(self.logger.handlers[:-1]):
            self.logger.removeHandler(h)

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
        time_formatter = logging.Formatter("%(asctime)-15s " + self.session_uid() + " :\n%(message)s\n")
        formatter = logging.Formatter("%(name)s - %(levelname)s: \n%(message)s\n")

        handler = MessageBoxLogger(self.main_window_manager)
        handler.setLevel(logging.INFO)
        smks_logger.addHandler(handler)

        if not debug:
            for h in list(k_logger.handlers):
                k_logger.removeHandler(h)
            handler = logging.StreamHandler(
                sys.stderr
            )
            handler.setLevel(logging.WARN)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)
            handler.setFormatter(time_formatter)

            log_name = "%s_%s_.log" % (self.cmds.Flow.current_user()["account_name"], int(time.time()))
            log_path = os.path.join(self.LOG_PATH, log_name)
            handler = logging.StreamHandler(
                open(log_path, 'w')
            )
            handler.setLevel(logging.WARN)
            handler.setFormatter(time_formatter)
            k_logger.addHandler(handler)
            handler = MailLogger(("smtp.gmail.com", 465), 'supa.bugs@gmail.com', ['tickets@supamonks.com'],
                                 'Error Occurred !', credentials=('supa.bugs@gmail.com', 'Supamonk09,'))
            handler.setLevel(logging.ERROR)
            handler.setFormatter(time_formatter)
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

            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s')
            smks_logger.setLevel(logging.DEBUG)

        k_logger.info("LOGGING START -> %s" % os.path.abspath(self.LOG_PATH))

    def end_log(self):
        sys.stdout.close()
        sys.stderr.close()
        sys.stdout = self._orig_stdout
        sys.stderr = self._orig_stderr

    def create_window_manager(self):
        return SmksWindowManager.create_window(self)

    def start(self, window_width_ratio=0.7, window_height_ratio=0.75):
        from smks_studio.resources import gui as _  # Import resources, Do not remove
        from smks_studio.resources import flow as _
        from smks_studio.resources import status as _

        import third_party
        from smks_kabaret.flow.actors import Run_Action
        import logging

        third_party.install_smks_core()

        # Init GUI
        app = QtWidgets.QApplication(sys.argv)

        # we call the software "Kabaret" but it should not be
        # for talking convenience, we let Kabaret for now
        QtWidgets.QApplication.setOrganizationName("Supamonks")
        QtWidgets.QApplication.setApplicationName("Kabaret")


        try:
            # make windows handle the process separately from other
            # python process
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "{}.{}.valid".format(
                    QtWidgets.QApplication.organizationName(),
                    QtWidgets.QApplication.applicationName()
                )
            )
        except AttributeError:
            pass

        self.main_window_manager = self.create_window_manager()
        mw = self.main_window_manager.main_window

        style = SmksStyle()
        StylesManager.get().apply_style(SmksStyle.STYLE_NAME)
        style.apply(mw)
        self.main_window_manager.install()
        mw.setWindowTitle("Smks Studio")

        desktop_geometry = app.desktop().availableGeometry()

        # Main window size
        mw.resize(
            desktop_geometry.width()*window_width_ratio*0.612,
            desktop_geometry.height()*window_height_ratio
        )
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

        pr = None
        if self.debug_mode:
            pr = cProfile.Profile()
            pr.enable()
        while 1:
            try:
                app.exec_()
            except Exception as e:
                logging.getLogger('kabaret.smks_studio').critical(repr(e))
            else:
                break

        Run_Action.save_analytics()

        if self.debug_mode:
            pr.disable()
            try:
                os.makedirs("./.profiling")
            except OSError:
                pass
            s = io.StringIO()
            try:
                from pstats import SortKey
            except ImportError:
                pass
            else:
                sortby = SortKey.CUMULATIVE
                ps = pstats.Stats(pr, stream=s).sort_stats(sortby)
                ps.print_stats()
                profile_file = os.path.join("./.profiling", "%s_%s_.log" % (
                    self.cmds.Flow.current_user()["account_name"],
                    int(time.time())))
                with open(profile_file, 'w') as fd:
                    fd.write(s.getvalue())
        self.close()

    def tick(self):
        super(SmksGuiSession, self).tick()
        self.main_window_manager.show_messages()
        self.main_window_manager.show_finished_jobs()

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
        for this_view_id, view in list(self._views.items()):
            view.delete_view()

        if not self.debug_mode:
            self.end_log()
        try:
            super(SmksGuiSession, self).close()
        except Exception:
            pass

    def register_view_types(self):
        from smks_kabaret.app.ui.gui.widgets.flow.flow_view import SmksFlowView, SmksFlowOnePageView

        type_name = self.register_view_type(SmksFlowOnePageView)

        # User page open at the start
        """
        current_user = self.cmds.Flow.current_user()
        view = self.add_view(type_name, root_oid=current_user["oid"], area=QtCore.Qt.RightDockWidgetArea)
        view.setMaximumWidth(550)
        view.setMinimumWidth(350)
        """

        # Home Windows

        type_name = self.register_view_type(SmksFlowView)
        view = self.add_view(type_name)

        # Tool bar
        type_name = self.register_view_type(SmksSessionToolBar)
        self.tool_bar = self.add_view(type_name)

        # Animation bar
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

    def find_views(self, view_type_name=None):
        if view_type_name is not None:
            try:
                self._view_types[view_type_name]
            except KeyError:
                raise ValueError(
                    'Find View: Unknown view type %r' % (
                        view_type_name,
                    )
                )

        result = []

        for this_view_id, view in self._views.items():
            if view_type_name is not None and view.view_type_name() != view_type_name:
                continue
            result.append(view)

        return result

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        try:
            User(self)
        except NameError:  # compatibility
            pass
        SmksFlow(self)
        ClusterWithCredentials(self)
        SmksNewsFeed.Actor(self)
        MessageHandlerActor(self)
        JobHandlerActor(self)

    def _on_cluster_connected(self):
        super(SmksGuiSession, self)._on_cluster_connected()

    def log(self, context, *words):
        if 'cluster' in context.lower():
            return
        super(SmksGuiSession, self).log(context, *words)

    def parse_command_line_args(args):
        '''
                Returns session_name, host, port, cluster_name, database
                number, password, debug mode, and remaining arguments
                found in the given args.

                If -h is found or if parsing fails, a ValueError is raised with
                usage description.

                .. code-block:: python

                    if __name__ == '__main__':
                        # Parse command line arguments:
                        (
                            session_name,
                            host, port, cluster_name, db,
                            password, debug,
                            remaining_args
                        ) = KabaretSession.parse_command_line_args(argv[1:])

                        # Create the session and connect to cluster
                        session = SmksGuiSession(session_name=session_name, debug=debug)
                        session.cmds.Cluster.connect(
                            host, port, cluster_name, db, password
                        )

                        # Have fun
                        do_something_awesome(session)

                .. note::

                    This is subject for deprecation in favor of a more
                    versatile system where each Actor handles its command line
                    interface.

                    If you use this method, be sure to do it so you can
                    easily update in the future (DRY principle...)

                '''
        parser = argparse.ArgumentParser(
            description='Kabaret Session Arguments'
        )

        parser.add_argument(
            '-S', '--session', default='kabaret', dest='session_name', help='Session Name'
        )

        parser.add_argument(
            '-H', '--host', default='localhost', help='Cluster Host address'
        )
        parser.add_argument(
            '-P', '--port', default='6379', help='Cluster Port number'
        )
        parser.add_argument(
            '-C', '--cluster', default='DEFAULT_CLUSTER', dest='cluster_name', help='Cluster Name'
        )
        parser.add_argument(
            '-D', '--db', default='1', dest='db', help='Database Index'
        )
        parser.add_argument(
            "-u", "--username", default=None, dest="username", help="Username"
        )
        parser.add_argument(
            '-p', '--password', default=None, dest='password', help='Database Password'
        )
        parser.add_argument(
            '-d', '--debug', default=False, action='store_const', const=True, dest='debug', help='Debug Mode'
        )

        values, remaining_args = parser.parse_known_args(args)
        return (
            values.session_name,
            values.host, values.port, values.cluster_name,
            values.db, values.username, values.password, values.debug, remaining_args
        )


def configuration_from_preset(preset_name):
    host = "BDD_redis.supamonks.lan"
    port = "6379"
    cluster = "SMKS"
    session = "Supamonks"
    username = ""
    password = "Lividly=Shimmy9=Skincare"
    database = "0"
    debug = False

    if preset_name == "BETA":
        debug = True
        session = "TEST_BETA"

    return session, host, port, cluster, database, username, password, debug


def run_session(session_name, host, port, cluster_name, db, username, password, debug,
                window_width_ratio=0.7, window_height_ratio=0.75):
    session = SmksGuiSession(session_name=session_name, debug=debug)
    session.cmds.Cluster.smksconnect(host, port, cluster_name, db, username, password)
    session.start(window_width_ratio, window_height_ratio)


if __name__ == '__main__':
    argv = sys.argv[1:]
    session_name, host, port, cluster_name, db, username, password, debug = configuration_from_preset(
        argv[0] if argv else ''
    )
    run_session(session_name, host, port, cluster_name, db, username, password, debug)


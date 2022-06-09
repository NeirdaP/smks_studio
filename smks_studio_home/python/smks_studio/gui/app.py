"""
Main GUI Application
"""

import sys
import os
import getpass
import time
import logging
from logging.handlers import SMTPHandler

import cProfile
import pstats
import io

from six import text_type
from qtpy import QtCore, QtWidgets, QtMultimedia

from kabaret.app.actors.flow.actor import Actor
from kabaret.app.ui.gui.styles import StylesManager
from kabaret.app.ui import gui


from smks_kabaret.app.ui.gui.widgets.main_window import SmksWindowManager
from smks_kabaret.flow.actors import SmksFlow
from third_party import install_guibedos

from .style import SmksStyle
from .toolbar import SmksSessionToolBar
from .smks_news_feed import SmksNewsFeed
from smks_kabaret.app.ui.sound import JobStatusSound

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
    ingrid_view = None
else:
    ingrid_view = InGridView


class MessageBoxLogger(logging.Handler):

    def __init__(self, window_manager=None):
        import re

        super(MessageBoxLogger, self).__init__()
        self.window_parent = window_manager
        self.progress_finder = re.compile(r"progress:(\d*\.?\d+)")

    def message_box(self, msg, info_level, namespace):
        import datetime
        match = self.progress_finder.search(msg)
        if match:
            msg = msg.replace(match.group(), '')
            progress = float(match.group(1))
        else:
            progress = None

        msg = "<div>{}</div>".format(msg)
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


class MessageHandlerActor(Actor):

    def __init__(self, session):
        super(MessageHandlerActor, self).__init__(session)
        self.touch_unsubscribe = None
        self.logger = logging.getLogger('kabaret.smks_studio.messenger')
        self.is_sound_muted = False
        self.sound_volume = 25

    def _create_cmds(self):
        pass

    def _on_message(self, packet):

        import json
        import getpass

        from qtpy.QtCore import QCoreApplication

        data = json.loads(packet['data'])
        if 'user' not in data:
            self.logger.debug("Cannot handle data %r" % data)
            return

        user = data['user']
        try:
            current_user = self.session().cmds.Flow.current_user()
        except AttributeError:
            current_user = None

        namespace = data.get('namespace')
        if namespace:
            logger = logging.getLogger(namespace)
        else:
            logger = logging.getLogger('kabaret.smks_studio.messenger')

        log = logger.info
        current_user = self.session().cmds.Flow.current_user()

        # Logs
        if data.get('type', 'info').lower() == 'error':
            log = logger.critical

        elif data.get('type', 'info').startswith('warn'):
            log = logger.warning

        # Sound
        if not self.get_is_sound_muted():
            if data.get('user') == current_user.get('name'):
                media = JobStatusSound(parent=QCoreApplication.instance(), toolbar=self.session().tool_bar)
                if data.get('type', 'info').lower() == 'error':
                    media.play_error()

                elif data.get('type', 'info').startswith('warn'):
                    media.play_warning()

                elif 'Job Finished without error' in data.get('content'):
                    media.play_valid()

        for dst in user.split(';'):
            if current_user and ':' in dst:
                key, value = dst.split(':', 1)
                if current_user.get(key) == value:
                    log(data['content'])
            elif dst == '*' or getpass.getuser() == dst:
                log(data['content'])

    def mute_sound(self):
        self.is_sound_muted = True

    def unmute_sound(self):
        self.is_sound_muted = False

    def get_is_sound_muted(self):
        return self.is_sound_muted

    def get_volume(self):
        return self.sound_volume

    def set_volume(self, volume):
        self.sound_volume = volume

    def set_mute_value(self, bool_value):
        self.is_sound_muted = bool_value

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
        super(SmksGuiSession, self).__init__(session_name, tick_every_ms, False)
        self.debug_mode = debug
        self._orig_stdout = sys.stdout
        self._orig_stderr = sys.stderr
        self._current_view = None
        self.tool_bar = None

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

        if not debug and getpass.getuser() not in ("firegreen", "abouchafra", "rbandet", "zdurand"):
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

    def start(self, window_width_ratio=0.4, window_height_ratio=0.75, head_color=None):
        import hashlib
        import logging

        from qtpy import QtGui
        from smks_studio.utils import color
        from smks_kabaret.flow.actors import Run_Action

        # Init GUI
        app = QtWidgets.QApplication(sys.argv)
        install_guibedos()

        QtWidgets.QApplication.setOrganizationName("Supamonks")
        QtWidgets.QApplication.setApplicationName("Kabaret")
        self.main_window_manager = self.create_window_manager()
        mw = self.main_window_manager.main_window

        style = SmksStyle()
        StylesManager.get().apply_style(SmksStyle.STYLE_NAME)
        style.apply(mw)

        palette = app.palette()
        head_q_color = None

        if head_color:
            try:
                head_q_color = QtGui.QColor(head_color)
            except ValueError:
                pass

        if not head_q_color:
            head_q_color = QtGui.QColor(int(hashlib.sha1(self.session_name().encode()).hexdigest(), 16) % 0xfffffff)
            head_q_color.setRed(max(int(head_q_color.red()*0.75), 50))
            head_q_color.setGreen(max(int(head_q_color.green()*0.2), 25))
            head_q_color.setBlue(max(int(head_q_color.blue()*0.75), 25))

        # head_q_color = QtGui.QColor(255, 0, 0)
        palette.setColor(QtGui.QPalette.Midlight, head_q_color)
        palette.setColor(QtGui.QPalette.Highlight, head_q_color.lighter())
        palette.setColor(QtGui.QPalette.HighlightedText,  color.reverse_QColor(head_q_color))
        palette.setColor(QtGui.QPalette.AlternateBase, palette.color(QtGui.QPalette.Base).lighter())

        self.main_window_manager.install()
        mw.setWindowTitle("Smks Studio [{}]".format(self.session_name()))
        style.apply_temporary_palette(palette)

        desktop_geometry = app.desktop().availableGeometry()

        # Main window size
        mw.resize(desktop_geometry.width()*window_width_ratio, desktop_geometry.height()*window_height_ratio)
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
        """
        TODO : Initialize QMediaPlayer when kabaret starts, to avoid lag when first sound is played
        oui = QtMultimedia.QMediaPlayer(parent=app)
        oui.setMedia(QtMultimedia.QMediaContent("E:/system/profiles/rbandet/Desktop/smks_studio/"
        "smks_studio_home/python/smks_studio/resources/sounds/kaamelott/error/on_en_a_gros.mp3"))
        oui.play()
        """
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
                profile_file = os.path.join("./.profiling", "%s_%s_.log" % (getpass.getuser(), int(time.time())))
                with open(profile_file, 'w') as fd:
                    fd.write(s.getvalue())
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


def run_session(session_name, host, port, cluster_name, db, password, debug,
                window_width_ratio=0.4270838, window_height_ratio=0.75, head_color=None):
    session = SmksGuiSession(session_name=session_name, debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start(window_width_ratio, window_height_ratio, head_color=head_color)


if __name__ == '__main__':
    argv = sys.argv[1:]
    session_name, host, port, cluster_name, db, password, debug = configuration_from_preset(argv[0] if argv else '')
    run_session(session_name, host, port, cluster_name, db, password, debug)


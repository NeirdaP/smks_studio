import sys
import os
import getpass
import logging
from logging.handlers import SMTPHandler

from six import text_type as unicode

from qtpy import QtCore

from kabaret import flow

from kabaret.flow_button_pages.button_home import ButtonHome

from kabaret.app.actors.flow.generic_home_flow import Home, AbstractHomeRoot, ProjectsMap, CreateProjectAction
from kabaret.app.actors.flow.actor import Flow, FlowCmds, Cmd, Actor
from kabaret.app.ui import gui
from kabaret.app.ui.gui.widgets.session_toolbar import SessionToolBar
from kabaret.app import resources

from smks_studio.resources import gui as _ # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses

try:
    from kabaret.script_view import ScriptView
except ImportError:
    script_view = None
else:
    script_view = ScriptView

try:
    from kabaret.jobs import jobs_view
    from kabaret.jobs import jobs_actor
except ImportError:
    got_jobs = False
else:
    got_jobs = True

try:
    from kabaret.ingrid import ingrid_view
except ImportError:
    got_ingrid = False
else:
    got_ingrid = True


class SmksFlowCmds(FlowCmds):
    pass


@SmksFlowCmds.cmd
class Run_Action(Cmd):
    '''
    Runs the action 'oid' with button 'button'.
    '''

    def _decode(self, oid, button):
        self.oid = oid
        self.button = button

    def _execute(self):
        o = self.actor().get_object(self.oid)
        try:
            return o.run(self.button)
        except Exception as e:
            import traceback
            import logging
            import sys

            exc_type, exc_value, exc_traceback = sys.exc_info()
            d = {'traceback': ''.join(traceback.format_exception(exc_type, exc_value, exc_traceback))}
            logging.getLogger('kabaret.smks_studio').error("Error when running %s:\n%s - %s" %
                                                           (self.oid, e.__class__.__name__, unicode(e)),
                                                           extra=d)


class SmksFlow(Flow):

    def __init__(self, session, **kwargs):
        super(SmksFlow, self).__init__(session, **kwargs)
        self.actor_name = Flow.__name__
        self._session._register_actor(self)

    def _create_cmds(self):
        return SmksFlowCmds(self)


class CreateOrganProjectAction(CreateProjectAction):

    project_type = flow.Param('smks_studio.flow.organ.project.OrganProject').ui(editable=False)


class OrganProjectMap(ProjectsMap):

    create_organ_project = flow.Child(CreateOrganProjectAction)


class SmksHome(ButtonHome):
    welcome = flow.Label("<h3>Welcome in Kabaret %s !</h3>" % getpass.getuser())
    projects = flow.Child(OrganProjectMap)


class SmksHomeRoot(AbstractHomeRoot):
    Home = flow.Child(SmksHome)


class SmksSessionToolBar(SessionToolBar):

    SUPA_NETWORK = "https://sites.google.com/supamonks.com/supageneral?pli=1&authuser=1"
    SUPA_DISCORD = "https://discord.gg/armdDJP"
    SUPA_DISCORD_COMMAND = os.path.expanduser('~/AppData/Local/Discord/Update.exe')

    def __init__(self, *args, **kwargs):
        super(SmksSessionToolBar, self).__init__(*args, **kwargs)
        self.supa_network_btn = None
        self.supa_discord_btn = None

        self.launcher_btn = None
        self.launcher_dialog = None

        self.message_btn = None

        if os.path.isfile(os.path.realpath(SmksSessionToolBar.SUPA_DISCORD_COMMAND)):
            SmksSessionToolBar.SUPA_DISCORD_COMMAND = os.path.realpath(SmksSessionToolBar.SUPA_DISCORD_COMMAND) + ' --processStart Discord.exe'
        else:
            SmksSessionToolBar.SUPA_DISCORD_COMMAND = ''

        self.init_btns()

        actions = self.actions()
        sep_action = self.insertSeparator(actions[4])
        self.insertWidget(sep_action, self.launcher_btn)
        self.insertWidget(sep_action, self.supa_network_btn)
        self.insertWidget(sep_action, self.supa_discord_btn)
        self.insertWidget(sep_action, self.message_btn)

    def flow_view(self):
        from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView
        return self.session.find_view(FlowView.view_type_name())

    def init_btns(self):
        from qtpy import QtWidgets

        self.supa_network_btn = QtWidgets.QPushButton(self)
        icon = resources.get_icon(('icons.gui', 'supa_network'))
        self.supa_network_btn.setMinimumSize(30, 30)

        self.supa_network_btn.resize(30, 30)
        self.supa_network_btn.setIcon(icon)
        self.supa_network_btn.setIconSize(icon.actualSize(self.supa_network_btn.size()))
        self.supa_network_btn.clicked.connect(self.open_supa_network)

        self.supa_discord_btn = QtWidgets.QPushButton(self)
        icon = resources.get_icon(('icons.gui', 'discord'))
        self.supa_discord_btn.setMinimumSize(30, 30)

        self.supa_discord_btn.resize(30, 30)
        self.supa_discord_btn.setIcon(icon)
        self.supa_discord_btn.setIconSize(icon.actualSize(self.supa_discord_btn.size()))
        self.supa_discord_btn.clicked.connect(self.open_discord)

        self.launcher_btn = QtWidgets.QPushButton(self)
        icon = resources.get_icon(('icons.gui', 'apps'))
        self.launcher_btn.setMinimumSize(30, 30)

        self.launcher_btn.resize(30, 30)
        self.launcher_btn.setIcon(icon)
        self.launcher_btn.setIconSize(icon.actualSize(self.supa_network_btn.size()))
        self.launcher_btn.clicked.connect(self.open_launcher)

        if getpass.getuser() in ('firegreen', 'max', 'zwib'):
            self.message_btn = QtWidgets.QPushButton(self)
            icon = resources.get_icon(('icons.flow', 'note'))
            self.message_btn.setMinimumSize(30, 30)

            self.message_btn.resize(30, 30)
            self.message_btn.setIcon(icon)
            self.message_btn.setIconSize(icon.actualSize(self.supa_network_btn.size()))
            self.message_btn.clicked.connect(self.open_message_dialog)

    @classmethod
    def open_supa_network(cls):
        import webbrowser
        webbrowser.open(cls.SUPA_NETWORK)

    @classmethod
    def open_discord(cls):
        import os
        import time

        if cls.SUPA_DISCORD_COMMAND:
            os.system(cls.SUPA_DISCORD_COMMAND)
            time.sleep(2)
        os.startfile(cls.SUPA_DISCORD)

    def open_message_dialog(self):
        from qtpy.QtWidgets import QDialog, QVBoxLayout, QFormLayout, QDialogButtonBox, QLineEdit, QTextEdit
        import json

        dialog = QDialog(self.parentWidget())
        dialog.setWindowTitle('Send a message to Kabaret user(s)')
        main_layout = QVBoxLayout()
        form_layout = QFormLayout()
        form_layout.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        user_line_edit = QLineEdit(self)
        user_line_edit.setText('*')
        message_text = QTextEdit(self)
        message_text.setText('')

        form_layout.addRow("User(s) to send a message to", user_line_edit)
        form_layout.addRow("Message", message_text)

        main_layout.addLayout(form_layout)
        main_layout.addWidget(buttons)

        dialog.setLayout(main_layout)

        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        if dialog.exec_() == QDialog.Rejected:
            return
        self.session.publish(message=json.dumps(dict(
            user=user_line_edit.text(),
            content="%s send:\n\n%s" % (getpass.getuser(), message_text.toPlainText())
        )))

    def open_launcher(self):
        from qtpy import QtWidgets

        from smks_studio import launcher_dialog

        if self.launcher_dialog:
            self.launcher_dialog.close()

        try:
            self.launcher_dialog = launcher_dialog.LauncherDialog(self, self.session)
            self.launcher_dialog.show()
        except RuntimeError as e:
            QtWidgets.QMessageBox.critical(self, "Launcher error", str(e))


class MessageBoxLogger(logging.Handler):

    def __init__(self, window_parent=None):
        from qtpy import QtWidgets
        super(MessageBoxLogger, self).__init__()
        self.level_to_icon = {
            logging.NOTSET: QtWidgets.QMessageBox.NoIcon,
            logging.DEBUG: QtWidgets.QMessageBox.Information,
            logging.INFO: QtWidgets.QMessageBox.Information,
            logging.WARN: QtWidgets.QMessageBox.Warning,
            logging.ERROR: QtWidgets.QMessageBox.Critical,
            logging.CRITICAL: QtWidgets.QMessageBox.Critical,
        }
        self.window_parent = window_parent
        self.dialog = None

    def message_box(self):
        if self.dialog:
            return self.dialog

        from qtpy import QtWidgets

        self.dialog = QtWidgets.QMessageBox(self.window_parent)
        self.dialog.setStandardButtons(QtWidgets.QMessageBox.Ok)
        return self.dialog

    def emit(self, record):
        """
        Emit a record.
        """
        try:
            msg = self.format(record)
            message_box = self.message_box()
            message_box.setText(msg)
            message_box.setIcon(self.level_to_icon[record.levelno])
            if self.window_parent:
                self.window_parent.setWindowState((self.window_parent.windowState() & ~QtCore.Qt.WindowMinimized) | QtCore.Qt.WindowActive)
                self.window_parent.raise_()
                self.window_parent.activateWindow()
            message_box.exec_()
        except (KeyboardInterrupt, SystemExit):
            raise
        except:
            self.handleError(record)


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
        import traceback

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
        if user == '*' or getpass.getuser() in user.split(';'):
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

    LOG_PATH = './.errors'

    def __init__(self, session_name='Standalone', tick_every_ms=10, debug=False):
        super(SmksGuiSession, self).__init__(session_name, tick_every_ms, debug)
        self._orig_stdout = sys.stdout
        self._orig_stderr = sys.stderr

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
            handler = MessageBoxLogger(self.main_window_manager.main_window)
            handler.setLevel(logging.INFO)
            smks_logger.addHandler(handler)
            handler = logging.StreamHandler(open(os.path.join(self.LOG_PATH, "%s_%s_.log" % (getpass.getuser(), int(time.time()))), 'w'))
            handler.setLevel(logging.WARN)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)
            handler = MailLogger(("smtp.gmail.com", 465), 'supa.bugs@gmail.com', ['tickets@supamonks.com'],
                                 'Error Occurred !', credentials=('supa.bugs@gmail.com', 'supamonk09,'))
            handler.setLevel(logging.ERROR)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)
        else:
            handler = logging.StreamHandler(
                open(os.path.join(self.LOG_PATH, "%s_%s_.log" % (getpass.getuser(), int(time.time()))), 'w'))
            handler.setLevel(logging.DEBUG)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)

        k_logger.info("LOGGING START -> %s" % os.path.abspath(self.LOG_PATH))

    def end_log(self):
        sys.stdout.close()
        sys.stderr.close()
        sys.stdout = self._orig_stdout
        sys.stderr = self._orig_stderr

    def start(self):
        import logging
        from qtpy import QtWidgets

        app = QtWidgets.QApplication(sys.argv)
        QtWidgets.QApplication.setOrganizationName("Supamonks")
        QtWidgets.QApplication.setApplicationName("Kabaret")
        self.main_window_manager = self.create_window_manager()
        self.main_window_manager.install()

        self.start_log(self.debug_mode)
        timer = QtCore.QTimer(self.main_window_manager.main_window)
        timer.timeout.connect(self.tick)
        timer.start(self.tick_every_ms)

        while 1:
            try:
                app.exec_()
            except Exception as e:
                logging.getLogger('kabaret.smks_studio').critical(repr(e))
            else:
                break
        self.close()

    def close(self):
        if not self.debug_mode:
            self.end_log()
        try:
            super(SmksGuiSession, self).close()
        except Exception:
            pass

    def register_view_types(self):
        super(SmksGuiSession, self).register_view_types()

        type_name = self.register_view_type(SmksSessionToolBar)
        self.add_view(type_name)

        if script_view:
            type_name = self.register_view_type(script_view)
            self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

        if got_jobs:
            type_name = self.register_view_type(jobs_view.JobsView)
            self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

        if got_ingrid:
            type_name = self.register_view_type(ingrid_view.InGridView)
            self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        SmksFlow(self, CustomHomeRootType=SmksHomeRoot)

        MessageHandlerActor(self)

        if got_jobs:
            jobs_actor.Jobs(self)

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


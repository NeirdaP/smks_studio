'''
    smks_studio.organ Maya Startup Stuff
'''

import getpass
import logging
import os

_MWW = None
_SESSION = None


def clean_maya_covid():
    """
    https://forums.autodesk.com/t5/maya-forum/saving-file-creates-a-warning-in-chinese-characters/td-p/9731549
    We are aware of a script that is attempting to clean out a previous malicious code
    that was floating around a few months back
    """
    import maya.cmds as cmds
    import os

    script_nodes = cmds.ls("vaccine_gene", type="script")
    if script_nodes:
        print("REMOVE VIRUS %s" % script_nodes)
        cmds.delete(script_nodes)

    script_nodes = cmds.ls("breed_gene", type="script")
    if script_nodes:
        print("REMOVE VIRUS %s" % script_nodes)
        cmds.delete(script_nodes)

    jobs = cmds.scriptJob(lj=True) or []
    for job in jobs:
        if "leukocyte.antivirus()" in job:
            print("REMOVE VIRUS %s" % job)
            id = job.split(":")[0]
            if id.isdigit():
                cmds.scriptJob(k=int(id), f=True)

    user_scripts = os.path.join(cmds.internalVar(userAppDir=True), "scripts")
    for script in os.listdir(user_scripts):
        if 'vaccine' in script:
            script_path = os.path.join(user_scripts, script)
            print("REMOVE VIRUS %s" % script_path)
            os.remove(script_path)
        if script == 'userSetup.py':
            user_script = os.path.join(user_scripts, script)
            user_content = []
            with open(user_script) as fp:
                for line in fp.readlines():
                    if 'vaccine' not in line and 'leukocyte' not in line:
                        user_content.append(line)
                    else:
                        print("REMOVE VIRUS %s:%s" % (script, line))
            with open(user_script, 'w') as fp:
                fp.writelines(user_content)


def install_kabaret_ui_client():
    import maya.utils

    from kabaret.app.session import KabaretSession
    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package

    from smks_studio.flow.common.dcc_scripts.maya.gui.kabaret_gui import MayaFlowContextView, MayaWindowManager
    from smks_kabaret.flow.user import UserType

    global _SESSION

    class MayaMessageBoxLogger(logging.Handler):

        def __init__(self, window_manager=None):
            import re

            super(MayaMessageBoxLogger, self).__init__()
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
                self.window_parent.message_box(msg.replace('\n', '<br/>'), None, progress, info_level, id=namespace)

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

    class SmksMayaSession(KabaretSession):

        SAVE_DELAYS = [3600, 4000, 5000, 6000, 7000]
        SAVE_MESSAGES = [
            "Don't forget to save !",
            "<font color='orange'>Okay now</font>, you really should save "
            "<font color='#F05656'>if</font> <font color='white'>you</font> <font color='blue'>don't</font>"
            " want to <font color='green'>cry</font> by <font color='pink'>losing</font> your work !",
            "You have not yet saved your work. Are you joking with me ? ",
            "Seriously think about all these scenes made in Maya and "
            "which <b>didn't have the chance to be saved :'(</b> ! ",
            "Still unsaved ? Ok do whatever you want but I will remind you anyway !"
        ]

        REMINDER_GIFS = ["https://gph.is/10fDoPf", "https://gph.is/g/4o6B0Km",
                         "https://giphy.com/gifs/Aeromexico-social-buenfin-aeromexico-aeromxico-VCy2tBd9L75v6RLPlk",
                         "https://media.giphy.com/media/QmGXShnp19fAiooFqM/giphy.gif",
                         "https://giphy.com/gifs/snl-obamacare-iVDo6InQKyW8o",
                         "https://giphy.com/gifs/funny-cute-fail-BgBf6pW9qOgQU",
                         "https://gph.is/1K3j1tM", "https://gph.is/17a18SE",
                         "https://giphy.com/gifs/mrw-computer-NAcNfRrU6f2bC"]

        REMINDER_BLACK_LIST = (
            "llt",
            "max",
            "rbandet",
            "firegreen",
            "simonk",
            "acanis",
            "erenault",
            "rdebrie"
        )

        REMINDER_LONG_DELAY = 72000
        REMINDER_SHORT_DELAY = 36000

        @classmethod
        def file_modification_date(cls, path):
            """
            http://stackoverflow.com/a/39501288/1709587
            """

            import os
            import platform

            if not os.path.exists(path):
                return 0
            if platform.system() == 'Windows':
                return os.path.getmtime(path)
            else:
                stat = os.stat(path)
                return stat.st_mtime

        def __init__(self, session_name='Kabaret', tick_every_ms=100):
            import time

            super(SmksMayaSession, self).__init__(session_name, debug=False)
            self.main_window_manager = None
            self.tick_every_ms = tick_every_ms
            self.show_view_action = None
            self.last_save = time.time()
            self.last_reminder_time = time.time()
            self.kabaret_context = None
            self._message_box_handler = None
            self._session_timer = None
            self._end_callback_id = None
            self._save_callback_id = None

        def save_reminder(self, delay, message, next_reminder):
            import maya.cmds as cmds
            import time
            import functools

            from qtpy import QtCore

            DISABLE_REMINDER_BTN = "Do Not Ask For This Session"
            SAVE_LATER_BTN = "Later"

            file_path = cmds.file(q=True, sn=True)
            if file_path:
                self.last_save = max(self.last_save, self.file_modification_date(file_path))

            if cmds.file(q=True, modified=True) and (time.time() - self.last_reminder_time) > delay:
                if self.last_save > self.last_reminder_time:
                    self.last_reminder_time = time.time()
                    self.call_save_reminder(0)
                    return
                if not next_reminder:
                    save_btn = "Save"
                    buttons = [save_btn]
                else:
                    save_btn = "Let's Save Bro"
                    buttons = [DISABLE_REMINDER_BTN, SAVE_LATER_BTN, save_btn]

                try:
                    button = cmds.confirmDialog(title='Save Reminder',
                                                message="<h3>%s</h3>" % message,
                                                messageAlign="center",
                                                button=buttons,
                                                defaultButton=buttons[-1], cancelButton='Later',
                                                dismissString='Later')
                except:
                    import traceback
                    traceback.print_exc()
                    QtCore.QTimer.singleShot(
                        self.REMINDER_SHORT_DELAY,
                        functools.partial(self.save_reminder, delay, message, next_reminder)
                    )
                    return
                self.last_reminder_time = time.time()
                if button == save_btn:
                    cmds.file(save=True, type="mayaAscii")
                    self.last_save = time.time()
                    self.call_save_reminder(0)
                elif button != DISABLE_REMINDER_BTN:
                    QtCore.QTimer.singleShot(self.REMINDER_LONG_DELAY, next_reminder)
            else:
                QtCore.QTimer.singleShot(self.REMINDER_LONG_DELAY,
                                         functools.partial(self.save_reminder, delay, message,
                                                           next_reminder))

        def call_save_reminder(self, reminder_number):
            import functools
            import maya.cmds as cmds

            clean_maya_covid()

            if reminder_number == 3:
                file_path = cmds.file(q=True, sn=True)
                if file_path:
                    self.last_save = max(self.last_save, self.file_modification_date(file_path))
                if self.last_save < self.last_reminder_time:
                    self.save_last_reminder()
            if reminder_number >= len(self.SAVE_DELAYS):
                self.save_reminder(
                    self.SAVE_DELAYS[-1] + (reminder_number - len(self.SAVE_DELAYS)) *
                    self.SAVE_DELAYS[0],
                    self.SAVE_MESSAGES[-1],
                    functools.partial(self.call_save_reminder, reminder_number + 1))
            else:
                self.save_reminder(self.SAVE_DELAYS[reminder_number],
                                   self.SAVE_MESSAGES[reminder_number],
                                   functools.partial(self.call_save_reminder, reminder_number + 1))

        def save_last_reminder(self):
            import maya.cmds as cmds
            import random
            import time

            cmds.confirmDialog(title="Crash.",
                               message="Forbidden Memory Access. Segmentation fault occurred, Maya is about to close !",
                               icon="critical",
                               button=['OK'],
                               defaultButton='OK', cancelButton='OK', dismissString='OK'
                               )
            link_index = random.randint(0, len(self.REMINDER_GIFS) - 1)
            os.startfile(self.REMINDER_GIFS[link_index])
            time.sleep(3)

        def install_kabaret_menu(self):
            try:
                import maya.mel as mel  # UnresolvedImport
                import maya.cmds as cmds  # UnresolvedImport

                gMainWindow = mel.eval('$_=$gMainWindow')
                kMenu = cmds.menu("KabaretMenu", parent=gMainWindow, label="-[ K ]-")
                cmds.menuItem("ShowKabaretAction", parent=kMenu,
                              label="Show Kabaret Context", command=restart_and_show_kabaret)
            except RuntimeError:
                logging.getLogger('kabaret.organ.maya').error("Error occured when installing Kabaret Menu")

        def register_view_types(self):
            self.register_view_type(MayaFlowContextView)

            try:
                from browser_view.view import BrowserView
            except ImportError:
                pass
            else:
                self.register_view_type(BrowserView)
            self.install_kabaret_menu()

        def start_log(self, debug):
            import logging

            smks_logger = logging.getLogger('kabaret.smks_studio')

            self._message_box_handler = MayaMessageBoxLogger(self.main_window_manager)
            self._message_box_handler.setLevel(logging.INFO)
            smks_logger.addHandler(self._message_box_handler)

            if debug:
                smks_logger.setLevel(logging.DEBUG)

            smks_logger.debug("Start smks logging !")

        def start(self):
            from qtpy import QtCore
            from smks_studio.flow.common.dcc_scripts.maya.utils import OpenMaya
            from smks_studio.flow.common.dcc_scripts.maya import utils

            clean_maya_covid()
            utils.unload_useless_plugins()

            if not self.main_window_manager:
                self.main_window_manager = MayaWindowManager(self)
                self.main_window_manager.install()
                if self._message_box_handler:
                    self._message_box_handler.set_window_manager(self.main_window_manager)

            view = show_kabaret_context()
            if self.kabaret_context:
                print("CONTEXT LOADING %r" % self.kabaret_context.oid())
                try:
                    self.kabaret_context.on_maya_load()
                except (AttributeError, NotImplementedError):
                    print(" -- No custom loading")
                try:
                    self.kabaret_context.on_maya_save
                except AttributeError:
                    print(" -- No custom save")
                else:
                    self._save_callback_id = OpenMaya.MEventMessage.addEventCallback(
                        "SceneSaved", lambda *args: self.kabaret_context.on_maya_save()
                    )
                print("-----------------------------------------------")
            self._session_timer = QtCore.QTimer(view)
            self._session_timer.timeout.connect(self.tick)
            self._session_timer.start(self.tick_every_ms)

            self._end_callback_id = OpenMaya.MEventMessage.addEventCallback("quitApplication", self.maya_quit_callback)

            current_user = getpass.getuser()
            if current_user not in self.REMINDER_BLACK_LIST:
                print("SAVE REMINDER ACTIVE")
                self.call_save_reminder(0)
            else:
                print("SAVE REMINDER DISABLED")

        def maya_quit_callback(self, *args):
            from smks_kabaret.flow.actors import Run_Action
            Run_Action.save_analytics()

        def close(self):
            from smks_kabaret.flow.actors import Run_Action
            from smks_studio.flow.common.dcc_scripts.maya.utils import OpenMaya

            OpenMaya.MEventMessage.removeCallback(self._end_callback_id)
            self._session_timer.stop()
            Run_Action.save_analytics()

        def tick(self):
            super(SmksMayaSession, self).tick()
            self.main_window_manager.show_messages()

        def _on_cluster_connected(self):
            super(SmksMayaSession, self)._on_cluster_connected()
            self.dispatch_event(
                'cluster_connection',
                cluter_name=self._cluster_actor.get_cluster_name()
            )
            context_oid = os.environ.get('KABARET_CONTEXT_OID')
            if context_oid:
                self.kabaret_context = self.get_actor('Flow').get_object(context_oid)

        def _create_actors(self):
            '''
            Instanciate the session actors.
            Subclasses can override this to install customs actors or
            replace default ones.
            '''
            SmksFlow(self)

        def log(self, context, *words):
            if 'cluster' in context.lower():
                return
            super(SmksMayaSession, self).log(context, *words)

    print('Installing Kabaret Embedded Session')
    logging.getLogger('kabaret.smks_studio.maya').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksMayaSession(session_name="SmksMaya")
    _SESSION.cmds.Cluster.connect_from_env()

    try:
        current_user = _SESSION.cmds.Flow.current_user()
    except AttributeError:
        debug = False
    else:
        debug = UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.SUP)

    _SESSION.start_log(debug)
    maya.utils.executeDeferred('import %s as startup;startup._SESSION.start();' % __name__)


def install_kabaret_batch_client():
    from kabaret.app.session import KabaretSession
    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package

    global _SESSION

    class SmksMayaSession(KabaretSession):

        def _create_actors(self):
            '''
            Instanciate the session actors.
            Subclasses can override this to install customs actors or
            replace default ones.
            '''
            SmksFlow(self)

        def log(self, context, *words):
            return

    print('Installing Kabaret Embedded Session')
    logging.getLogger('kabaret.smks_studio.maya').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksMayaSession(session_name="SmksMaya")
    _SESSION.cmds.Cluster.connect_from_env()
    clean_maya_covid()


def install_env():
    if not _SESSION:
        logging.getLogger('kabaret.smks_studio.maya').warning("No Kabaret session found !")
        return

    print("Install environment: %r" % os.environ['KABARET_ENVIRONMENT_OID'])
    try:
        _SESSION.cmds.Flow.call(os.environ['KABARET_ENVIRONMENT_OID'], 'install', (), {})
    except:
        import traceback
        traceback.print_exc()


def generic_init():
    import sys
    import maya.cmds  # @UnresolvedImport
    from smks_studio.utils.python.install_env import install_maya_python_environment
    from smks_studio.flow.common.dcc_scripts.maya import utils
    install_maya_python_environment()

    utils.unload_useless_plugins()

    if not maya.cmds.about(batch=True):
        for plugin in ['AbcImport', 'AbcExport', 'cgfxShader']:
            if not maya.cmds.pluginInfo(plugin, loaded=True, q=True):
                maya.cmds.loadPlugin(plugin)

    # prevent incremental save
    maya.cmds.optionVar(iv=("isIncrementalSaveEnabled", 0))

    if not maya.cmds.about(batch=True):
        install_kabaret_ui_client()
    else:
        install_kabaret_batch_client()

    install_env()

    for path in os.getenv("PYTHONPATH", "").split(';'):
        if path not in sys.path:
            sys.path.append(path)


def show_kabaret_context(*args):
    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView

    global _SESSION

    session = _SESSION
    if not _SESSION:
        install_kabaret_ui_client()
    _SESSION.cmds.Flow.ls(os.environ['KABARET_ENVIRONMENT_OID'], context='Flow.details')
    view = session.find_view(FlowView.view_type_name(), create=True)
    if view:
        view.show()
        view.parentWidget().show()
    return view


def restart_and_show_kabaret(*args):
    import sys
    import smks_studio.flow
    from smks_studio.utils.python import rreload
    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView

    global _SESSION

    if _SESSION:
        try:
            view = _SESSION.find_view(FlowView.view_type_name())
        except ValueError:
            view = None
        if view:
            view.close()
            del view

        _SESSION.cmds.Flow.flush_projects()
        del _SESSION
        _SESSION = None

        rreload(smks_studio.flow)

    return show_kabaret_context()

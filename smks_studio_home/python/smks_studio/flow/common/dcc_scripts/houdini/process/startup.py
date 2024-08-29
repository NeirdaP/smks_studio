import os
import logging
_SESSION = None


def generic_init():
    import sys
    import hou  # @UnresolvedImport
    from smks_studio.utils.python.install_env import install_houdini_python_environment

    install_houdini_python_environment()

    if not hou.applicationName() == "hbatch":
        install_kabaret_ui_client()
    else:
        install_kabaret_batch_client()

    install_env()

    for path in os.getenv("PYTHONPATH", "").split(';'):
        if path not in sys.path:
            sys.path.append(path)


def install_kabaret_ui_client():
    import hdefereval

    from kabaret.app.session import KabaretSession
    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package

    from smks_studio.flow.common.dcc_scripts.houdini.gui.kabaret_gui import HoudiniFlowContextView, HoudiniWindowManager
    from smks_kabaret.flow.user import UserType

    global _SESSION

    class HoudiniMessageBoxLogger(logging.Handler):

        def __init__(self, window_manager=None):
            import re

            super(HoudiniMessageBoxLogger, self).__init__()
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

    class SmksHoudiniSession(KabaretSession):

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

            super(SmksHoudiniSession, self).__init__(session_name, debug=False)
            self.main_window_manager = None
            self.tick_every_ms = tick_every_ms
            self.show_view_action = None
            self.last_save = time.time()
            self.last_reminder_time = time.time()
            self.kabaret_context = None
            self._message_box_handler = None

        def _on_cluster_connected(self):
                    super(SmksHoudiniSession, self)._on_cluster_connected()
                    self.dispatch_event(
                        'cluster_connection',
                        cluter_name=self._cluster_actor.get_cluster_name()
                    )
                    context_oid = os.environ.get('KABARET_CONTEXT_OID')
                    if context_oid:
                        self.kabaret_context = self.get_actor('Flow').get_object(context_oid)

        def register_view_types(self):
            self.register_view_type(HoudiniFlowContextView)

            try:
                from browser_view.view import BrowserView
            except ImportError:
                pass
            else:
                self.register_view_type(BrowserView)

        def start_log(self, debug):
            import logging

            smks_logger = logging.getLogger('kabaret.smks_studio')

            self._message_box_handler = HoudiniMessageBoxLogger(self.main_window_manager)
            self._message_box_handler.setLevel(logging.INFO)
            smks_logger.addHandler(self._message_box_handler)

            if debug:
                smks_logger.setLevel(logging.DEBUG)

            smks_logger.debug("Start smks logging !")

        def start(self):

            if not self.main_window_manager:
                self.main_window_manager = HoudiniWindowManager(self)
                self.main_window_manager.install()
                if self._message_box_handler:
                    self._message_box_handler.set_window_manager(self.main_window_manager)

            create_kabaret_context_view()
            create_kabaret_context_panel()
            if self.kabaret_context:
                print("CONTEXT LOADING %r" % self.kabaret_context.oid())
                try:
                    self.kabaret_context.on_houdini_load()
                except (AttributeError, NotImplementedError):
                    print(" -- No custom loading")
                print("-----------------------------------------------")

        def _create_actors(self):
            """
            Instanciate the session actors.
            Subclasses can override this to install customs actors or
            replace default ones.
            """
            SmksFlow(self)

        def log(self, context, *words):
            if 'cluster' in context.lower():
                return
            super(SmksHoudiniSession, self).log(context, *words)

    print('Installing Kabaret Embedded Session')
    logging.getLogger('kabaret.smks_studio.houdini').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksHoudiniSession(session_name="SmksHoudini")
    _SESSION.cmds.Cluster.supa_connect_from_env()

    try:
        current_user = _SESSION.cmds.Flow.current_user()
    except AttributeError:
        debug = False
    else:
        debug = UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.SUP)

    _SESSION.start_log(debug)

    hdefereval.executeDeferred(houdini_execute_on_startup)


def install_kabaret_batch_client():
    from kabaret.app.session import KabaretSession
    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package
    from smks_kabaret.flow.cluster import ClusterWithCredentials

    global _SESSION

    class SmksHoudiniSession(KabaretSession):

        def _create_actors(self):
            '''
            Instanciate the session actors.
            Subclasses can override this to install customs actors or
            replace default ones.
            '''
            SmksFlow(self)
            ClusterWithCredentials(self)

        def log(self, context, *words):
            return

    print('Installing Kabaret Embedded Session')
    logging.getLogger('kabaret.smks_studio.houdini').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksHoudiniSession(session_name="SmksHoudini")
    _SESSION.cmds.Cluster.supa_connect_from_env()


def houdini_execute_on_startup():
    _SESSION.start()


def install_env():
    if not _SESSION:
        logging.getLogger('kabaret.smks_studio.houdini').warning("No Kabaret session found !")
        return

    print("Install environment: %r" % os.environ['KABARET_ENVIRONMENT_OID'])
    try:
        _SESSION.cmds.Flow.call(os.environ['KABARET_ENVIRONMENT_OID'], 'install', (), {})
    except:
        import traceback
        traceback.print_exc()


def create_kabaret_context_view(*args):
    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView

    global _SESSION

    session = _SESSION
    if not _SESSION:
        install_kabaret_ui_client()
    _SESSION.cmds.Flow.ls(os.environ['KABARET_ENVIRONMENT_OID'], context='Flow.details')
    view = session.find_view(FlowView.view_type_name(), create=True)

    return view


def create_kabaret_context_panel():
    import hou
    from smks_studio.flow.common.dcc_scripts.houdini import python_panels
    kabaret_context_xml_path = os.path.join(os.path.dirname(python_panels.__file__), "kabaret_context.pypanel")
    pypanel = hou.pypanel.interfacesInFile(kabaret_context_xml_path)[0]
    pane_int = max(0, len(hou.ui.curDesktop().panes())-1)
    pane = hou.ui.curDesktop().panes()[pane_int]
    # find installed kabaret context python panel
    python_panel = pane.createTab(hou.paneTabType.PythonPanel)
    python_panel.setIsCurrentTab()
    python_panel.showToolbar(False)
    python_panel.setActiveInterface(pypanel)

import logging
import os

from kabaret.app.session import KabaretSession
from smks_kabaret.flow.actors import SmksFlow
from smks_kabaret.flow.cluster import ClusterWithCredentials

from ..utils import install_resolve_api


SESSION = None


class SmksResolveSession(KabaretSession):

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
        super(SmksResolveSession, self).__init__(session_name, debug=False)
        self.main_window_manager = None
        self.tick_every_ms = tick_every_ms
        self.kabaret_context = None
        self._end_callback_id = None
        self._message_box_handler = None
        self._session_timer = None

    def install_kabaret_menu(self):
        pass

    def register_view_types(self):
        from smks_studio.flow.common.dcc_scripts.resolve.gui.flow_view import ResolveFlowView
        self.register_view_type(ResolveFlowView)

    def _on_cluster_connected(self):
        super(SmksResolveSession, self)._on_cluster_connected()
        self.dispatch_event(
            'cluster_connection',
            cluter_name=self._cluster_actor.get_cluster_name()
        )
        context_oid = os.environ.get('KABARET_CONTEXT_OID')
        print("CONTEXT", context_oid)

        if context_oid:
            self.kabaret_context = self.get_actor('Flow').get_object(context_oid)

    def load_context(self):
        if self.kabaret_context:
            print("CONTEXT LOADING %r" % self.kabaret_context.oid())
            try:
                self.kabaret_context.on_resolve_load
            except (AttributeError, NotImplementedError):
                print(" -- No custom loading")
            else:
                self.kabaret_context.on_resolve_load()
            print("-----------------------------------------------")

    def start_log(self, debug):
        from smks_studio.gui.message_box_logger import MessageBoxLogger
        import logging

        smks_logger = logging.getLogger('kabaret.smks_studio')

        self._message_box_handler = MessageBoxLogger(self.main_window_manager)
        self._message_box_handler.setLevel(logging.INFO)
        smks_logger.addHandler(self._message_box_handler)

        if debug:
            smks_logger.setLevel(logging.DEBUG)

        smks_logger.debug("Start smks logging !")

    def start(self, debug=False):
        from qtpy import QtCore
        from smks_studio.flow.common.dcc_scripts.resolve.gui.kabaret_gui import ResolveWindowManager

        self.start_log(debug)
        if not self.main_window_manager:
            self.main_window_manager = ResolveWindowManager(self)
            self.main_window_manager.install()
            if self._message_box_handler:
                self._message_box_handler.set_window_manager(self.main_window_manager)

        view = show_kabaret_context()

        self._session_timer = QtCore.QTimer(view)
        self._session_timer.timeout.connect(self.tick)
        self._session_timer.start(self.tick_every_ms)

    def tick(self):
        super(SmksResolveSession, self).tick()
        self.main_window_manager.show_messages()
        self.main_window_manager.show_finished_jobs()

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        SmksFlow(self)
        ClusterWithCredentials(self)

    def log(self, context, *words):
        if 'cluster' in context.lower():
            return
        super(SmksResolveSession, self).log(context, *words)


def install_kabaret_client():
    global SESSION

    print('Installing Kabaret Embedded Session')
    logging.getLogger('kabaret.smks_studio.resolve').debug('Installing Kabaret Embedded Session')
    SESSION = SmksResolveSession(session_name="SmksResolve")
    SESSION.cmds.Cluster.supa_connect_from_env()

    return SESSION


def show_kabaret_context(debug=False):
    from kabaret.app.ui.gui.widgets.flow.flow_view import FlowView
    from smks_kabaret.flow.user import UserType

    try:
        import DaVinciResolveScript
    except ImportError:
        install_resolve_api()

    if not SESSION:
        session = install_kabaret_client()

        try:
            current_user = session.cmds.Flow.current_user()
        except AttributeError:
            debug = False
        else:
            debug = UserType.get_level_of(current_user['type']) \
                    >= UserType.get_level_of(UserType.SUP)
        session.start(debug)
    else:
        session = SESSION

    view = session.find_view(FlowView.view_type_name(), create=True)
    if view:
        view.show()
    return view

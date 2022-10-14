import logging
import os

from kabaret.app.session import KabaretSession
from smks_kabaret.flow.actors import SmksFlow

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
        self.SESSION_timer = None
        self._end_callback_id = None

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

    def start_log(self, debug):
        import logging

        smks_logger = logging.getLogger('kabaret.smks_studio')

        if debug:
            smks_logger.setLevel(logging.DEBUG)

        smks_logger.debug("Start smks logging !")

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

    def start(self, debug=False):
        from smks_studio.flow.common.dcc_scripts.resolve.gui.kabaret_gui import \
            ResolveWindowManager

        self.register_view_types()

        if not self.main_window_manager:
            self.main_window_manager = ResolveWindowManager(self)
            self.main_window_manager.install()

    def resolve_quit_callback(self, *args):
        from smks_kabaret.flow.actors import Run_Action
        Run_Action.save_analytics()

    def close(self):
        from smks_kabaret.flow.actors import Run_Action

        self.SESSION_timer.stop()
        Run_Action.save_analytics()

    def tick(self):
        super(SmksResolveSession, self).tick()
        self.main_window_manager.show_messages()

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
        super(SmksResolveSession, self).log(context, *words)


def install_kabaret_client():
    from smks_kabaret.flow.user import UserType

    global SESSION

    print('Installing Kabaret Embedded Session')
    logging.getLogger('kabaret.smks_studio.resolve').debug('Installing Kabaret Embedded Session')
    SESSION = SmksResolveSession(session_name="SmksResolve")
    SESSION.cmds.Cluster.connect_from_env()

    try:
        current_user = SESSION.cmds.Flow.current_user()
    except AttributeError:
        debug = False
    else:
        debug = UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.SUP)

    SESSION.start(debug)
    return SESSION

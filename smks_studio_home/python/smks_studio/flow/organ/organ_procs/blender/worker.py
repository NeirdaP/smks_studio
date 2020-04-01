'''
    smks_studio.organ blender Startup Stuff
'''
import os
import logging
from threading import Timer, Thread

_MWW = None
_SESSION = None


bl_info = {
    "name": "Kabaret Context",
    "description": "",
    "author": "supamonks",
    "version": (0, 0, 1),
    "location": "3D View > Tools",
    "category": "Development"
}


def install_kabaret_client():
    import bpy

    from kabaret.app.session import KabaretSession

    class SmksBlenderSession(KabaretSession):

        class EventThread(Thread):

            def __init__(self, session, tick_every_ms):
                super(SmksBlenderSession.EventThread, self).__init__()
                self._session = session
                self._interval = tick_every_ms/1000.0
                self._continue = True

            def stop(self):
                self._continue = False

            def run(self) -> None:
                import time
                while self._continue:
                    self._session.tick()
                    time.sleep(self._interval)
                    try:
                        bpy.context.scene
                    except:
                        break

        @classmethod
        def get_context_oid(cls):
            return os.environ.get('KABARET_CONTEXT_OID')

        def __init__(self, session_name='Kabaret', tick_every_ms=100):
            super(SmksBlenderSession, self).__init__(session_name)
            self.main_window_manager = None
            self._event_thread = self.EventThread(self, tick_every_ms)
            self.show_view_action = None
            self.blender_properties = {}

        def __del__(self):
            if self._event_thread.is_alive():
                self.close()

        def close(self):
            self._event_thread.stop()
            self._event_thread.join(1)
            super(SmksBlenderSession, self).close()

        def register_view_types(self):
            pass

        def create_view(self, **kwargs):
            pass

        def _context_load(self):
            context_oid = self.get_context_oid()
            logging.getLogger("kabaret.smks_studio.blender").info("Context %r loading" % context_oid)
            try:
                self.cmds.Flow.call(context_oid, "load", [], dict())
            except Exception:
                import traceback
                logging.getLogger("kabaret.smks_studio.blender")\
                    .info("Context %r loading failed:\n%s" % (context_oid, traceback.format_exc()))
            else:
                logging.getLogger("kabaret.smks_studio.blender").info("Context %r loaded" % context_oid)

        def start(self):
            self._context_load()

        def _on_cluster_connected(self):
            super(SmksBlenderSession, self)._on_cluster_connected()
            self.dispatch_event(
                'cluster_connection',
                cluter_name=self._cluster_actor.get_cluster_name()
            )

        def log(self, context, *words):
            if 'cluster' in context.lower():
                return
            super(SmksBlenderSession, self).log(context, *words)

    logging.getLogger('kabaret.smks_studio.blender').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksBlenderSession(session_name="SmksBlender")
    _SESSION.cmds.Cluster.connect_from_env()

    _SESSION.register_view_types()
    _SESSION.start()


def main():
    install_kabaret_client()


if __name__ == '__main__':
    main()

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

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
    import third_party
    import sys

    third_party.activate_kabaret_blender_session()
    print(sys.path)

    from blender_session.session import BlenderEmbeddedSession

    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package

    global _SESSION

    class SmksBlenderSession(BlenderEmbeddedSession):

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
            import kabaret

            super(SmksBlenderSession, self).__init__(self.get_context_oid(), session_name)
            self.main_window_manager = None
            self._event_thread = self.EventThread(self, tick_every_ms)
            self.show_view_action = None
            self.blender_properties = {}
            kabaret.session = self
            print("Kabaret session registered with Context %s" % self.home_oid)

        def __del__(self):
            if self._event_thread.is_alive():
                self.close()

        def close(self):
            self._event_thread.stop()
            self._event_thread.join(1)
            super(SmksBlenderSession, self).close()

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
            from blender_session.session.flow_view import FlowView

            super(SmksBlenderSession, self).start()
            bpy.app.timers.register(self._context_load, first_interval=2)  # need to be run after due to restricted data
            self._event_thread.start()
            print(self._view_types)
            view = self.find_view(FlowView.view_type_name())
            view.show("SEQUENCE_EDITOR")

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

        def _create_actors(self):
            '''
            Instanciate the session actors.
            Subclasses can override this to install customs actors or
            replace default ones.
            '''
            SmksFlow(self)

    logging.getLogger('kabaret.smks_studio.blender').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksBlenderSession(session_name="SmksBlender")
    _SESSION.cmds.Cluster.connect_from_env()

    _SESSION.start()


def main():
    install_kabaret_client()


def register():
    import os
    import sys

    for path in os.getenv("PYTHONPATH", '').split(';'):
        sys.path.append(path)
        print(path)

    from smks_studio.flow.organ.utils.python.install_env import install_python_environment

    logging.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_python_environment()

    install_kabaret_client()


if __name__ == '__main__':
    main()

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
    from blender_session.session import BlenderEmbeddedSession

    class SmksBlenderSession(BlenderEmbeddedSession):

        @classmethod
        def get_context_oid(cls):
            return os.environ.get('KABARET_CONTEXT_OID')

        def __init__(self, session_name='Kabaret'):
            import kabaret

            super(SmksBlenderSession, self).__init__(self.get_context_oid(), session_name)
            kabaret.session = self
            print("Kabaret session registered with Context %s" % self.home_oid)

        def _context_load(self):
            logger = logging.getLogger("kabaret.smks_studio.blender")
            context_oid = self.get_context_oid()
            logger.info("Context %r loading" % context_oid)
            try:
                self.cmds.Flow.call(context_oid, "load", [], dict())
            except Exception:
                import traceback
                logger.info("Context %r loading failed:\n%s" % (context_oid, traceback.format_exc()))
            else:
                logger.info("Context %r loaded" % context_oid)

        def start(self):
            super(SmksBlenderSession, self).start()
            self._context_load()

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

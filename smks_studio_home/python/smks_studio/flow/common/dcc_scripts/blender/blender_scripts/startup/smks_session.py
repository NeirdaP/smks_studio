"""
smks_studio.organ blender Startup Stuff

.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

import os
import logging
import bpy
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


class SMKS_OT_Report(bpy.types.Operator):
    """Quick jump to Item"""

    bl_idname = "smks.report"
    bl_label = "smks.report"

    message: bpy.props.StringProperty()
    icon: bpy.props.StringProperty()

    def execute(self, context):
        self.report({self.icon}, self.message)
        return {"FINISHED"}


class MessageBoxLogger(logging.Handler):

    LEVEL_TO_ICON = {
        logging.NOTSET: "NONE",
        logging.DEBUG: "DEBUG",
        logging.INFO: "INFO",
        logging.WARN: "INFO",
        logging.ERROR: "ERROR",
        logging.CRITICAL: "ERROR",
    }

    def __init__(self, session):
        super(MessageBoxLogger, self).__init__()
        bpy.utils.register_class(SMKS_OT_Report)
        self.session = session

    @classmethod
    def message_box(cls, message="", title="Message Box", info_level=logging.INFO):
        import bpy

        def draw(self, context):
            self.layout.label(text=message)

        bpy.ops.smks.report(icon=cls.LEVEL_TO_ICON[info_level], message=message)
        bpy.context.window_manager.popup_menu(draw, title=title, icon=cls.LEVEL_TO_ICON[info_level])

    def emit(self, record):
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
            self.message_box(msg, "Kabaret INFO", record.levelno)
        except (KeyboardInterrupt, SystemExit):
            raise
        except:
            self.handleError(record)
            raise


def install_kabaret_client():
    import bpy
    import third_party
    import sys

    third_party.activate_kabaret_blender_session()

    from blender_session.session import BlenderEmbeddedSession

    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package

    global _SESSION

    class SmksBlenderSession(BlenderEmbeddedSession):

        @classmethod
        def get_context_oid(cls):
            return os.environ.get('KABARET_CONTEXT_OID', '')

        def __init__(self, session_name='Kabaret'):
            import kabaret

            if bpy.app.background:
                super(SmksBlenderSession, self).__init__(self.get_context_oid(), session_name, debug=True)
            else:
                super(SmksBlenderSession, self).__init__(self.get_context_oid(), session_name)

                smks_logger = logging.getLogger('kabaret.smks_studio')
                smks_logger.setLevel(logging.DEBUG)
                handler = MessageBoxLogger(self)
                handler.setLevel(logging.INFO)
                smks_logger.addHandler(handler)

            kabaret.session = self
            print("Kabaret session registered with Context %s" % self.home_oid)

        def _context_load(self):
            logger = logging.getLogger("kabaret.smks_studio.blender")
            context_oid = self.get_context_oid()
            logger.info("Context %r loading" % context_oid)
            try:
                self.cmds.Flow.call(context_oid, "load", [], dict())
            except Exception as e:
                logger.info("Context %r loading failed:\n%s" % (context_oid, e))
            else:
                logger.info("Context %r loaded" % context_oid)

        def start(self):
            if bpy.app.background:
                self._context_load()
            else:
                super(SmksBlenderSession, self).start()
                bpy.app.timers.register(self._context_load, first_interval=1.0, persistent=True)

        def create_view(self, **kwargs):
            from blender_session.session.flow_view import FlowView
            view = self.find_view(FlowView.view_type_name())
            view.show(**kwargs)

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

    from smks_studio.utils.python.install_env import install_blender_environment

    logger = logging.getLogger('kabaret.smks_studio.blender')
    logger.addHandler(logging.StreamHandler(sys.stdout))
    logger.setLevel(logging.DEBUG)

    logger.debug("-" * 6 + " SMKS INITIALISATION " + "-" * 6)
    install_blender_environment()

    install_kabaret_client()


if __name__ == '__main__':
    main()

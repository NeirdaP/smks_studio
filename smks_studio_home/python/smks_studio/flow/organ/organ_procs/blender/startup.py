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
    from kabaret.app.ui.view import ViewMixin

    global _SESSION

    class FlowContextView(ViewMixin):

        @classmethod
        def get_context_oid(cls):
            return os.environ.get('KABARET_CONTEXT_OID')

        @classmethod
        def view_type_name(cls):
            return "FlowView"

        def __init__(self, session, view_id=None):
            super(FlowContextView, self).__init__(session, view_id)
            self._context_oid = self.get_context_oid()
            self.report_flag = bpy.props.BoolProperty(name="Report", default=True)
            self._properties = {
                "report_flag": self.report_flag
            }

        def properties(self):
            return self._properties.items()

    class SMKS_OT_Context(bpy.types.Operator):

        bl_idname = "smks.kabaret_context"
        bl_label = "Kabaret Context"
        bl_options = {'REGISTER'}
        properties = dict()

        SESSION = None

        def __init__(self, *args, **kwargs):
            super(SMKS_OT_Context, self).__init__(*args, **kwargs)
            self.view = None
            logging.getLogger("kabaret.smks_studio.blender").info("%r loaded" % self)


        @classmethod
        def poll(cls, context):
            return True

        def execute(self, context):  # Runs by default
            if self.view.report_flag:
                self.report({'INFO'}, "Hello World")
            else:
                print("Hello World")
            return {'FINISHED'}

        def invoke(self, context, event):
            self.view = self.SESSION.find_view("FlowView")
            return context.window_manager.invoke_props_dialog(self)

        def draw(self, context):
            layout = self.layout
            for property in self.properties.keys():
                layout.prop(self, property)

    class SMKS_PT_Context(bpy.types.Panel):

        bl_idname = "SMKS_PT_Context"
        bl_label = "Kabaret Context"
        bl_space_type = 'VIEW_3D'
        bl_region_type = 'UI'
        bl_category = "SMKS"

        def __init__(self, *args, **kwargs):
            super(SMKS_PT_Context, self).__init__(*args, **kwargs)
            logging.getLogger("kabaret.smks_studio.blender").info("%r loaded" % self)

        def draw(self, context):
            self.layout.label(text="Hello World")

    class SmksBlenderSession(KabaretSession):

        class EventThread(Thread):

            def __init__(self, session, tick_every_ms):
                super(SmksBlenderSession.EventThread, self).__init__()
                self._session = session
                self._interval = tick_every_ms
                self._continue = True

            def stop(self):
                self._continue = False

            def run(self) -> None:
                import time
                while self._continue:
                    self._session.tick()
                    time.sleep(self._interval)

        class BlenderWindowManager(object):

            @classmethod
            def create_window(cls, session, parent=None):
                manager = cls(session)
                return manager

            def __init__(self, session):
                super(SmksBlenderSession.BlenderWindowManager, self).__init__()
                self.session = session

            def install(self):
                SMKS_OT_Context.SESSION = self.session
                bpy.utils.register_class(SMKS_OT_Context)
                bpy.utils.register_class(SMKS_PT_Context)
                self.session.register_view_types()

            def update_title(self):
                pass

            def find_docked_view(self, dock, view):
                return None

        def __init__(self, session_name='Kabaret', tick_every_ms=100):
            super(SmksBlenderSession, self).__init__(session_name)
            self.main_window_manager = None
            self._event_thread = self.EventThread(self, tick_every_ms)
            self.show_view_action = None

        def install_kabaret_menu(self):
            pass

        def register_view_types(self):
            self.register_view_type(FlowContextView)
            self.install_kabaret_menu()

        def _context_load(self, view):
            if not bpy.context.window:
                context_oid = view.get_context_oid()
                self.cmds.Flow.call(context_oid, "load", [], dict())
                logging.getLogger("kabaret.smks_studio.blender").info("Context %r loaded" % context_oid)

        def start(self):
            view = show_kabaret_context()
            Timer(1.0, self._context_load, args=(view, )).start()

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

    _SESSION.start()


def generic_init():
    install_kabaret_client()


def show_kabaret_context(*args):
    global _SESSION

    session = _SESSION
    if not _SESSION:
        install_kabaret_client()
        return
    if not session.main_window_manager:
        session.main_window_manager = session.BlenderWindowManager(session)
        session.main_window_manager.install()

    view = session.find_view("FlowView", create=True)
    return view


if __name__ == '__main__':
    install_kabaret_client()

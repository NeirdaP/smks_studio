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

    class SMKS_PT_Context(bpy.types.Panel):

        bl_idname = "SMKS_PT_Context"
        bl_label = "Kabaret Context"
        bl_space_type = 'VIEW_3D'
        bl_region_type = 'UI'
        bl_category = "SMKS"

        VIEW = None

        def __init__(self, *args, **kwargs):
            super(SMKS_PT_Context, self).__init__(*args, **kwargs)
            view = self.VIEW
            self.properties = []
            self.actions = []
            if view:
                for prop_name in view.properties():
                    self.properties.append(prop_name)
                for action_id, ui, attributes in view.actions():
                    self.actions.append((action_id, ui, attributes))

        def draw(self, context):
            for prop_name in self.properties:
                self.layout.prop(bpy.context.scene.smks_properties, prop_name)
            for action_id, ui, attributes in self.actions:
                operator = self.layout.operator(action_id, text=ui.get("label", "Button"))
                for key, value in attributes.items():
                    setattr(operator, key, value)

    class FlowActionOperator(bpy.types.Operator):
        bl_idname = "smks.flow_operator"
        bl_label = "Flow Action"

        oid: bpy.props.StringProperty()

        SESSION = None

        def execute(self, context):
            oid = self.oid
            session = self.SESSION
            if not session.cmds.Flow.action_needs_dialog(oid):
                result = session.cmds.Flow.run_action(oid, None)
            else:
                relation_name = oid.rsplit('/', 1)[-1].lower()
                idname = "flow_action_" + relation_name
                ui_config = session.cmds.Flow.get_object_ui(oid)

                class DialogOperator(bpy.types.Operator):
                    bl_idname = "smks.%s" % idname
                    bl_label = ui_config.get("label", None) or relation_name.title()
                    OID = oid
                    SESSION = session
                    properties = []
                    actions = []

                    @classmethod
                    def init(cls):
                        view = cls.SESSION.find_view(FlowContextView.view_type_name())
                        if view:
                            for prop_name in view.properties(cls.OID):
                                cls.properties.append(prop_name)
                            for action_id, ui, attributes in view.actions(cls.OID):
                                cls.actions.append((action_id, ui, attributes))

                    def draw(self, context):
                        for prop_name in self.properties:
                            self.layout.prop(bpy.context.scene.smks_properties, prop_name)
                        for action_id, ui, attributes in self.actions:
                            operator = self.layout.operator(action_id, text=ui.get("label", "Button"))
                            for key, value in attributes.items():
                                setattr(operator, key, value)

                    def execute(self, context):
                        message = "Great"
                        self.report({'INFO'}, message)
                        return {'FINISHED'}

                    def invoke(self, context, event):
                        wm = context.window_manager
                        return wm.invoke_props_dialog(self)

                bpy.utils.register_class(DialogOperator)
                DialogOperator.init()
                getattr(bpy.ops.smks, idname)('INVOKE_DEFAULT')
            return {'FINISHED'}

    class FlowContextView(ViewMixin):

        @classmethod
        def get_context_oid(cls):
            return os.environ.get('KABARET_CONTEXT_OID')

        @classmethod
        def view_type_name(cls):
            return "FlowView"

        def __init__(self, session, view_id=None):
            super(FlowContextView, self).__init__(session, view_id)

            class _SmksPropertyGroup(bpy.types.PropertyGroup):
                pass

            self._context_oid = self.get_context_oid()
            self.panel_base_class = SMKS_PT_Context

            self.SmksPropertyGroup = _SmksPropertyGroup
            self.SmksPropertyGroup.show_hidden_relations = bpy.props.BoolProperty(name="Show Protected",
                                                                           default=False)
            self.SmksPropertyGroup.show_protected_relations = bpy.props.BoolProperty(name="Show Hidden",
                                                                           default=False)

            FlowActionOperator.SESSION = self.session
            bpy.utils.register_class(FlowActionOperator)

            bpy.utils.register_class(self.SmksPropertyGroup)
            bpy.types.Scene.smks_properties = bpy.props.PointerProperty(type=self.SmksPropertyGroup)
            self._properties = ["show_hidden_relations", "show_protected_relations"]

        def properties(self, oid=None):
            properties = self._properties
            if oid is None:
                oid = self.get_context_oid()
            relations, mapped_names = self.session.cmds.Flow.ls(
                oid,
                show_hidden=bpy.context.scene.smks_properties.show_hidden_relations,
                show_protected=bpy.context.scene.smks_properties.show_protected_relations,
                context='Flow.details'
            )

            for (
                    relation_name, relation_type,
                    is_action, is_map, ui_config,
            ) in relations:
                related_oid = oid + '/' + relation_name
                if relation_type in ('Param', 'Computed'):
                    if relation_type == 'Computed':
                        ui_config["editable"] = False
                    if "label" not in ui_config:
                        ui_config["label"] = relation_name.title()
                    property_id = related_oid.replace('/', '_')
                    property_type = bpy.props.StringProperty

                    setattr(bpy.types._SmksPropertyGroup, property_id, property_type(name=ui_config.get("label")))
                    properties.append(property_id)
            return properties

        def actions(self, oid=None):
            if oid is None:
                oid = self.get_context_oid()
            relations, mapped_names = self.session.cmds.Flow.ls(
                oid,
                show_hidden=bpy.context.scene.smks_properties.show_hidden_relations,
                show_protected=bpy.context.scene.smks_properties.show_protected_relations,
                context='Flow.details'
            )

            actions = []
            for (
                    relation_name, relation_type,
                    is_action, is_map, ui_config,
            ) in relations:
                related_oid = oid + '/' + relation_name
                if is_action:
                    if "label" not in ui_config:
                        ui_config["label"] = relation_name.title()
                    actions.append((FlowActionOperator.bl_idname, ui_config, {"oid": related_oid}))
            return actions

        def show(self, **kwargs):
            panel_class_name = "SMKS_PT_Context%s" % self.view_id().replace(' ', '').replace('-', '')
            exec("class %s(self.panel_base_class): pass" % panel_class_name, globals(), locals())
            panel_class = eval(panel_class_name)
            panel_class.VIEW = self

            for key, value in kwargs.items():
                setattr(panel_class, key, value)

            bpy.utils.register_class(panel_class)

        def receive_event(self, event_type, data):
            pass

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
            self.register_view_type(FlowContextView)

        def create_view(self, **kwargs):
            FlowContextView(self).show(**kwargs)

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
            Timer(1.0, self._context_load).start()
            self._event_thread.start()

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

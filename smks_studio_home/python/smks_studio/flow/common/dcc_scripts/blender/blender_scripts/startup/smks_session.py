"""
smks_studio.organ blender Startup Stuff

.. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

import logging
import os
import threading

import bpy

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

    LEVEL_TO_ICON = {
        "NONE": "NONE",
        "DEBUG": "DEBUG",
        "INFO": "INFO",
        "HELP": "WARNING",
        "ERROR": "ERROR",
    }

    def execute(self, context):
        print(self.message)
        try:
            self.report({self.LEVEL_TO_ICON.get(self.icon, "INFO")}, self.message)
        except ValueError:
            self.report({"INFO"}, self.message)
        return {"FINISHED"}

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)


class BlenderMessageBoxLogger(logging.Handler):
    LEVEL_TO_ICON = {
        logging.NOTSET: "NONE",
        logging.DEBUG: "DEBUG",
        logging.INFO: "INFO",
        logging.WARN: "HELP",
        logging.ERROR: "ERROR",
        logging.CRITICAL: "ERROR",
    }

    def __init__(self, session):
        super(BlenderMessageBoxLogger, self).__init__()
        bpy.utils.register_class(SMKS_OT_Report)
        self.session = session
        self.thread = threading.current_thread()

    @classmethod
    def message_box(cls, message="", title="Message Box", info_level=logging.INFO):
        import bpy

        def draw(self, context):
            self.layout.label(text=message)

        print(info_level, cls.LEVEL_TO_ICON[info_level], message)
        try:
            context = bpy.context.copy()
        except AttributeError:  # GUI is not available
            # RestrictContext has no attribute copy
            return
        try:
            window = bpy.context.window_manager.windows[0]
        except:
            return
        else:
            context['window'] = window
            context['screen'] = window.screen

        try:
            bpy.ops.smks.report(context, icon=cls.LEVEL_TO_ICON[info_level], message=message)
        except ValueError:
            bpy.ops.smks.report(context, icon="INFO", message=message)
        try:
            bpy.context.window_manager.popup_menu(draw, title=title, icon=cls.LEVEL_TO_ICON[info_level])
        except ValueError:
            bpy.context.window_manager.popup_menu(draw, title=title, icon="INFO")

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
            if threading.current_thread() is self.thread:
                self.message_box(msg, "Kabaret " + logging.getLevelName(record.levelno), record.levelno)
        except (KeyboardInterrupt, SystemExit):
            raise
        except:
            self.handleError(record)
            raise


def install_kabaret_client():
    import bpy
    import third_party

    #third_party.activate_kabaret_blender_session()
    third_party.install_smks_core()

    from blender_session.session import BlenderEmbeddedSession
    from blender_session.session.flow_view import FlowView, KABARET_PT_flow_page

    from smks_kabaret.flow.actors import SmksFlow  # ugly should have its own package
    from smks_kabaret.flow.cluster import ClusterWithCredentials
    global _SESSION

    class SmksFlowView(FlowView):

        @classmethod
        def view_type_name(cls):
            return FlowView.__name__

        def __init__(self, *args, **kwargs):
            self.panels = []
            super(SmksFlowView, self).__init__(*args, **kwargs)

        def show(self, bl_space_type="VIEW_3D", **kwargs):
            base_panel_class = KABARET_PT_flow_page.__name__
            panel_class_name = "{}{}{}".format(base_panel_class,
                                               bl_space_type,
                                               self.view_id().replace(' ', '').replace('-', ''))
            exec("class {}({}): pass".format(panel_class_name, base_panel_class),
                 globals(), locals())

            panel_class = eval(panel_class_name)
            panel_class.VIEW = self
            panel_class.bl_idname = panel_class_name
            panel_class.bl_space_type = bl_space_type

            for key, value in kwargs.items():
                setattr(panel_class, key, value)

            self.panels.append(panel_class)
            bpy.utils.register_class(panel_class)

        def update_views(self, *args):
            space_types = set()

            for panel in self.panels:
                space_types.add(panel.bl_space_type)

            for screen in bpy.data.screens:
                for area in screen.areas:
                    for space in area.spaces:
                        if space.type in space_types:
                            area.tag_redraw()
                            break

        def receive_event(self, event, data):
            logger = logging.getLogger("kabaret.blender")
            logger.debug("Event: %s %s" % (event, data))
            if event == "flow_touched":
                oid = data["oid"]

                current_oid = bpy.context.window_manager.flow_page.current_oid + "/"
                if not oid.startswith(current_oid):
                    logger.debug("\ttouched oid not under current page oid")
                    logger.debug("\t\ttouched: %s\n\t\tcurrent: %s" % (oid, current_oid))
                    return

                touched = False
                for field in bpy.context.window_manager.flow_page.fields:
                    if field.oid == oid:
                        field.touch_value()
                        touched = True

                if touched:
                    self.update_views()

        def delete_view(self):
            for panel in self.panels:
                bpy.utils.unregister_class(panel)
            super(SmksFlowView, self).delete_view()

    class SmksBlenderSession(BlenderEmbeddedSession):

        @classmethod
        def get_context_oid(cls):
            return os.environ.get('KABARET_CONTEXT_OID', '')

        def __init__(self, session_name='Kabaret'):
            import kabaret
            super(SmksBlenderSession, self).__init__(self.get_context_oid(), session_name)

            if not bpy.app.background:
                smks_logger = logging.getLogger('kabaret.smks_studio')
                smks_logger.setLevel(logging.DEBUG)
                handler = BlenderMessageBoxLogger(self)
                handler.setLevel(logging.INFO)
                smks_logger.addHandler(handler)

            kabaret.session = self
            print("Kabaret session registered with Context %s" % self.home_oid)

        def __del__(self):
            from smks_kabaret.flow.actors import Run_Action
            Run_Action.save_analytics()

        def register_view_types(self):
            super(BlenderEmbeddedSession, self).register_view_types()

            type_name = self.register_view_type(SmksFlowView)
            self.add_view(type_name)

        def _context_load(self):
            logger = logging.getLogger("kabaret.smks_studio.blender")
            context_oid = self.get_context_oid()
            if context_oid:
                logger.info("Context %r loading" % context_oid)
                try:
                    self.cmds.Flow.call(context_oid, "load", [], dict())
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    logger.info("Context %r loading failed:\n%s" % (context_oid, e))
                else:
                    logger.info("Context %r loaded" % context_oid)
            else:
                logger.info("No Context to load")

        def start(self):
            if bpy.app.background:
                self._context_load()
            else:
                super(SmksBlenderSession, self).start()
                bpy.app.timers.register(self._context_load, first_interval=1.0, persistent=True)

        def create_view(self, **kwargs):
            view = self.find_view(FlowView.view_type_name())
            view.show(**kwargs)

        def _on_cluster_connected(self):
            """
            Connection to redis and the network and init of the kabaret context oid
            :return:
            """
            super(SmksBlenderSession, self)._on_cluster_connected()
            self.dispatch_event(
                'cluster_connection',
                cluter_name=self._cluster_actor.get_cluster_name()
            )

            context_oid = os.environ.get('KABARET_CONTEXT_OID')
            if context_oid:
                self.kabaret_context = self.get_actor('Flow').get_object(context_oid)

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
            ClusterWithCredentials(self)

    logging.getLogger('kabaret.smks_studio.blender').debug('Installing Kabaret Embedded Session')
    _SESSION = SmksBlenderSession(session_name="SmksBlender")
    _SESSION.cmds.Cluster.supa_connect_from_env()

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

    import bpy
    try:
        install_kabaret_client()
    except Exception as e:
        if bpy.app.background:
            sys.exit(-1)


if __name__ == '__main__':
    main()

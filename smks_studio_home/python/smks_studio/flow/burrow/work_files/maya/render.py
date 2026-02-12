import logging

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.common.action.maya_client_actions import MayaWorkContext


class AvailableCommonResources(SmksChoiceValue):

    @staticmethod
    def get_choices_from_map(resource_map):
        return resource_map.mapped_names()


class AvailableJsonChoice(SmksChoiceValue):
    _action = flow.Parent()

    def choices(self):
        return self._action.json_map().mapped_names()


class AvailableAovs(AvailableJsonChoice):
    ICON = "arnold"


class AvailableRenderLayers(AvailableJsonChoice):
    ICON = "import_in_maya"


class AvailableRenderSettings(AvailableJsonChoice):
    ICON = "arnold"


class ImportFromJson(SmksAction):
    ICON = "pull"
    json_name = flow.Param([], AvailableJsonChoice).ui(label="Name")

    def run(self, button):
        if button == self.CANCEL:
            return
        json_object = self.get_json_object()
        self.import_and_apply(json_object)

    def get_json_object(self):
        return self.json_map().get_mapped(self.json_name.get())

    def json_map(self):
        raise NotImplementedError()

    def import_json(self, json_path):
        """
        Process that will import the json
        :param str json_path: path of the json
        """
        raise NotImplementedError()

    def pre_configure_scene(self, json):
        return

    def post_configure_scene(self, json):
        return

    def import_and_apply(self, json_object):
        json_path = json_object.get_direct_read_path()
        if not json_path:
            logging.getLogger("kabaret.smks_studio").warning(
                f"{json_object} '{json_object.name()}' does not exist in file system, skipping import")
            return
        self.pre_configure_scene(json_object)
        self.import_json(json_path)
        self.post_configure_scene(json_object)


class ExportJson(SmksAction):
    ICON = "push"
    json_name = flow.Param("").ui(label="Name")
    description = flow.Param("")

    def run(self, button):
        if button == self.CANCEL:
            return

        if not self.json_name.get():
            self.set_warning_message("You must give a name first")
            return self.get_result(close=False)

        json = self.get_json_object()
        json.add_to_versioning()
        file_path = json.get_direct_write_path()

        self.pre_configure_scene(json)
        self.export_json(file_path)
        self.post_configure_scene(json)
        json.do_publish(self.description.get(), True)

    def get_json_object(self):
        from qt_utils import message_box

        json_map = self.json_map()
        name = self.json_name.get()
        if json_map.has_mapped_name(name):
            # Name already exists, ask the user if he really want to overwrite
            json = json_map.get_mapped(name)
            confirm = message_box.show_confirm_dialogue(
                text="{} already exists".format(name),
                informative_text="Do you want to overwrite it?",
                window_title="Confirm Window",
            )
            if not confirm:
                return self.get_result(close=False)

        else:
            json = json_map.add(self.json_name.get())

        return json

    def json_map(self):
        raise NotImplementedError()

    def export_json(self, json_path):
        """
        Process that will import the json
        :param str json_path: path of the json
        """
        raise NotImplementedError()

    def pre_configure_scene(self, json):
        return

    def post_configure_scene(self, json):
        return


class ImportAovs(ImportFromJson):

    DEFAULT_MESSAGE = "Import Aovs in the current scene"
    DEFAULT_RENDER_LAYER = "defaultRenderLayer"
    json_name = flow.Param([], AvailableAovs).ui(label="Aovs")

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.current_layer = self.DEFAULT_RENDER_LAYER

    def run(self, button):
        try:
            super().run(button)
        except:
            import traceback
            traceback.print_exc()

    def pre_configure_scene(self, json_object):
        import maya.app.renderSetup.model.renderSetup as renderSetup
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        # Switch render layer to default layer
        self.current_layer = renderSetup.instance().getVisibleRenderLayer().name()

        maya_utils.cmds.editRenderLayerGlobals(currentRenderLayer=self.DEFAULT_RENDER_LAYER)

        maya_engine = self.root().project().settings.rendering.maya_engine

        if maya_engine.get() == maya_engine.ARNOLD:
            from smks_studio.flow.common.dcc_scripts.maya import arnold
            # Create defaultArnoldDriver and defaultArnoldRenderOptions as they are needed when importing Aovs
            # When executing this in batch in a new scene they can be missing
            if not maya_utils.cmds.objExists("defaultArnoldDriver"):
                maya_utils.cmds.createNode("aiAOVDriver", name="defaultArnoldDriver")
            if not maya_utils.cmds.objExists("defaultArnoldRenderOptions"):
                maya_utils.cmds.createNode("aiOptions", name="defaultArnoldRenderOptions")

            arnold.remove_aovs()
            maya_file = json_object.maya_file.get_direct_read_path()
            maya_utils.import_file(maya_file)

    def import_json(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        maya_utils.import_aovs(json_path)
        maya_engine = self.root().project().settings.rendering.maya_engine
        if maya_engine.get() == maya_engine.ARNOLD:
            from smks_studio.flow.common.dcc_scripts.maya import arnold
            arnold.connect_cryptomattes()

    def json_map(self):
        return self.root().project().common_resources.aov_library

    def post_configure_scene(self, json_object):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        import maya.app.renderSetup.model.renderSetup as renderSetup

        maya_engine = self.root().project().settings.rendering.maya_engine
        if maya_engine.get() == maya_engine.ARNOLD:
            from smks_studio.flow.common.dcc_scripts.maya import arnold
            import json

            # lock nodes of all aovs before deleting drivers and filters, to keep them alive,
            # as (stupid) maya deletes automatically unconnected nodes without warning...

            for aov in arnold.get_aovs():
                maya_utils.cmds.lockNode(aov.node)

            arnold.remove_filters()
            arnold.remove_drivers()

            json_file_path = open(json_object.get_direct_read_path())
            json_data = json.load(json_file_path)

            filters_data = json_data["arnold"]["filters"]
            drivers_data = json_data["arnold"]["drivers"]
            type_nodes_list = [filters_data, drivers_data]
            for nodes_types_data, node_type in zip(type_nodes_list, ["aiAOVFilter", "aiAOVDriver"]):
                for data in nodes_types_data:
                    for name, attributes_data in data.items():
                        node = maya_utils.cmds.createNode(node_type, name=name)
                        for attribute, value in attributes_data.items():
                            try:
                                attribute_type = maya_utils.cmds.getAttr(attribute, type=True)
                            except ValueError:
                                continue  # Attribute does not exist
                            if attribute_type == "message":
                                if not value:
                                    continue
                                else:
                                    maya_utils.cmds.connectAttr(attribute, value, force=True)
                                    continue
                            try:
                                maya_utils.cmds.setAttr(attribute, value, type=attribute_type)
                            except RuntimeError:
                                # Type not recognized
                                maya_utils.cmds.setAttr(attribute, value)
            outputs = json_data["arnold"]["outputs"]
            for outputs_data in outputs:
                for aov_name, output_list in outputs_data.items():
                    for i, attributes_data in enumerate(output_list):
                        for attribute_name, value in attributes_data.items():
                            input_attribute = "message"
                            maya_utils.cmds.connectAttr(
                                "{}.{}".format(value, input_attribute),
                                "{}.outputs[{}].{}".format(aov_name, i, attribute_name), force=True
                            )

            # Unlock aovs
            for aov in arnold.get_aovs():
                maya_utils.cmds.lockNode(aov.node, lock=False)
        # switch back to original render layer
        if not self.current_layer == self.DEFAULT_RENDER_LAYER:
            renderSetup.instance().switchToLayer(renderSetup.instance().getRenderLayer(self.current_layer))


class ExportAovs(ExportJson):

    DEFAULT_MESSAGE = "Export Aovs of the current scene"

    def json_map(self):
        return self.root().project().common_resources.aov_library

    def export_json(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.export_aovs(json_path)

    def pre_configure_scene(self, json):
        """
        Export Aovs dependencies in a separate file
        """
        from mtoa import aovs
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        maya_engine = self.root().project().settings.rendering.maya_engine
        if maya_engine.get() == maya_engine.ARNOLD:
            # Export Arnold Dependencies
            custom_aovs = set()

            for aov in aovs.getAOVs():
                custom_aov = maya_utils.cmds.listConnections("{}.defaultValue".format(aov.node))
                if custom_aov:
                    custom_aovs.update(custom_aov)

            maya_file = json.maya_file
            maya_file.add_to_versioning()
            maya_file_path = json.maya_file.get_direct_write_path()
            maya_utils.export_scene(file_path=maya_file_path, objects=list(custom_aovs))
            maya_file.do_publish(self.description.get(), True)


class ImportRenderLayers(ImportFromJson):
    DEFAULT_MESSAGE = "Import render layers in the current scene"
    json_name = flow.Param([], AvailableRenderLayers).ui(label="Render Layers")

    def json_map(self):
        return self.root().project().common_resources.render_layers_library

    def import_json(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.import_render_layers(json_path)


class ExportRenderLayers(ExportJson):
    DEFAULT_MESSAGE = "Export render layers of the current scene"

    def json_map(self):
        return self.root().project().common_resources.render_layers_library

    def export_json(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.export_render_layers(json_path)


class ImportRenderSettings(ImportFromJson):
    DEFAULT_MESSAGE = "Import render settings in the current scene"
    json_name = flow.Param([], AvailableRenderSettings).ui(label="Render Settings")
    DEFAULT_RENDER_LAYER = "defaultRenderLayer"
    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.current_layer = self.DEFAULT_RENDER_LAYER

    def pre_configure_scene(self, json):
        import maya.app.renderSetup.model.renderSetup as renderSetup
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        super().pre_configure_scene(json)

        # Switch render layer to default layer
        self.current_layer = renderSetup.instance().getVisibleRenderLayer().name()

        maya_utils.cmds.editRenderLayerGlobals(currentRenderLayer=self.DEFAULT_RENDER_LAYER)

    def post_configure_scene(self, json):
        import maya.app.renderSetup.model.renderSetup as renderSetup

        # switch back to original render layer
        if not self.current_layer == self.DEFAULT_RENDER_LAYER:
            renderSetup.instance().switchToLayer(renderSetup.instance().getRenderLayer(self.current_layer))


    def json_map(self):
        return self.root().project().common_resources.render_settings

    def import_json(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.import_render_settings(json_path)


class ExportRenderSettings(ExportJson):
    DEFAULT_MESSAGE = "Export render settings of the current scene"

    def json_map(self):
        return self.root().project().common_resources.render_settings

    def export_json(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.export_render_settings(json_path)


class MayaRenderContext(MayaWorkContext):
    PARTIAL_LOAD = False

    with flow.group("Settings"):
        import_aovs = flow.Child(ImportAovs)
        export_aovs = flow.Child(ExportAovs)
        import_render_layers = flow.Child(ImportRenderLayers)
        export_render_layer = flow.Child(ExportRenderLayers)
        import_render_settings = flow.Child(ImportRenderSettings)
        export_render_settings = flow.Child(ExportRenderSettings)

    def _update_flow_data(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        try:
            self.get_task().maya_camera_names
        except AttributeError:
            self.logger.debug("Cannot find maya_camera_names attr in {}".format(self.get_task()))
            return

        shot = self.get_task().get_shot()
        pipe_cameras = shot.get_cameras()

        cameras = maya_utils.get_cameras(pipe_cameras)
        cameras += maya_utils.get_user_cameras()
        self.get_task().maya_camera_names.set(
            list(set(maya_utils.cmds.listRelatives(cameras, parent=True) or []))
            + ["persp"]
        )

        layers = dict()
        for layer in maya_utils.cmds.ls(type="renderLayer"):
            layers[maya_utils.mel.eval("renderLayerDisplayName " + layer)] = layer

        self.get_task().maya_render_layers.set(layers)

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        super(MayaRenderContext, self).on_maya_load()

        maya_engine = self.root().project().settings.rendering.maya_engine
        render_engine = maya_engine.get()

        if render_engine == maya_engine.ARNOLD:
            from smks_studio.flow.common.dcc_scripts.maya import arnold
            maya_utils.cmds.loadPlugin("mtoa")
            arnold.set_as_current_renderer()

        self._update_flow_data()

    def on_maya_save(self):
        super(MayaRenderContext, self).on_maya_save()
        self._update_flow_data()

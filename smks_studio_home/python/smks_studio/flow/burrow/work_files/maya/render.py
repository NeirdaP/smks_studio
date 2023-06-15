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
    ICON = "renderman"


class AvailableRenderSettings(AvailableJsonChoice):
    ICON = "renderman"


class ImportFromJson(SmksAction):
    ICON = "pull"
    json_name = flow.Param([], AvailableJsonChoice).ui(label="Name")

    def run(self, button):
        if button == self.CANCEL:
            return
        json_path = self.get_json_path(self.json_name.get())
        self.execute_import(json_path)

    def get_json_path(self, name):
        json = self.json_map().get_mapped(name)
        return json.get_direct_read_path()

    def json_map(self):
        raise NotImplementedError()

    def execute_import(self, json_path):
        """
        Process that will import the json
        :param str json_path: path of the json
        """
        raise NotImplementedError()


class ExportJson(SmksAction):
    ICON = "push"
    json_name = flow.Param("").ui(label="Name")
    description = flow.Param("")

    def run(self, button):
        from qt_utils import message_box
        if button == self.CANCEL:
            return

        if not self.json_name.get():
            self.set_warning_message("You must give a name first")
            return self.get_result(close=False)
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
        json.add_to_versioning()
        file_path = json.get_direct_write_path()

        self.execute_export(file_path)

        json.do_publish(self.description.get(), True)

    def json_map(self):
        raise NotImplementedError()

    def execute_export(self, json_path):
        """
        Process that will import the json
        :param str json_path: path of the json
        """
        raise NotImplementedError()


class ImportAovs(ImportFromJson):

    DEFAULT_MESSAGE = "Import Aovs in the current scene"
    json_name = flow.Param([], AvailableAovs).ui(label="Aovs")

    def execute_import(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        maya_utils.import_aovs(json_path)
        maya_engine = self.root().project().settings.rendering.maya_engine
        if maya_engine.get() == maya_engine.ARNOLD:
            from smks_studio.flow.common.dcc_scripts.maya import arnold
            arnold.connect_cryptomattes()

    def json_map(self):
        return self.root().project().common_resources.aov_library


class ExportAovs(ExportJson):

    DEFAULT_MESSAGE = "Export Aovs of the current scene"

    def json_map(self):
        return self.root().project().common_resources.aov_library

    def execute_export(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.export_aovs(json_path)


class ImportRenderSettings(ImportFromJson):
    DEFAULT_MESSAGE = "Import Aovs in the current scene"
    json_name = flow.Param([], AvailableRenderSettings).ui(label="Render Settings")

    def json_map(self):
        return self.root().project().common_resources.render_settings

    def execute_import(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.import_render_settings(json_path)


class ExportRenderSettings(ExportJson):
    DEFAULT_MESSAGE = "Export render settings of the current scene"

    def json_map(self):
        return self.root().project().common_resources.render_settings

    def execute_export(self, json_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.export_render_settings(json_path)


class MayaRenderContext(MayaWorkContext):
    PARTIAL_LOAD = False

    import_aovs = flow.Child(ImportAovs)
    export_aovs = flow.Child(ExportAovs)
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

        if render_engine == maya_engine.RENDERMAN:
            from smks_studio.flow.common.dcc_scripts.maya import renderman
            maya_utils.cmds.loadPlugin("RenderMan_for_Maya")
            renderman.set_as_current_renderer()

        elif render_engine == maya_engine.ARNOLD:
            from smks_studio.flow.common.dcc_scripts.maya import arnold
            maya_utils.cmds.loadPlugin("mtoa")
            arnold.set_as_current_renderer()

        self._update_flow_data()

    def on_maya_save(self):
        super(MayaRenderContext, self).on_maya_save()
        self._update_flow_data()

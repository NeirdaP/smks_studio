from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_kabaret.values.choices import SmksChoiceValue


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


class MayaLightingContext(MayaContext):
    import_aovs = flow.Child(ImportAovs)
    export_aovs = flow.Child(ExportAovs)
    import_render_settings = flow.Child(ImportRenderSettings)
    export_render_settings = flow.Child(ExportRenderSettings)


class MayaLightingWork(MayaWork):
    _task = flow.Parent(2)
    _maya_context = flow.Child(MayaLightingContext)

    def get_maya_settings(self):
        settings = self._task.get_settings().maya.as_dict()
        first, last = self._task.get_shot().get_montage().get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import renderman
        super(MayaLightingWork, self).build(job, worker)
        maya_utils.cmds.loadPlugin("RenderMan_for_Maya")
        renderman.set_as_current_renderer()

        maya_utils.save_scene()
        if job.do_publish.get():
            self.file.do_publish("", job.do_validate.get())

    def pre_build_work(self):
        """
        Function called before the build method
        Used to get the inputs we need from anim
        """
        from smks_studio.flow.burrow.products.maya.baked import MayaActorAnimBaked
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.products.maya.baked import CameraBaked

        anim_outputs = self._task.get_shot().get_task_of_type(AnimTask).outputs
        for opt in anim_outputs.mapped_items():
            # TODO: Handle ActorGPU and ActorLayout
            if isinstance(opt, MayaActorAnimBaked) or \
                    isinstance(opt, CameraBaked):
                ipt = self._task.inputs.add_input_from_product(opt)
                ipt.namespace.set(opt.namespace.get())

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        import maya.cmds as cmds
        super(MayaLightingWork, self)._ingest_input(worker, main_source_path, input, is_update)
        if isinstance(input, ProductRefInput):
            input = input.product.get()
        asset = input.asset_from.get()

        parent = maya_utils.make_transforms(
            '|'.join(
                (
                    "ASSETS",
                    asset.ASSET_SHORT_TYPE,
                    asset.name()
                )
            )
        )
        asset_root_name = "{}_ROOT".format(input.namespace.get(), input.name())

        cmds.parent(asset_root_name, parent)

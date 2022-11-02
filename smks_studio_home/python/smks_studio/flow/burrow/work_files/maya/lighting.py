from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_kabaret.values.choices import SmksChoiceValue


class AvailableCommonResources(SmksChoiceValue):

    @staticmethod
    def get_choices_from_map(resource_map):
        choices = []
        items = resource_map.mapped_items()
        for i in items:
            name = i.name()
            choices.append(name)
        return choices


class AvailableAovs(AvailableCommonResources):
    ICON = "renderman"

    def choices(self):
        aov_library = self.root().project().common_resources.aov_library
        return self.get_choices_from_map(aov_library)


class AvailableRenderSettings(AvailableCommonResources):
    ICON = "renderman"

    def choices(self):
        render_settings = self.root().project().common_resources.render_settings

        return self.get_choices_from_map(render_settings)


class ImportFromJson(SmksAction):
    ICON = "pull"
    json_name = flow.Param([]).ui(label="Name")

    def run(self, button):
        if button == self.CANCEL:
            return
        json_path = self.get_json_path(self.json_name.get())
        import_function = self.import_function()
        import_function(json_path)

    def get_json_path(self, name):
        json = self.json_map().get_mapped(name)
        return json.get_direct_read_path()

    def json_map(self):
        raise NotImplementedError()

    def import_function(self):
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

        export_function = self.export_function()
        export_function(file_path)

        json.do_publish(self.description.get(), True)

    def json_map(self):
        raise NotImplementedError()

    def export_function(self):
        raise NotImplementedError()


class ImportAovs(ImportFromJson):

    DEFAULT_MESSAGE = "Import Aovs in the current scene"
    aovs = flow.Param([], AvailableAovs).ui(icon="renderman")

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        if button == self.CANCEL:
            return
        aov_library = self.root().project().common_resources.aov_library
        json_path = self.get_json_path(aov_library, self.aovs.get())
        maya_utils.import_aovs(json_path)


class ExportAovs(ExportJson):

    DEFAULT_MESSAGE = "Export Aovs of the current scene"

    def json_map(self):
        return self.root().project().common_resources.aov_library

    def export_function(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        return maya_utils.export_aovs


class ImportRenderSettings(ImportFromJson):
    DEFAULT_MESSAGE = "Import Aovs in the current scene"
    render_settings = flow.Param([], AvailableRenderSettings).ui(icon="renderman")

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        if button == self.CANCEL:
            return
        render_settings = self.root().project().common_resources.render_settings
        json_path = self.get_json_path(render_settings, self.render_settings.get())
        maya_utils.import_render_settings(json_path)


class ExportRenderSettings(ExportJson):
    DEFAULT_MESSAGE = "Export render settings of the current scene"

    def json_map(self):
        return self.root().project().common_resources.render_settings

    def export_function(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        return maya_utils.export_render_settings


class MayaLightingContext(MayaContext):
    import_aovs = flow.Child(ImportAovs)
    export_aovs = flow.Child(ExportAovs)
    import_render_settings = flow.Child(ImportRenderSettings)
    export_render_settings = flow.Child(ExportRenderSettings)


class MayaLightingWork(MayaWork):
    asset = flow.Parent(4).ui(hidden=True)
    _maya_context = flow.Child(MayaLightingContext)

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

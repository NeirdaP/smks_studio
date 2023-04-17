from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksRelative
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.common.dispatcher.submit.maya_submit import MayaRenderSubmitGroup
from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput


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


class MayaLightingContext(MayaContext):

    import_aovs = flow.Child(ImportAovs)
    export_aovs = flow.Child(ExportAovs)
    import_render_settings = flow.Child(ImportRenderSettings)
    export_render_settings = flow.Child(ExportRenderSettings)

    def _update_flow_data(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        shot = self.get_task().get_shot()
        pipe_cameras = shot.get_cameras()

        cameras = maya_utils.get_cameras(pipe_cameras)
        cameras += maya_utils.get_user_cameras()
        self.get_task().maya_camera_names.set(
            list(set(maya_utils.cmds.listRelatives(cameras, parent=True) or []))
            + ["persp"]
        )
        print(self.get_task().maya_camera_names.get())

        layers = dict()
        for layer in maya_utils.cmds.ls(type="renderLayer"):
            layers[maya_utils.mel.eval("renderLayerDisplayName " + layer)] = layer

        self.get_task().maya_render_layers.set(layers)
        print(self.get_task().maya_render_layers.get())

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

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
        self._update_flow_data()



class MayaPreLightingWork(MayaWork):
    """
    This Work will be referenced in the Lighting work
    We use it to be able to reinitialize the lighting without loosing the lighting artist's work
    """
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

    def pre_build_work(self):
        """
        Function called before the build method
        Used to get the inputs we need from anim, and the render actors
        """
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.products.maya.baked import MayaActorAnimBaked, MayaActorGPUBaked

        anim_outputs = self._task.get_shot().get_task_of_type(AnimTask).outputs
        for opt in anim_outputs.mapped_items():
            # TODO: Handle ActorLayout
            if isinstance(opt, (MayaActorAnimBaked, MayaActorGPUBaked)):
                ipt = self._task.inputs.add_input_from_product(opt)
                ipt.namespace.set(opt.namespace.get())

    @staticmethod
    def make_parent_object_from_asset(asset):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        return maya_utils.make_transforms("|".join((
            "ASSETS",
            asset.ASSET_SHORT_TYPE,
            asset.name()
        )))

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.burrow.products.maya.baked import MayaActorAnimBaked, MayaActorGPUBaked
        from smks_studio.flow.burrow.project.asset import CameraAsset
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        import os
        if isinstance(input, ProductRefInput):
            product = input.product.get()

            if isinstance(product, MayaActorAnimBaked):
                namespace = product.namespace.get()
                product_path = product.get_direct_read_path().replace("\\", "/")
                # Check if a corresponding render actor exists in inputs

                asset = product.asset_from.get()
                parent = self.make_parent_object_from_asset(asset)
                if not isinstance(product.asset_from.get(), CameraAsset):
                    render_actor = asset.get_render_actor()
                    if not os.path.exists(render_actor.get_direct_read_path()):
                        raise RuntimeError("Asset {} has no RenderActor".format(
                            asset.name())
                        )
                    new_nodes = maya_utils.import_file(
                        render_actor.get_direct_read_path(),
                        namespace=namespace,
                        parent=parent
                    )
                    # Reset all transforms  of render actor before merging alembic,
                    # as all of the transforms (including hierarchy) will be applied by the alembic
                    to_reset = maya_utils.cmds.ls(new_nodes, type="transform")
                    maya_utils.cmds.makeIdentity(to_reset, t=True, r=True, s=True)

                    maya_utils.merge_alembic(
                        product_path,
                        maya_utils.filter_objects(
                            maya_utils.cmds.ls("{}:*".format(namespace)),
                            object_types=["mesh"],
                            all_descendants=False
                        )
                    )
                else:
                    maya_utils.import_file(
                        product.get_direct_read_path(),
                        namespace=namespace,
                        parent=parent)

            if isinstance(product, MayaActorGPUBaked):
                # Here we will parent the actor renders under the groups created by the gpu alembic
                # To do so, we use namespaces to match actor renders to there corresponding groups in the gpu alembic
                # The namespace is stored in the alembic, but if it does not exists yet in the scene, it will not add it
                # So we first import the render actors, that will also import there namespaces
                # Then we import the Gpu alembic, and namespaces should be added to there name
                # We use the AbcImport() and not the cmds.file(),
                # as this one does not add the namespace to the names for some reason
                # Then we parent the actor renders to their gpu alembic group and voila !

                actor_roots_dict = {}
                for asset_ref in product.assets.mapped_items():
                    render_actor = asset_ref.ref.get().get_render_actor()
                    namespace = asset_ref.name()

                    maya_utils.import_file(render_actor.get_direct_read_path(), namespace=namespace)
                    render_actor_roots = maya_utils.roots_of(
                        maya_utils.cmds.ls("{}:*".format(namespace), type="transform"), reference=False
                    )
                    parent = self.make_parent_object_from_asset(asset_ref.ref.get())
                    actor_roots_dict[namespace] = {"roots": set(render_actor_roots), "parent": parent}

                maya_utils.import_alembic(product.get_direct_read_path())

                for namespace, namespace_dict in actor_roots_dict.items():
                    namespace_content = maya_utils.roots_of(
                        maya_utils.cmds.ls("{}:*".format(namespace), type="transform"), reference=False
                    )
                    namespace_content = set(namespace_content)
                    namespace_gpu_root = list(namespace_content - namespace_dict["roots"])[0]
                    maya_utils.cmds.parent(namespace_dict["roots"], namespace_gpu_root)
                    maya_utils.cmds.parent(namespace_gpu_root, namespace_dict["parent"])


class MayaLightingRenderSubmitGroup(MayaRenderSubmitGroup):
    _work = flow.Parent()

    def get_render_file_object(self):
        try:
            self._work.file.get_direct_read_path()
        except:
            raise RuntimeError("Cannot find valid version of %s" % self._work.file.path_basename())
        return self._work.file

    def get_task(self):
        return self._task

    def get_render_folders(self):
        """
        :return: task, let's task manage render folders
        """
        return self._task

    def get_dept(self):
        return "Lighting"

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.maya_edit.get_environment()

    def get_project_path(self):
        return ''

    def get_on_render_start_callback_oid(self):
        return "{}/on_render_start".format(self._task.oid())

    def get_on_render_end_callback_oid(self):
        return "{}/on_render_end".format(self._task.oid())

    def get_job_prefix(self):
        shot = self.get_shot()
        return "{}_{}/".format(
            shot.get_film().name(), shot.name()
        )


class MayaLightingWork(MayaPreLightingWork):
    _shot = flow.Parent(4)
    _task = flow.Parent(2)
    _maya_context = flow.Child(MayaLightingContext)
    dispatcher = flow.Child(MayaLightingRenderSubmitGroup)
    submit = SmksRelative(default_type=flow.Action)

    def get_child_relative_oid(self, relation):
        if relation is MayaLightingWork.submit:
            return self.dispatcher.submit.oid()
        return super(MayaLightingWork, self).get_child_relative_oid(relation)

    def get_maya_settings(self):
        settings = self._task.get_settings().maya.as_dict()
        first, last = self._task.get_shot().get_montage().get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def pre_build_work(self):
        from smks_studio.flow.burrow.project.shot.lighting import MayaPreLightingTask
        # Get pre lighting work
        pre_lighting_task = self._shot.get_task_of_type(MayaPreLightingTask)
        pre_lighting_work = pre_lighting_task.get_work_of_type(MayaPreLightingWork)
        pre_lighting_input = self._task.inputs.add_input_from_work(pre_lighting_work)
        pre_lighting_input.namespace.set(pre_lighting_input.name())

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        super(MayaLightingWork, self).build(job, worker)

        maya_utils.save_scene()
        if job.do_publish.get():
            self.file.do_publish("", job.do_validate.get())

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        project = self.root().project()
        aov_map = project.common_resources.aov_library
        render = project.common_resources.render_settings

        aov_path = aov_map.get_default().path()
        render_settings_path = render.get_default().path()

        maya_utils.import_aovs(aov_path)
        maya_utils.import_render_settings(render_settings_path)

    def _ingest_input(self, worker, main_source_path, input, is_update):
        super(MayaLightingWork, self)._ingest_input(worker, main_source_path, input, is_update)
        if isinstance(input, ProductRefInput):
            product = input.product.get()
            if isinstance(product, MayaWork):
                from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
                maya_utils.add_reference(product.get_direct_read_path())

    def on_validate(self, file):
        super(MayaLightingWork, self).on_validate(file)
        return dict(next_action=self.dispatcher.submit.oid())

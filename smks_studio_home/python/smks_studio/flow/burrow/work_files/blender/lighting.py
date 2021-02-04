import os

from kabaret import flow

from smks_studio.flow.muster import submit as muster_submit
from smks_studio.flow.common.action.blender import BlenderContext
from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, RunJobAction
from smks_studio.flow.common.jobs.blender_job import BlenderJob

from . import BlenderWork
from .lookdev import SubmitBlenderRender, RenderSettingsGroup, JobSettingsGroup, SequenceSettingsGroup, \
    SubmitBlenderRenderMirror


class LightingMusterGroup(muster_submit.MusterSubmitGroup):

    _asset = flow.Parent(5)
    _task = flow.Parent(3)
    _work = flow.Parent()

    with flow.group("Settings"):
        render_settings = flow.Child(RenderSettingsGroup)
        job_settings = flow.Child(JobSettingsGroup)
        sequence_settings = flow.Child(SequenceSettingsGroup)
        image_settings = flow.Child(muster_submit.ImageSettingsGroup)

    with flow.group("Submit"):
        version = flow.Param(muster_submit.SubmitVersion.DEFAULT, muster_submit.SubmitVersion)
        use_scene_settings = flow.BoolParam(False)
        submit = flow.Child(SubmitBlenderRender)

    def get_muster_group(self):
        return self

    def get_settings(self):
        return self.submit

    def get_shot_settings(self):
        return self.root().project().get_settings()

    def get_image_settings(self):
        return self.root().project().get_settings().image

    def get_settings_summary(self, settings_dict):
        if not settings_dict.get('render.cam_names'):
            return '<font color=red>!!! MISSING CAMERA NAME !!!</font><br>(do you even have a CAM in the casting ?!?)<br>'

    def get_render_file_object(self):
        try:
            self._work.file.get_direct_read_path()
        except:
            raise RuntimeError("Cannot find valid version of %s" % self._work.file.path_basename())
        return self._work.file

    def get_montage(self):
        return None

    def get_render_folders(self):
        from smks_studio.flow.burrow.products.images.render import RenderProduct
        render = self._task.get_product_of_type(RenderProduct, create=True)
        render.main_source.set(self._work.file)
        return render.folder

    def get_dept(self):
        return 'Lighting'

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.blender_edit.get_environment()

    def get_project_path(self):
        return ''

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            scene_object, vrak_object, render_folders, project_path,
            settings_dict, environment, muster_template_params
    ):
        version = settings_dict['version']
        use_scene_settings = settings_dict['use_scene_settings']
        first = settings_dict['sequence.first']
        last = settings_dict['sequence.last']
        step = settings_dict['sequence.step']
        image_width = settings_dict['image.width']
        image_height = settings_dict['image.height']
        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']
        cam_name = settings_dict['render.cam_name']
        engine = settings_dict['render.engine']
        frame_rate = settings_dict['image.frame_rate']
        format = settings_dict['render.format']

        render_basename = render_folders.path_basename() + ".####"

        template_id = int(environment.muster_template.get_template_id())

        job_ids = muster.submit_blender_render_job(
            template_id, dept, self._asset.name(),
            scene_object, render_folders, render_basename, version, engine, cam_name,
            first, last, step, frame_rate, image_width, image_height, format, use_scene_settings,
            environment, muster_template_params, pools=pools, priority=priority,
            packet_size=packet_size, paused=paused
        )
        return job_ids


class LightingContextMusterGroup(LightingMusterGroup):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)


class LightingContext(BlenderContext):

    _work = flow.Parent()

    update_inputs = flow.Child(UpdateInputsAction)
    switch_actor = flow.Child(SwitchActor)
    muster = flow.Child(LightingContextMusterGroup)
    submit_muster = flow.Child(SubmitBlenderRenderMirror)

    def __init__(self, parent, name):
        super(LightingContext, self).__init__(parent, name)
        self.file = self._work.file

    def load(self):
        import bpy
        from bpy.app.handlers import persistent
        super(LightingContext, self).load()

        if not os.environ.get("SMKS_BLENDER_USE_SCENE_SETTINGS", "True") == "True":
            if not bpy.app.background:
                self._work.apply_blender_settings()
            else:
                @persistent
                def load_handler(scene):
                    self._work.apply_blender_settings(scene)
                bpy.app.handlers.render_init.append(load_handler)

        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")


class BlenderLightingWork(BlenderWork):

    _context = flow.Child(LightingContext)
    muster = flow.Child(LightingMusterGroup)

    with flow.group("More Actions"):
        muster_submit = flow.Child(SubmitBlenderRenderMirror)

    def get_context_node(self):
        return self._context

    def _ingest_input(self, worker, main_source_path, input, is_update):
        import logging
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import createLookdev
        from smks_studio.flow.common.dcc_scripts.blender import import_attributes_in_blender
        from ...project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct

        # TODO: should be in project.asset.looked

        input_path = input.file_path()

        ext = os.path.splitext(input_path)[1]
        asset_name = self._asset.name()
        asset_type = self._asset.ASSET_SHORT_TYPE

        namespace = ''
        try:
            namespace = input.namespace.get()
        except AttributeError as e:
            namespace = input.name()

        handled = False

        if isinstance(input, AssetActorInput):
            if ext == ".blend":
                try:
                    blender_utils.reference_external_scene(input_path, id=namespace,
                                                           library_override=input.overridable.get(),
                                                           messager=worker.message)

                except Exception as e:
                    logging.getLogger("kabaret.smks_studio.lookdev").info(
                        "Error when importing %s: %s" % (input_path, str(e))
                    )
                handled = True
        elif isinstance(input, ProductRefInput):
            if isinstance(input.product.get(), AttributesJsonProduct):
                import_attributes_in_blender.execute_in_blender(input_path)
                handled = True
        if not handled:
            if ext == ".abc":
                if not is_update:
                    objects = blender_utils.import_alembic(input_path)
                    createLookdev.rename_root(asset_type, asset_name)
                    createLookdev.clean_n_configure_meshes(objects, asset_type, asset_name)
            else:
                super(BlenderLightingWork
                      , self)._ingest_input(worker, main_source_path, input, is_update)

    def configure_scene(self, worker, source_path):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import adjust_camera_frame

        super(BlenderLightingWork, self).configure_scene(worker, source_path)
        collection = bpy.data.collections[self.default_collection_name()+".001"]
        adjust_camera_frame.adjust_turn_camera_to_meshes(collection.all_objects)

    def load(self):
        import bpy
        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")

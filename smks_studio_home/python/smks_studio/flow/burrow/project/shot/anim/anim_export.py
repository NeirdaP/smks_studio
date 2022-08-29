# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksObject
from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.muster import submit as muster_submit
from smks_studio.flow.burrow.products.maya.baked import (
    MayaActorLayoutBaked, MayaActorAnimBaked, MayaAnimBaked, CameraBaked
)
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction, PythonLocalJob

from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct

from smks_studio.flow.burrow.project.asset.actors import MayaAnimActor
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.project.asset import CameraAsset

class ActorAnimChoices(SmksMultiChoice):

    _anim = flow.Parent(3)

    def unfiltered_choices(self):
        return [ipt.namespace.get() for ipt in self._anim.inputs.mapped_items() if isinstance(ipt, AssetActorInput) and
                ipt.actor.get() == MayaAnimActor.type_name()]


class ExportAnimData(SmksAction):

    _task = flow.Parent(1)
    _shot = flow.Parent(3)

    send_to_muster = flow.Param(False).ui(editor="bool", hidden=True)
    run_blast = flow.BoolParam(False)
    make_confo_anim = flow.BoolParam(False)

    def __init__(self, parent, name):
        super(ExportAnimData, self).__init__(parent, name)
        self.process = None

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self.process and self.process.is_alive():
            self.set_warning_message("Cannot run a job when another is running")
            return [self.CANCEL]
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is not self.CANCEL:
            import threading

            if self.send_to_muster.get():
                self._task.muster_bake_anim_data.submit.run_blast.set(self.run_blast.get())
                return self._task.muster_bake_anim_data.submit.run(self.OK)
            else:
                self.process = threading.Thread(target=self.thread_process)
                self.process.start()

    def generate_camera_alembic(self, product):
        from .camera import CameraTask, MayaAnimCamWork

        camera_task = self._task.get_shot().get_task_of_type(CameraTask, create=True)
        file_name = "%s-CameraAnim" % self._shot.name()
        cam_work = [work for work in camera_task.works.mapped_items() if work.basename.get().startswith(file_name)]
        if not cam_work:
            cam_work = camera_task.add_work_file(file_name, MayaAnimCamWork)
        else:
            cam_work = cam_work[0]

        anim_input = camera_task.inputs.add_input_from_product(product)
        cam_work.main_source.set(anim_input)
        cam_work.initialize(force=True, do_publish=True, do_validate=True, is_anim=True).wait()

    def generate_actor_anim_baked(self):
        job = self._task.actors_anim_to_bake.jobs.create_job()
        self._task.actors_anim_to_bake.submit._configure_job(job, SubmitBakeAssetAnim.OK_ALL)
        job.submit()
        job.wait()

    def create_confo_anim(self):
        from smks_studio.flow.burrow.products.blender.blast import BlenderBlastProduct
        from smks_studio.flow.burrow.project.shot.lighting import ConfoAnimTask

        for product in self._task.products.mapped_items():
            self._task.send_product_to_task(product, task_types=[ConfoAnimTask])

        confo_task = self._task.get_shot().get_task_of_type(ConfoAnimTask, create=True, strict=True)
        work = confo_task.get_default_work(create=True)
        if not os.path.isfile(work.file_path()) or confo_task.status.get() in ("TODO", "WTS"):
            work.initialize(do_publish=True, do_validate=False).wait()
        if self.run_blast.get():
            blast = confo_task.get_product_of_type(BlenderBlastProduct, create=True)
            blast.generate(force=True, do_publish=True, do_validate=False, update_prod_tracker=True).wait()

    def create_lighting(self):
        from smks_studio.flow.burrow.products.blender.blast import BlenderBlastProduct
        from smks_studio.flow.burrow.project.shot.lighting import LightingTask

        for product in self._task.products.mapped_items():
            self._task.send_product_to_task(product, task_types=[LightingTask])

        lighting_task = self._task.get_shot().get_task_of_type(LightingTask, create=True, strict=True)
        work = lighting_task.get_default_work(create=True)
        if not os.path.isfile(work.file_path()):  # or lighting_task.status.get() in ("TODO", "WTS")
            work.initialize(do_publish=True, do_validate=False).wait()
        if self.run_blast.get():
            blast = lighting_task.get_product_of_type(BlenderBlastProduct, create=True)
            blast.generate(force=True, do_publish=True, do_validate=False, update_prod_tracker=True).wait()

    def thread_process(self):
        from smks_studio.flow.burrow.products.maya.attributes_json import \
            ActorsAttributesJsonProduct, CameraDistanceJsonProduct
        from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription

        anim_product = self._task.get_product_of_type(MayaAnimProduct, strict=True)
        # self.generate_camera_alembic(anim_product)

        # Generate scene description and layout abc
        for product_type in (MayaSceneDescription, MayaActorLayoutBaked, ActorsAttributesJsonProduct,
                             CameraDistanceJsonProduct):
            product_json = self._task.get_product_of_type(product_type, create=True)
            product_json.main_source.set(anim_product)
            job = product_json.generate(force=True, do_publish=True, do_validate=True)

            if isinstance(product_type, ActorsAttributesJsonProduct):
                if self.send_to_muster.get():
                    job.wait(5)
                else:
                    job.wait()

        self.generate_actor_anim_baked()
        self.create_lighting()

        if self.make_confo_anim.get():
            self.create_confo_anim()


class AssetAnimBakedJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return AssetAnimBakedJob


class AssetAnimBakedJob(MayaLocalJob):

    _task = flow.Parent(3)
    anim_actor = flow.Param([])
    rescale = flow.BoolParam()
    parallel = flow.BoolParam()

    def run_job(self, worker):
        from maya import cmds
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic as abc
        from smks_studio.flow.common.dcc_scripts.maya import bake

        scale = 0.1
        if not self.rescale.get():
            scale = 1

        worker.set_log_filename(self.get_log_filename())

        source = self._task.get_product_of_type(MayaPreBakeProduct, create=True)

        max = 1 + len(self.anim_actor.get())

        worker.set_progress(0, max, 'Opening Scene')
        maya_utils.open_scene(source.get_direct_read_path(), maya_settings=None, messager=worker.message)
        range = self._task._shot.get_range_with_preroll()

        if self.parallel.get():
            maya_utils.switch_eval_mode("parallel")
        else:
            maya_utils.switch_eval_mode("dg")
        errors = []

        for n, namespace in enumerate(self.anim_actor.get()):

            # INITIALIAZE PRODUCT
            product_name = "%s_%s" % (self._task._shot.name(), namespace)

            if product_name in [opt.name() for opt in self._task.outputs.mapped_items()]:
                product = self._task.outputs.get_mapped("%s-%s" % (product_name, MayaActorAnimBaked.FAMILY))
            else:
                product = self._task.outputs.add(product_name, object_type=MayaActorAnimBaked)
            product.main_source.set(source)
            product.namespace.set(namespace)
            product.file.add_to_versioning()

            if not product.link_to_asset():
                worker.warning("%s : cannot find asset from" % namespace)
                continue

            # Don't bake camera as it is done in Camera Task
            if isinstance(product.asset_from.get(), CameraAsset):
                product_name = self._task.outputs.get_product_name(product_name, type(product))
                self._task.outputs.remove(product_name)
                continue

            asset_name = product.asset_from.get().name()
            maya_name = "%s:%s" % (namespace, asset_name)
            filepath = product.file.path().replace("\\", "/")

            # EXPORT ABC
            worker.set_progress(1+n, max, 'exporting alembic {} from {} to {}.'.format(namespace, range[0], range[1]))
            maya_utils.load_reference(namespace)

            meshes = maya_utils.list_set_content("{}:{}".format(namespace, bake.get_bksn_name(asset_name)))
            worker.message("Content {}:{}".format(bake.get_bksn_name(asset_name), len(meshes)))
            meshes = maya_utils.get_shapes(meshes, worker.message)
            roots = maya_utils.roots_of(meshes)

            try:
                abc.double_alembic_export(meshes, filepath, start=range[0], end=range[1],
                                          scale=scale)
            except Exception as error:
                worker.message("%s : cannot export normal abc because %s" % (namespace, error))
                maya_utils.reap_reference(namespace, False)
                try:
                    abc.double_alembic_export_by_geocache(meshes, roots, filepath, start=range[0],
                                                          end=range[1], scale=scale)
                except Exception as error:
                    import traceback
                    traceback.print_exc()
                    errors.append("%s : cannot export geocache because %s" % (namespace, error))
                # TODO/WARNING: if something is done after the export, it cannot use this asset
                cmds.delete("{}:*".format(namespace))
            else:
                maya_utils.unload_reference(namespace)

            product.file.do_publish("Product Generation", True)

        if errors:
            raise RuntimeError("These objects cannot be exported:\n-{}".format(
                '\n-'.join(errors)
            ))


class SubmitBakeAssetAnim(RunJobAction):

    _anim = flow.Parent(3)
    anim_actor = flow.Param([], ActorAnimChoices)
    rescale = flow.BoolParam(True)
    parallel = flow.BoolParam(True)

    CANCEL, OK, OK_ALL = 'Cancel', 'Run', 'All'

    def __init__(self, parent, name):
        super(SubmitBakeAssetAnim, self).__init__(parent, name)
        self.anim_actor.set(self.anim_actor.unfiltered_choices())

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def _configure_job(self, job, button):

        job.rescale.set(self.rescale.get())
        job.parallel.set(self.parallel.get())

        if button == self.OK:
            job.anim_actor.set(self.anim_actor.get())
        if button == self.OK_ALL:
            job.anim_actor.set(self.anim_actor.unfiltered_choices())


class BakeAssetAnimGroup(SmksObject):
    ICON = 'job'

    submit = flow.Child(SubmitBakeAssetAnim)
    jobs = flow.Child(AssetAnimBakedJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class BakeAssetJobSettingsGroup(muster_submit.JobSettingsGroup):

    ICON = 'muster'

    pool = flow.Param("MID", muster_submit.PoolValue)
    paused = flow.Param(False, muster_submit.PausedValue).ui(editor='bool')


class SubmitBakeAssetToMuster(muster_submit.SubmitAction):

    # anim_actor = flow.Param([], ActorAnimChoices)
    run_blast = flow.BoolParam(True)
    job_settings = flow.Child(BakeAssetJobSettingsGroup)

    OK_ALL = 'Bake All'

    def get_buttons(self):
        # if not self.anim_actor.get():
        #     self.anim_actor.set(self.anim_actor.unfiltered_choices())
        return super(SubmitBakeAssetToMuster, self).get_buttons()

    def get_shot(self):
        return self._muster_group.render.shot

    def get_montage(self):
        return self.get_shot().montage

    def reset(self):
        self.job_settings.reset()

    def as_dict(self):
        settings = self.job_settings.as_dict('job')
        settings['run_blast'] = self.run_blast.get()
        # settings['rescale'] = self.rescale.get()
        return settings


class AnimBakeMusterGroup(muster_submit.MusterSubmitGroup):

    _shot = flow.Parent(2)
    _task = flow.Parent()
    submit = flow.Child(SubmitBakeAssetToMuster)

    def get_dept(self):
        return 'Anim'

    def get_settings(self):
        return self.submit

    def get_shot(self):
        return self._shot

    def get_render_file_object(self):
        return self._task.actors_anim_to_bake

    def get_render_folders(self):
        return self._task

    def get_environment(self, scene_object):
        return None

    def get_project_path(self):
        return ''

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            anim_task, vrak_object, render_folders, project_path,
            settings_dict, environment, muster_template_params, inherit_previous_render
    ):
        from smks_studio.flow.muster import Muster
        job = self._task.export_anim_data_jobs.create_job(force=True)
        job.run_blast.set(settings_dict.get("run_blast", False))

        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']
        worker_module_name = "smks_studio.flow.common.jobs.run_job"
        flags = '-m {} {}'.format(worker_module_name, job.oid())
        job_ids = muster.submit_script_job(anim_task, "I:/bin/Python3KBR/python.exe",
                                           flags, dept, anim_task, env={},
                                           pools=pools, priority=priority,
                                           packet_size=packet_size, paused=paused,
                                           job_path_method=Muster.JOB_PATH_METHOD.TASK_BY_DEPARTMENT)
        return job_ids


class ExportAnimDataJob(PythonLocalJob):
    _task = flow.Parent(2)
    _shot = flow.Parent(4)

    run_blast = flow.BoolParam(False)

    def run_job(self, worker):
        from smks_studio.flow.burrow.products.maya.attributes_json import \
            ActorsAttributesJsonProduct, CameraDistanceJsonProduct
        from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
        worker.set_log_filename(self.get_log_filename())

        anim_product = self._task.get_product_of_type(MayaAnimProduct, strict=True)

        STEPS = 10

        worker.set_progress(1, STEPS, "Generate Camera")
        # self.generate_camera_alembic(anim_product)

        # Generate scene description and layout abc
        for i, product_type in enumerate((
            MayaSceneDescription, MayaActorLayoutBaked,
            ActorsAttributesJsonProduct, CameraDistanceJsonProduct
        )):
            worker.set_progress(1+i, STEPS, "Generate %s" % product_type.type_name())

            product_json = self._task.get_product_of_type(product_type, create=True)
            product_json.main_source.set(anim_product)
            job = product_json.generate(force=True, do_publish=True, do_validate=True)

            if isinstance(product_type, ActorsAttributesJsonProduct):
                job.wait()

        worker.set_progress(7, STEPS, "Generate Asset Bakes")
        self.generate_actor_anim_baked()

        worker.set_progress(8, STEPS, "Make Confo Anim")
        self.create_confo_anim()

        if self.run_blast.get():
            worker.set_progress(9, STEPS, "Run Blast")
            self.make_blast()

        worker.set_progress(STEPS, STEPS, "Data Exported")

    def generate_camera_alembic(self, product):
        from .camera import CameraTask, MayaAnimCamWork

        camera_task = self._task.get_shot().get_task_of_type(CameraTask)
        file_name = "%s-CameraAnim" % self._shot.name()
        cam_work = [work for work in camera_task.works.mapped_items() if work.basename.get().startswith(file_name)]
        if not cam_work:
            cam_work = camera_task.add_work_file(file_name, MayaAnimCamWork)
        else:
            cam_work = cam_work[0]

        anim_input = camera_task.inputs.add_input_from_product(product)
        cam_work.main_source.set(anim_input)
        cam_work.initialize(do_publish=True, do_validate=True, is_anim=True).wait()

    def generate_actor_anim_baked(self):
        job = self._task.actors_anim_to_bake.jobs.create_job()
        self._task.actors_anim_to_bake.submit._configure_job(job, SubmitBakeAssetAnim.OK_ALL)
        job.submit()
        job.wait()

    def create_confo_anim(self):
        from smks_studio.flow.burrow.project.shot.lighting import ConfoAnimTask, LightingTask
        from smks_studio.flow.burrow.project.shot.fx import FXTask

        for product in self._task.products.mapped_items():
            if isinstance(product, MayaAnimBlastProduct) or isinstance(product, MayaAnimProduct) \
                    or type(product) not in self._task.available_product_types():
                continue

            self._task.send_product_to_task(product, task_types=(ConfoAnimTask, LightingTask, FXTask))

        confo_task = self._task.get_shot().get_task_of_type(ConfoAnimTask, create=True, strict=True)
        work = confo_task.get_default_work(create=True)
        if not os.path.isfile(work.file_path()) or confo_task.status.get() in ("TODO", "WTS"):
            work.initialize(force=True, do_publish=True, do_validate=False).wait()

    def make_blast(self):
        from smks_studio.flow.burrow.project.shot.lighting import ConfoAnimTask, LightingTask
        from smks_studio.flow.burrow.products.blender.blast import BlenderBlastProduct

        confo_task = self._task.get_shot().get_task_of_type(ConfoAnimTask, create=True, strict=True)
        blast = confo_task.get_product_of_type(BlenderBlastProduct, create=True)
        blast.generate(force=True, do_publish=True, do_validate=False, update_prod_tracker=True).wait()


class SubmitExportAnimDataJob(RunJobAction):
    _anim = flow.Parent(2)
    _jobs = flow.Parent()

    CANCEL, OK, OK_ALL = 'Cancel', 'Run', 'All'

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def _configure_job(self, job, button):
        pass

    def _get_jobs(self, button):
        return self._jobs


class ExportAnimDataJobs(SingleRunningJobs):

    submit = flow.Child(SubmitExportAnimDataJob)

    @classmethod
    def mapped_type(cls):
        return ExportAnimDataJob


class MayaAnimProduct(MayaProduct):
    FAMILY = "AnimProduct"
    _anim = flow.Parent(2)

    def _process_scene(self, job, worker):
        from maya import cmds
        from smks_studio.flow.common.dcc_scripts.maya.utils import set_range
        logger = logging.getLogger("kabaret.smks_studio.maya")

        # set timeline
        first, last = self._task._shot.montage.get_scene_range()
        set_range(first, last, messager=worker.message)

        # Update casting from duplicated assets
        casting = self._anim.get_casting()
        refs = {}
        if cmds.ls('duplicate_asset', type='objectSet'):
            nodes = cmds.sets('duplicate_asset', query=True) or []
            for n in nodes:
                namespace = cmds.referenceQuery(n, namespace=True).replace(':', '')
                refs[namespace] = cmds.referenceQuery(n, filename=True, withoutCopyNumber=True)
        for namespace in refs:
            try:
                asset, id = namespace.rsplit('_id', 1)
            except ValueError:
                logger.warning("Reference %s is not a valid reference !" % namespace)
                continue
            casted = casting.find(asset, id)
            if not casted:
                asset = self.root().project().assets.get_mapped(asset)
                logger.info('Add duplicated reference {} to casting'.format(namespace))
                casted = casting.add(asset, id, origin="Duplicated asset in Animation")
                self._task.inputs.add_input_from_asset(asset, id)

        # Clean Maya Actors
        self.fix_actors_paths(job, worker)
        self.post_configure_scene(job, worker)

    def post_configure_scene(self, job, worker):
        pass


class MayaPreBakeProduct(MayaAnimProduct):
    """
    Scene prepared for Bake anim, it unloads all references to make the scene faster to open
    and to evaluate. The baking should load one by one each reference

    The generation of this product also produce AnimProduct of the same task and export
    camera information
    """
    FAMILY = 'PreBake'

    parallel = flow.BoolParam(True)

    def export_camera(self, worker, shot, camera):
        """
        Export all cameras works/products:
         * MayaAnimCamWork
         * CameraAnimMayaProduct,
         * CameraBaked
         * CameraAttributesJsonProduct
        :return: produced works and products (cam_work, cam_product, cam_bake, cam_attributes)
        :rtype: tuple[MayaAnimCamWork, CameraAnimMayaProduct, CameraBaked, CameraAttributesJsonProduct]
        """
        from .camera import (
            CameraTask, MayaAnimCamWork, CameraAnimMayaProduct,
            CameraBaked, CameraAttributesJsonProduct
        )
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import export_alembic_camera

        ref = maya_utils.get_reference_of([camera])[0]
        maya_utils.reap_reference(ref, False)

        cam_task = shot.get_task_of_type(CameraTask)
        cam_work = cam_task.get_work_of_type(MayaAnimCamWork, create=True)
        cam_product = cam_task.get_product_of_type(CameraAnimMayaProduct, create=True)
        cam_bake = cam_task.get_product_of_type(CameraBaked, create=True)
        cam_attributes = cam_task.get_product_of_type(CameraAttributesJsonProduct, create=True)

        maya_utils.export_scene(cam_work.file_path(), objects=[camera],
                                messager=worker.message)
        maya_utils.export_scene(cam_product.file_path(), objects=[camera], keep_reference=False,
                                messager=worker.message)
        export_alembic_camera(camera, cam_bake.file_path(), messager=worker.message)
        cam_attributes.export(cam_attributes.file_path(), worker)
        cam_task.scene_cameras.set([camera] + maya_utils.cmds.listRelatives(camera, parent=True))
        return cam_work, cam_product, cam_bake, cam_attributes

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        source = self.main_source.get()

        STEPS = 4

        worker.set_progress(0, STEPS, 'Initializing Scene')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)

        anim_product = self._task.get_product_of_type(MayaAnimProduct, strict=True)
        maya_utils.save_scene(anim_product.file.path(), worker.message)

        worker.set_progress(1, STEPS, 'Bake Constraints')
        if self.parallel.get():
            maya_utils.switch_eval_mode("parallel")
        else:
            maya_utils.switch_eval_mode("dg")

        maya_utils.bake_constrained_ctrls()
        # created into anim scene, but maybe too dangerous or not accurate anymore
        # let's see if someone is complaining

        shot = self._task.get_shot()
        camera = None
        cam_work = cam_product = cam_bake = cam_attrs = None

        # EXPORT CAM
        try:
            camera = maya_utils.get_camera(shot.get_cameras())
        except IndexError:
            try:
                camera = maya_utils.get_user_cameras()[0]
            except IndexError:
                worker.warning("Cannot find any camera to export !")
        if camera:
            worker.set_progress(2, STEPS, 'Export Camera {}'.format(camera))
            cam_work, cam_product, cam_bake, cam_attrs = self.export_camera(worker, shot, camera)

        # UNLOADING REFS
        worker.set_progress(3, STEPS, 'Unloading References')
        for ref in cmds.ls(rf=True):
            if not ref.startswith('CM'):
                maya_utils.unload_reference(ref)

        worker.set_progress(3, STEPS, 'Save')
        maya_utils.save_scene(self.file_path(), worker.message)

        # PUBLISH
        worker.set_progress(STEPS, STEPS, 'Publish')
        if job.do_publish.get():
            validate = job.do_validate.get()
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Export Product From {}".format(self.name())
            if cam_product:
                for product in (cam_work, cam_product):
                    product.file.do_publish(message, False)
                    product.file.touch()
                for product in (anim_product, cam_bake, cam_attrs):
                    product.file.do_publish(message, validate)
                    product.file.touch()
            self.do_publish(message, validate)
        self.synchronize_casting_from_scene()


class ForAfterEffectsProduct(MayaAnimProduct):
    """
    Exports a scene for the cam of the shot, and a locator for each character in the anim work.
    This scene is destined for After Effects, where Laura can do whatever she does with it.
    Locators are named with a null_ prefix, this is mandatory for After Effects to recognize it
    """
    FAMILY = "ForAfterEffects"

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset import CharTask
        from smks_studio.flow.burrow.project.shot.anim.camera import CameraTask
        from smks_core import naming_conventions
        anim_work = self.main_source.get()
        maya_utils.open_scene(anim_work.file.get_valid_filename())
        self.file.add_to_versioning()
        shot = self._anim.get_shot()

        worker.set_progress(0, 100, "Initializing For After Effect Product")

        # Get naming convention
        naming_convention_name = self.root().project().get_settings().global_settings.naming_convention.get()
        naming_convention = naming_conventions.get_convention(naming_convention_name)
        STEPS = 7

        worker.set_progress(1 / STEPS * 100, 100, "Creating camera")

        # Get cam
        cam_name = naming_convention.get_name("", "camera")

        try:
            shot_cam = shot.get_task_of_type(CameraTask).scene_cameras.get()[-1]
        except IndexError:
            shot_cam = "CM_{}:{}".format(shot.name(), cam_name)

        shot_cam_shape = cmds.listRelatives(shot_cam, s=True)[0]
        cam_transform, cam_shape = cmds.camera(name="{}_{}".format(shot.name(), cam_name))

        # Rename created cam cause cmds.camera adds a 1 to it for some reason...
        cam_transform = cmds.rename(cam_transform, "{}_{}".format(shot.name(), cam_name))
        cam_shape = cmds.listRelatives(cam_transform, s=True)[0]

        to_delete_list = cmds.parentConstraint(shot_cam, cam_transform)

        # Create a dict that contains connected plugs, to disconnect them afterwards
        connections = dict()
        for at in cmds.listAttr(shot_cam_shape, k=True):
            input_plug = "{}.{}".format(shot_cam_shape, at)
            output_plug = "{}.{}".format(cam_shape, at)
            cmds.connectAttr(input_plug, output_plug)
            connections[input_plug] = output_plug
        to_export = [cam_transform]

        # Create a locator for each character and constrain it to it's head joint
        for item in shot.casting.mapped_items():
            if not isinstance(item.casted.get(), CharTask):
                continue

            namespace = item.reference_id.get()
            head_ctrl = "{}:{}".format(namespace, naming_convention.get_name("head", "controller", side="middle"))

            char_loc = cmds.spaceLocator(name="null_{}".format(namespace))[0]

            to_delete_list.append(cmds.parentConstraint(head_ctrl, char_loc)[0])
            to_export.append(char_loc)

        worker.set_progress(2 / STEPS * 100, 100, "Baking constraints")
        # Bake constraints
        scene_range = shot.montage.get_scene_range()
        cmds.bakeResults(to_export, time=scene_range)

        worker.set_progress(3 / STEPS * 100, 100, "Deleting constraints")
        # Delete constraints
        cmds.delete(to_delete_list)

        worker.set_progress(4 / STEPS * 100, 100, "Disconnecting attributes")
        # Disconnect attributes
        for key in connections.keys():
            try:
                cmds.disconnectAttr(key, connections.get(key))
            except RuntimeError:
                pass

        worker.set_progress(5 / STEPS * 100, 100, "Exporting scene")
        # Export
        cmds.select(to_export)
        cmds.file(self.file_path(), exportSelected=True, type="mayaAscii", force=True)

        worker.set_progress(6 / STEPS * 100, 100, "Publishing")
        if job.do_publish.get():
            validate = job.do_validate.get()
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Export Product From {}".format(self.name())

                self.do_publish(message, validate)

        worker.set_progress(100, 100, "Done")


# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.attributes_json import (
    CameraAttributesJsonProduct
)
from smks_studio.flow.burrow.products.maya.baked import (
    CameraBaked
)
from smks_studio.flow.burrow.project.shot.anim import BaseAnimTask, MayaAnimWork
from smks_studio.flow.burrow.project.asset.actors import MayaAnimActor


class CameraMayaProduct(MayaProduct):

    def _process_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.reap_references(worker.message)
        for camera in utils.ls(cameras=True):
            cam_parents = utils.cmds.listRelatives(camera, parent=True)
            if cam_parents:
                worker.message("Finding camera {}".format(camera))
                self._task.scene_cameras.set([camera] + cam_parents)
                break
        utils.save_scene(self.file.path())


class CameraAnimMayaProduct(CameraMayaProduct):

    FAMILY = "CameraAnim"

    auto_update = flow.BoolParam(True)


class ResetCamAction(SmksAction):

    _cam = flow.Parent()

    def run(self, button):
        self._cam.reset_camera()


class MayaCamWork(MayaAnimWork):

    def pre_build_work(self):
        pass

    def configure_scene(self, worker, source_path, work_file):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.open_new_scene(work_file, self.get_maya_settings(), worker.message)

        camera_parent = maya_utils.make_transforms("CM_Main")
        if source_path and os.path.isfile(source_path):
            maya_utils.add_reference(source_path, namespace='CM_%s' % self._shot.name(), parent=camera_parent)
        maya_utils.save_scene(work_file, worker.message)

    def build(self, job, worker):

        is_update = job.update.get()
        source = self.main_source.get()
        source_path = ''

        if source:
            source_path = source.get_direct_read_path()
        work_file = self.file.working_path()

        max_value = 2 + len(self._task.inputs.mapped_names())

        worker.set_progress(0, max_value, 'Initializing Scene.')
        self.configure_scene(worker, source_path, work_file)

        if job.do_publish.get():
            worker.set_progress(2, 2, 'Publishing Scene.')
            message = job.publish_message.get() or ("Update Work" if is_update else "Build Work")
            self.file.do_publish(message, job.do_validate.get())


class MayaAnimCamWork(MayaCamWork):

    def configure_scene(self, worker, source_path, work_file):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.open_scene(source_path, self.get_maya_settings(), worker.message)

        shot_range = self._shot.get_scene_range()
        try:
            camera = maya_utils.get_camera(self._shot.get_cameras())
        except IndexError:
            camera = maya_utils.get_user_cameras()[0]
        maya_utils.export_scene(work_file, objects=[camera], messager=worker.message)

        maya_utils.open_scene(work_file, self.get_maya_settings(), worker.message)
        maya_utils.set_range(shot_range[0]-1, shot_range[1]+1, worker.message)
        maya_utils.save_scene(work_file)


class CameraTask(BaseAnimTask):
    TYPENAME = 'Camera'

    scene_cameras = flow.Param([]).ui(editable=False)
    reset_camera_action = flow.Child(ResetCamAction).ui(label="Reset Camera")

    def __init__(self, parent, name):
        super(CameraTask, self).__init__(parent, name)
        # if not len(self.inputs):
        #     self.reset_camera()

    def reset_camera(self, wait=False):
        import time
        from smks_studio.flow.burrow.project.asset.actors import ActorizationTask
        self.inputs.clear()

        cam = self.root().project().assets.get_default_cam()
        cam = cam.get_task_of_type(ActorizationTask)
        if not cam:
            raise RuntimeError("Cannot make camera for shot, there is no camera asset !")

        input = self.inputs.add_input_from_product(cam.get_product_of_type(MayaAnimActor, create=True))
        self.works.clear()
        self.products.clear()
        work = self.works.add_work_from(input, MayaCamWork)
        output = self.products.add_product_from(work, CameraMayaProduct)
        output.main_source.set(work)

        job = work.initialize(force=True, do_publish=True, do_validate=True)
        if wait:
            job.wait()
            time.sleep(3.5)
            output_job = output.make_product_jobs.running_job.get()
            if output_job:
                output_job.wait()
            else:
                output.generate(force=True, do_publish=True, do_validate=True).wait()
            time.sleep(3.5)
        return output

    def available_product_types(self):
        return [CameraMayaProduct, CameraAnimMayaProduct, CameraBaked, CameraAttributesJsonProduct]

    def get_default_product_type(self):
        return CameraMayaProduct

    @classmethod
    def enabled_casting_actor_types(cls):
        return []

    def on_validate(self, product):
        from smks_studio.flow.burrow.project.shot.lighting import ConfoAnimTask, LightingTask
        from smks_studio.flow.burrow.project.shot.fx import FXTask

        if isinstance(product, MayaCamWork):
            if isinstance(product, MayaAnimCamWork):
                new_product = self.get_product_of_type(CameraAnimMayaProduct, create=True)
            else:
                new_product = self.get_product_of_type(CameraMayaProduct, create=True)
            new_product.main_source.set(product)
            new_product.generate(force=True, do_publish=True, do_validate=True)

        if isinstance(product, CameraAnimMayaProduct):

            # generate cameraBaked and Json products
            for product_type in (CameraBaked, CameraAttributesJsonProduct):

                new_product = self.get_product_of_type(product_type, create=True)
                new_product.main_source.set(product)

                for task_type in (ConfoAnimTask, LightingTask, FXTask):
                    task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
                    if not new_product.name() in task.inputs.mapped_items():
                        task.inputs.add_input_from_product(new_product)

                new_product.generate(force=True, do_publish=True, do_validate=True)

        if isinstance(product, (CameraBaked, CameraAttributesJsonProduct)):
            for task_type in (ConfoAnimTask, LightingTask, FXTask):
                task = self.get_shot().get_task_of_type(task_type, strict=True)
                if task and not product.name() in task.inputs.mapped_items():
                    task.inputs.add_input_from_product(product)

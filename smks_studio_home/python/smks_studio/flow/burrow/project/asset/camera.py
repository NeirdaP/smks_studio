# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction


class MakeCameraJob(MayaLocalJob):

    _cam = flow.Parent(2)

    def run_job(self, worker):
        from .setup import SetupTask
        from .actors import ActorizationTask, MayaAnimActor
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim
        from third_party.smks_core.rigging import cam as cam_rigging
        from third_party.smks_core.utils.maya import cameras

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(0, 5, "Init Scene")

        task = self._cam.get_task_of_type(SetupTask, create=True)
        cam_work = task.get_default_work(create=True)  # create work before running maya process
        task = self._cam.get_task_of_type(ActorizationTask, create=True)
        cam_actor = task.get_product_of_type(MayaAnimActor, create=True)

        setup_scene = cam_work.file
        actor_scene = cam_actor.file
        maya_settings = self.get_maya_settings()
        cam_name = "camera"

        setup_scene.add_to_versioning()
        utils.open_new_scene(setup_scene.path(), maya_settings)
        worker.set_progress(2, 5, "Create Camera")
        cam, cam_shape = cameras.create_default_camera(cam_name)
        cam_rigging.rig_cam(self._cam, cam_name)
        utils.add_objects_to_set([cam], bake.get_baking_sets_basename(self._cam.name()))

        worker.set_progress(4, 5, "Save & Publish")
        utils.save_scene(setup_scene.path())
        setup_scene.do_publish("Init Cam", False)
        utils.save_scene(actor_scene.path())
        actor_scene.do_publish("Init Cam", True)

        self._cam.cam_object_name.set("%s" % cam_name)
        worker.set_progress(5, 5, "End")

        self._cam.touch()

    def get_maya_settings(self):
        return self._cam.get_maya_settings_dict()

    def get_image_settings(self):
        return self._cam.get_image_settings()


class MakeCameraJobs(SingleRunningJobs):

    def mapped_type(cls):
        return MakeCameraJob


class SubmitMakeCameraJob(RunJobAction):

    _cam = flow.Parent()

    def _configure_job(self, job, button):
        from .setup import SetupTask
        from .actors import ActorizationTask, MayaAnimActor

        task = self._cam.get_task_of_type(SetupTask, create=True)
        task.get_default_work(create=True)  # create work before running maya process
        task = self._cam.get_task_of_type(ActorizationTask, create=True)
        task.get_product_of_type(MayaAnimActor, create=True)
        self._cam.touch()

    def _get_jobs(self, button):
        return self._cam.make_cam_jobs

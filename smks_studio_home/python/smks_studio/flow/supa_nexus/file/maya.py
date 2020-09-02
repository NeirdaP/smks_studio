from kabaret import flow

from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.job import Job


from . import ProductionWorkFile


class InitJob(Job):
    _scene = flow.Parent(2)

    settings = flow.Param(dict())

    def run(self):
        import maya.cmds as cmds

        cmds.file(newFile=True, force=True)
        cmds.file(rename=self._scene.path())

        settings = self.settings.get()
        w = settings.get('width', 0)
        h = settings.get('height', 0)

        if w > 0 and h > 0:
            cmds.setAttr("vraySettings.width", w)
            cmds.setAttr("vraySettings.height", h)

            calculated_dar = w / (h * 1.0)
            cmds.setAttr("vraySettings.aspectRatio", calculated_dar)


class InitializeJobs(flow.Map):

    @classmethod
    def mapped_type(cls):
        return Job

    def create_job(self):
        import datetime
        import getpass
        time_str = datetime.datetime.now().strftime('%Y_%m_%d_%Hh%M_%S')
        user = getpass.getuser()
        job_name = '%s_%s_%s' % (self.mapped_type().__name__, time_str, user)

        job = self.add(job_name)
        return job


class MayaScene(ProductionWorkFile):

    TYPE = 'Maya'

    edit = flow.Child(MayaEdit)
    initialize_jobs = flow.Child(InitializeJobs)

    def do_init(self, settings, inputs, async):
        from smks_studio.flow.common.job.worker import maya_worker
        super(MayaScene, self).do_init(settings, inputs, async)

        job = self.initialize_jobs.create_job()

        env = self.production().get_environment(self.edit.get_env_namespace())
        job.start(asynchronous=async, executable=env.get_mayapy(), worker_module=maya_worker)

    @classmethod
    def extension(cls):
        return '.ma'

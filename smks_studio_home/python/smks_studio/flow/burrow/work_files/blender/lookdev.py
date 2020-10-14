# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, LocalJob, RunJobAction
from smks_studio.flow.common.jobs.blender_job import BlenderJob

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work

from smks_studio.flow.common.file.blender import BlenderScene


class InitializeJob(BlenderJob):
    _blender_work = flow.Parent(2)

    def get_log_filename(self):
        sequence_path = self._blender_work.path()
        log_path = os.path.normpath(
            sequence_path + '/.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def get_blender_exe(self):
        return self._blender_work.file.blender_edit._get_executable('')

    def set_load_progress(self, message, progression):
        self.set_progress(progression * 0.75, 100, message)

    def run_job(self, worker):
        import bpy
        import tempfile
        import shutil

        from smks_studio.flow.organ.organ_procs.blender import utils
        self.set_progress(10, 100, "Initialize scene")

        settings = self._blender_work.get_settings().as_dict()
        utils.apply_settings(settings)

        bpy.context.preferences.system.memory_cache_limit = 12288

        work_file = self._blender_work.file
        work_file.add_to_versioning()
        tmp_file = tempfile.NamedTemporaryFile(suffix='.blend', delete=False).name
        bpy.ops.wm.save_as_mainfile(filepath=tmp_file)
        shutil.copyfile(tmp_file, work_file.path())
        self.set_progress(80, 100, "Publishing")
        work_file.do_publish("Initialize", True)


class InitializeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitializeJob


class SubmitMakeBABJobs(RunJobAction):

    ICON = 'blender'

    _jobs = flow.Parent()

    def _get_jobs(self, button):
        return self._jobs

    def _configure_job(self, job, button):
        pass


class BlenderLookdev(Work):

    with flow.group("Pipe Stuff"):
        initialize_jobs = flow.Child(InitializeJobs)

    def _injection_provider(self, slot_name, default_type):
        return BlenderScene

    def initialize(self):
        job = self.initialize_jobs.create_job()
        job.submit()
        self.initialize_jobs.touch()

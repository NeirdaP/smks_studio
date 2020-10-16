# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work

from smks_studio.flow.common.file.maya import MayaScene, MayaBinaryScene


class InitializeJob(MayaLocalJob):
    _setup = flow.Parent(2)

    def run_job(self, worker):
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_module
        from smks_studio.flow.organ.organ_procs import assets as assets_module

        setup_scene = self._setup.file

        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())

        worker.message('INIT MAYA:')

        nb_steps = 3
        step = 0

        step += 1
        worker.set_progress(step, nb_steps, 'Initializing scene.')

        setup_scene.add_to_versioning()

        if not os.path.exists(setup_scene):
            assets_module.init_maya_scene(setup_scene, worker.message)

        maya_module.open_new_scene(setup_scene, maya_settings, worker.message)
        maya_module.save_scene(worker.message)

        step += 1
        worker.set_progress(step, nb_steps, 'Publishing Scene.')
        setup_scene.do_publish('Initialized', True)

    def get_mod_scene(self):
        return self._setup.asset.mod.scene.get_valid_filename()

    def get_maya_settings(self):
        return self._setup.get_settings().get_maya_settings_dict()


class InitializeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitializeJob


class DefaultMayaWork(Work):

    with flow.group("Pipe Stuff"):
        initialize_jobs = flow.Child(InitializeJobs)

    def _injection_provider(self, slot_name, default_type):
        return MayaScene

    def initialize(self):
        job = self.initialize_jobs.create_job()
        job.submit()
        self.initialize_jobs.touch()


class DefaultMayaBinaryWork(Work):

    with flow.group("Pipe Stuff"):
        initialize_jobs = flow.Child(InitializeJobs)

    def _injection_provider(self, slot_name, default_type):
        return MayaBinaryScene

    def initialize(self):
        job = self.initialize_jobs.create_job()
        job.submit()
        self.initialize_jobs.touch()

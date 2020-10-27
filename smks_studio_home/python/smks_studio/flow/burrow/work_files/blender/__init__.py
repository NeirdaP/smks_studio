# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.common.file.blender import BlenderScene

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


class BuildBlenderWorkJob(BlenderJob):
    _work = flow.Parent(2)

    def run_job(self, worker):
        self._work.build_work(self, worker)


class BlenderWork(Work):

    def _injection_provider(self, slot_name, default_type):
        return BlenderScene

    def get_build_work_job_type(self):
        return BuildBlenderWorkJob

    def build_work(self, job, worker):
        import bpy
        import os

        super(BlenderWork, self).build_work(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")

        if main_source and os.path.isfile(main_source.path()):
            bpy.ops.wm.open_mainfile(filepath=main_source.get_direct_read_path())

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True
        bpy.context.preferences.system.memory_cache_limit = 12288

        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'
        bpy.ops.wm.save_as_mainfile(filepath=self.file.path())

        job.set_progress(80, 100, "Publishing Surfacing")
        self.file.do_publish("Initialize BAB", True)

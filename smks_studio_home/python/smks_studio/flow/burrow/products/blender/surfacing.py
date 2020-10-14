# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, LocalJob, RunJobAction
from smks_studio.flow.common.jobs.blender_job import BlenderJob

from smks_studio.flow.supa_nexus.dpa.file.product import Product

from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.jobs.blender_job import BlenderJob


class MakeBlenderSurfacingJob(BlenderJob):

    _product = flow.Parent(2)

    def run_job(self, worker):
        self._product.make_product(self, worker)


class BlenderSurfacing(Product):
    FAMILY = 'Surfacing'

    def _injection_provider(self, slot_name, default_type):
        return BlenderScene

    def get_generation_job_type(self):
        return MakeBlenderSurfacingJob

    def make_product(self, job, worker):
        import bpy

        super(BlenderSurfacing, self).make_product(job, worker)

        if not self.source.get():
            self.source.set(self._work)

        job.set_progress(0, 100, "Initialize")

        bpy.ops.wm.open_mainfile(filepath=self.source.get().file.get_direct_read_path())

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True
        bpy.context.preferences.system.memory_cache_limit = 12288

        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'
        bpy.ops.wm.save_as_mainfile(filepath=self.file.path())

        job.set_progress(80, 100, "Publishing Surfacing")
        self.file.do_publish("Initialize BAB", True)

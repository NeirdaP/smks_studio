# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.common.file.blender import BlenderScene

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


class BuildBlenderWorkJob(BlenderJob):
    _work = flow.Parent(2)

    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def run_job(self, worker):
        self._work.build_work(self, worker)


class BlenderWork(Work):

    def _injection_provider(self, slot_name, default_type):
        return BlenderScene

    def get_build_work_job_type(self):
        return BuildBlenderWorkJob

    def build_work(self, job, worker):
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        import bpy
        import os

        self.file.add_to_versioning()
        main_source = self.main_source.get()
        source_path = ''
        if main_source:
            source_path = main_source.file_path()

        job.set_progress(0, 100, "Initialize")

        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(use_global=False, confirm=False)

        if os.path.isfile(source_path) and source_path.endswith('.blend'):
            bpy.ops.wm.open_mainfile(filepath=source_path)

        for input in self._task.inputs.mapped_items():
            print(input, input.name())
            input_path = input.file_path()

            if input_path.endswith('.abc'):
                bpy.ops.wm.alembic_import(filepath=input_path)
            elif isinstance(input, ProductRefInput):
                product = input.product.get()
                if isinstance(product, TexturesFolderProduct):
                    texture_path = product.folder.path()
                    blender_utils.add_shader_from_texture_folder(texture_path)

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True
        bpy.context.preferences.system.memory_cache_limit = 12288

        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'
        bpy.ops.wm.save_as_mainfile(filepath=self.file.path())

        job.set_progress(80, 100, "Publishing")
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())

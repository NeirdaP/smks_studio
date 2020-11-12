# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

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
        worker.set_log_filename(self.get_log_filename())
        print(worker._log_filename)
        self._work.build_work(self, worker)


class BlenderWork(Work):

    def _injection_provider(self, slot_name, default_type):
        return BlenderScene

    def get_build_work_job_type(self):
        return BuildBlenderWorkJob

    def _ingest_input(self, worker, main_source_path, input):
        from smks_studio.utils.file import is_image

        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import assignment

        input_path = input.file_path()
        ext = os.path.splitext(input_path)[1]
        asset_name = self._asset.name()

        namespace = ''
        try:
            namespace = input.namespace.get()
        except AttributeError as e:
            print(e)

        if ext == '.abc':
            blender_utils.import_alembic(input_path, namespace)
        elif ext == '.blend' and os.path.abspath(input_path) != os.path.abspath(main_source_path):
            blender_utils.append_blender_objects(input_path, namespace)
        elif ext == '.json':
            try:
                return assignment.make_shader_from_json(input_path, material_prefix=self._asset.name().upper()+':')
            except Exception as e:
                import traceback
                worker.warning("Error when reading %s: %s" % (os.path.basename(input_path), e))
                traceback.print_exc()
        elif is_image(input_path):
            blender_utils.add_image(input_path)
        elif isinstance(input, ProductRefInput):
            product = input.product.get()
            if isinstance(product, TexturesFolderProduct):
                texture_path = product.folder.path()
                blender_utils.add_images(texture_path)

    def _init_blender_settings(self):
        import bpy

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True
        bpy.context.preferences.system.memory_cache_limit = 12288
        bpy.context.preferences.filepaths.use_relative_paths = False
        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'

    def configure_scene(self, worker, source_path):
        pass

    def default_collection_name(self):
        return "%s_%s:MODEL" % (self._asset.ASSET_SHORT_TYPE, self._asset.name())

    def build_work(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        import bpy

        self.file.add_to_versioning()
        main_source = self.main_source.get()
        source_path = ''
        if main_source:
            source_path = main_source.file_path()

        job.set_progress(0, 100, "Initialize")
        blender_utils.remove_all()
        self._init_blender_settings()

        if os.path.isfile(source_path) and source_path.endswith('.blend'):
            bpy.ops.wm.open_mainfile(filepath=source_path)

        default_collection = blender_utils.create_collection(self.default_collection_name())

        for input in self._task.inputs.mapped_items():
            blender_utils.set_active_collection(default_collection.name)
            print(bpy.context.collection, bpy.context.collection.name)
            self._ingest_input(worker, source_path, input)

        self.configure_scene(worker, source_path)

        bpy.ops.file.make_paths_absolute()
        bpy.ops.wm.save_as_mainfile(filepath=self.file.path(), relative_remap=False)

        job.set_progress(80, 100, "Publishing")
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from . import BlenderWork


class BlenderLookdevWork(BlenderWork):

    def build_work(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import createLookdev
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

        for input in self._task.inputs.mapped_items():
            self._ingest_input(source_path, input)

        asset_name = self._asset.name()
        root = createLookdev.rename_root(asset_name)

        model_collections = '{0}:MODEL'.format(asset_name)
        meshList = blender_utils.list_all_meshes()
        meshList = [msh for msh in meshList if msh.parent == root]
        createLookdev.clean_n_configure_meshes(meshList, asset_name)
        blender_utils.create_collection(model_collections, objects=meshList)

        bpy.ops.file.make_paths_absolute()
        bpy.ops.wm.save_as_mainfile(filepath=self.file.path(), relative_remap=False)

        job.set_progress(80, 100, "Publishing")
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())

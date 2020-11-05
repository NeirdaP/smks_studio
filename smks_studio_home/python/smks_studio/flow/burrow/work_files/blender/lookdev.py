# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
from kabaret import flow

from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.action.blender import BlenderContext

from . import BlenderWork


class SubmitBlenderRender(SmksAction):

    OK = 'Submit'
    DEFAULT_MESSAGE = "Submit render"


class LookdevContext(BlenderContext):

    submit_to_muster = flow.Child(SubmitBlenderRender)


class BlenderLookdevWork(BlenderWork):

    _context = flow.Child(LookdevContext)

    def get_context_node(self):
        return self._context

    def _ingest_input(self, main_source_path, input):
        import bpy

        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import createLookdev

        input_path = input.file_path()
        ext = os.path.splitext(input_path)[1]
        asset_name = self._asset.name()

        namespace = ''
        try:
            namespace = input.namespace.get()
        except AttributeError as e:
            namespace = input.name()

        if ext == '.abc':
            objects = blender_utils.import_alembic(input_path, namespace)
            createLookdev.rename_root(asset_name)
            createLookdev.clean_n_configure_meshes(objects, asset_name)
            bpy.ops.file.make_paths_absolute()
            bpy.ops.wm.save_as_mainfile(filepath=self.file.path(), relative_remap=False)
        else:
            return super(BlenderLookdevWork, self)._ingest_input(main_source_path, input)

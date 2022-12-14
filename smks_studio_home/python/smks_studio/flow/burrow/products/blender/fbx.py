# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from . import BlenderProduct
from smks_studio.flow.common.file.fbx import FBXScene


class BlenderFBX(BlenderProduct):
    TYPENAME = 'MeshExport'

    def child_value_changed(self, child_value):
        if child_value is self.basename:
            self.file._basename.set(self._asset.name())
        else:
            super(BlenderFBX, self).child_value_changed(child_value)

    @classmethod
    def type_name(cls):
        return "FBX Modelling"

    def _injection_provider(self, slot_name, default_type):
        return FBXScene

    def build(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils
        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Open Scene")

        if main_source:
            bpy.ops.wm.open_mainfile(filepath=main_source.get_direct_read_path())
        job.set_progress(25, 100, "Export")
        meshes = utils.list_meshes("*", get_hierarchy=True)
        if not meshes:
            raise RuntimeError("Cannot find meshes from *%s*:MODEL*" % self._asset.name())
        worker.message("Exporting %d meshes" % len(meshes))
        utils.remove_all_modifiers(meshes)
        utils.export_fbx(self.file.working_path(), meshes)

        job.set_progress(90, 100, "Publish")
        if job.do_publish.get():
            self.file.do_publish("Export FBX", job.do_validate.get())

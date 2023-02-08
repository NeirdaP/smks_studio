# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from . import BlenderProduct
from smks_studio.flow.common.file.fbx import FBXScene
from kabaret import flow


class BlenderModellingFBX(BlenderProduct):
    TYPENAME = 'MeshExport'

    export_origin = flow.Param("Blender").ui(editable=False)
    scale_info = flow.Param(0.1).ui(editable=False)

    def child_value_changed(self, child_value):
        if child_value is self.basename:
            self.file._basename.set(self._asset.name())
        else:
            super(BlenderModellingFBX, self).child_value_changed(child_value)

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
            bpy.ops.wm.open_mainfile(filepath=main_source.file_path())
        job.set_progress(25, 100, "Export")

        utils.kill_instances()

        meshes = utils.list_meshes("*%s*:MODEL*" % self._asset.name(), get_hierarchy=True)
        if not meshes:
            raise RuntimeError("Cannot find meshes from *%s*:MODEL*" % self._asset.name())
        controllers = utils.list_controllers("*%s*:MODEL*" % self._asset.name(), get_hierarchy=True)
        meshes += controllers
        worker.message("Exporting %d meshes for MeshExport" % len(meshes))
        utils.set_maya_name_attribute(meshes)
        utils.remove_all_modifiers(meshes)
        utils.reset_normals(meshes)
        utils.freeze_transforms(meshes)

        utils.export_fbx(self.file.working_path(), meshes, scale=0.1)

        job.set_progress(90, 100, "Publish")
        if job.do_publish.get():
            self.file.do_publish("Export FBX", job.do_validate.get())

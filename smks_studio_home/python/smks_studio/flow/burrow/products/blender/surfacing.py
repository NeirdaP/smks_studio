# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from smks_studio.flow.common.file.fbx import FBXScene
from . import BlenderProduct


class BlenderSurfacing(BlenderProduct):
    TYPENAME = 'Surfacing'


class BlenderFBXforSubstance(BlenderProduct):
    TYPENAME = 'ForSubstanceExport'

    def __init__(self, parent, name):
        super(BlenderFBXforSubstance, self).__init__(parent, name)
        if self.basename.get() != self._asset.name():
            self.basename.set(self._asset.name())

    def child_value_changed(self, child_value):
        if child_value is self.basename:
            self.file._basename.set(self._asset.name())
        else:
            super(BlenderFBXforSubstance, self).child_value_changed(child_value)

    @classmethod
    def type_name(cls):
        return "FBX for Substance"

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
        utils.select(utils.list_meshes("*%s*:MODEL*" % self._asset.name()))

        try:
            os.makedirs(os.path.dirname(self.file.working_path()))
        except OSError:
            pass
        bpy.ops.export_scene.fbx(filepath=self.file.working_path(), use_selection=True, bake_anim=False)

        job.set_progress(90, 100, "Publish")
        if job.do_publish.get():
            self.file.do_publish("Export FBX", job.do_validate.get())

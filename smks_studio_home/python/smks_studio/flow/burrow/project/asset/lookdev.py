# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.file.fbx import FBXScene

from smks_studio.flow.burrow.products.blender import BlenderProduct

from smks_studio.flow.burrow.work_files.blender.lookdev import BlenderLookdevWork
from smks_studio.flow.burrow.products.images.render import RenderProduct

from .asset_task import AssetProductTask


class BlenderFBXforSubstance(BlenderProduct):
    FAMILY = 'MeshExport'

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

    def make_product(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils
        super(BlenderProduct, self).make_product(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Open Scene")

        if main_source:
            bpy.ops.wm.open_mainfile(filepath=main_source.get_direct_read_path())
        job.set_progress(25, 100, "Export")
        utils.select(utils.list_all_meshes("*%s*:MODEL*" % self._asset.name()))
        bpy.ops.export_scene.fbx(filepath=self.file.working_path(), use_selection=True)

        job.set_progress(90, 100, "Publish")
        if job.do_publish.get():
            self.file.do_publish("Export FBX", job.do_validate.get())


class LookdevTask(AssetProductTask):
    _asset = flow.Parent()

    LOOKDEV_INPUT = "LookdevSet"

    def __init__(self, parent, name):
        super(AssetProductTask, self).__init__(parent, name)
        try:
            lookdev_set = self.inputs.get_mapped(self.LOOKDEV_INPUT)
        except flow.MappedNameError:
            project = self.root().project()
            lookdev_set = self.inputs.add_input_from_file(project.common_resources.lookdev_render_set,
                                                          self.LOOKDEV_INPUT)
        lookdev_set.namespace.set("Lookdev Set")
        if not len(self.works.mapped_names()):
            work = self.works.add('', BlenderLookdevWork)
            # work.main_source.set(lookdev_set)

    def available_work_types(self):
        return [BlenderLookdevWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLookdevWork

    def available_product_types(self):
        return [BlenderFBXforSubstance, RenderProduct]

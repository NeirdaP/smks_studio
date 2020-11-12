# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.products.maya import MayaProduct

from smks_studio.flow.burrow.work_files.blender.lookdev import BlenderLookdevWork

from .asset_task import AssetProductTask


class LookdevProduct(MayaProduct):
    pass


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
            work.main_source.set(lookdev_set)

    def available_work_types(self):
        return [BlenderLookdevWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLookdevWork

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.lighting import LightingTask
from smks_studio.flow.burrow.work_files.houdini import HoudiniFXWork
from smks_studio.flow.burrow.project.asset.actors import MayaGPUCacheActor, MayaLayoutActor, MayaAnimActor


class InitRenderAction(flow.Action):
    _product = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        if not self._product.file.is_versioned():
            self._product.file.add_to_versioning()
            self._product.touch()


class FXRenderProduct(RenderProduct):

    init = flow.Child(InitRenderAction)  # type: InitRenderAction

    @classmethod
    def type_name(cls):
        return "FX Render"


class FXTask(LightingTask):
    TYPENAME = 'FX'
    ICON = 'fxs'

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

    def get_default_work_type(self):
        return HoudiniFXWork

    def available_work_types(self):
        return [HoudiniFXWork]

    def get_folder(self, basename, create=True):
        """
        For FX Muster, create a folder for the given pass
        :param basename:
        :param create:
        :return:
        """
        name = self.make_folder_key(basename)
        try:
            render = self.products.get_mapped(name)
        except flow.MappedNameError:
            if create:
                render = self.products.direct_add_product(name, FXRenderProduct)
            else:
                raise KeyError("There is no folder with name %r" % basename)
        return render.folder

    def enabled_casting_actor_types(self):

        return [MayaGPUCacheActor, MayaLayoutActor, MayaAnimActor]
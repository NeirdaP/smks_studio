# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask


class FXRenderProduct(RenderProduct):
    pass


class FXTask(ShotProductTask):
    TYPENAME = 'FX'
    ICON = 'fxs'

    def available_product_types(self):
        return [FXRenderProduct]

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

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

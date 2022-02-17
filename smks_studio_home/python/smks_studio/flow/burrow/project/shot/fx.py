# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.lighting import LightingTask
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.blender.cache import FXCacheProduct
from smks_studio.flow.burrow.work_files.houdini import HoudiniFxCache, HoudiniFXWork
from smks_studio.flow.burrow.project.asset.actors import MayaGPUCacheActor


class InitRenderAction(flow.Action):
    _product = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        if not self._product.file.is_versioned():
            self._product.file.add_to_versioning()
            self._product.touch()


class FXRenderProduct(RenderProduct):

    init = flow.Child(InitRenderAction)

    @classmethod
    def type_name(cls):
        return "FX Render"


class FXTask(LightingTask):
    TYPENAME = 'FX'
    ICON = 'fxs'

    def available_product_types(self):
        return [BlenderProduct, FXRenderProduct]

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

    def get_default_work_type(self):
        return HoudiniFXWork

    def available_work_types(self):
        return [HoudiniFXWork, HoudiniFxCache]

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

        return [MayaGPUCacheActor]

    def on_validate(self, product):
        import shutil

        if isinstance(product, FXCacheProduct):
            next_task = self.get_shot().get_task_of_type(LightingTask, create=True, strict=True)
            work = next_task.get_work_of_type(FXCacheWork, create=True)
            work.main_source.set(product)
            work_path = work.file_path()
            product_path = product.get_direct_read_path()

            shutil.copytree(product_path, work_path, dirs_exist_ok=True)

            work.file.do_publish('Copy cache from %s' % product.basename.get(), True)
        return super(FXTask, self).on_validate(product)
# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.work_files.nuke import NukeWork
from smks_studio.flow.burrow.products.images.render import SendRenderToProdTracker
from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask


class SendCompToProdTracker(SendRenderToProdTracker):
    _task = flow.Parent(3)
    _shot = flow.Parent(5)

    burn_in = flow.Param(False).ui(hidden=True)

    def get_sounds(self):
        return [dict(path=sound) for sound in self._shot.get_sounds()]


class CompRenderProduct(RenderProduct):
    send_to_prod_tracker = flow.Child(SendCompToProdTracker)

    def on_validate(self, file):
        if file is self.file:
            self.movie.type.set('mp4')
        if not file.path().endswith('EXR') and '_Output' in file.path():
            super(CompRenderProduct, self).on_validate(file)


class CompTask(ShotProductTask):
    TYPENAME = 'Compositing'
    ICON = 'compo'
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/compositing"

    def available_work_types(self):
        return [NukeWork]

    def get_default_work_type(self, for_basename=''):
        return NukeWork

    def available_product_types(self):
        return [CompRenderProduct]

    def default_product(self):
        for product in self.products.mapped_items():
            if '_Output' in product.name() and 'EXR' not in product.name():
                return product
        return super(CompTask, self).default_product()

    def default_images_product(self):
        for product in self.products.mapped_items():
            if '_Output' in product.name() and 'EXR' not in product.name():
                return product
        return super(CompTask, self).default_images_product()

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.FX]

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

    def get_folder(self, basename, create=True):
        """
        For Comp Muster, get a folder for the given pass
        :param basename:
        :param create: if True creates the render folder
        :return:
        """
        name = self.make_folder_key(basename)
        try:
            render = self.products.get_mapped(name)
        except flow.MappedNameError:
            if create:
                render = self.products.direct_add_product(name, CompRenderProduct)
            else:
                raise KeyError("There is no folder with name %r" % basename)
        return render.folder

    def get_folder_from_scene_name_and_render_name(self, scene_basename, render_name, create=False):
        """
        For Comp Muster, get the render folder for the the scene name and
        write node name
        :param scene_basename:
        :param render_name:
        :param create: if True creates the render folder
        """
        basename = self.make_folder_name(scene_basename, render_name)
        return self.get_folder(basename, create)

    def make_folder_name(self, scene_basename, render_name):
        """
        For Comp Muster, format the render folder name according to the the scene name and
        write node name
        :param scene_basename:
        :param render_name:
        """
        basename = scene_basename.split('.', 1)[0].split('=', 1)[-1] + '-Render_' + render_name
        return basename

    def allow_bab(self):
        return True

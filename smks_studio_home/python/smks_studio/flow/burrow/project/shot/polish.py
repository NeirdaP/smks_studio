# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow
from smks_kabaret.flow import SmksAction

from smks_studio.flow.burrow.products.images.render import RenderProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_studio.flow.burrow.work_files.after_effects import AfterEffectsWork


class CreateNewRenderVersionAction(SmksAction):

    _product = flow.Parent()  # type: PolishRenderProduct
    CANCEL, OK = "Cancel", "Ok"

    def run(self, button):
        if button == self.CANCEL:
            return
        version, output_folder = self._product.create_new_render_folder()

        first_frame = self._product.get_task().get_shot().get_montage().first.get()
        first_frame = os.path.join(output_folder, '%s.%04i.png' % (os.path.basename(output_folder), first_frame))

        if not os.path.isfile(first_frame):
            with open(first_frame, 'w') as fh:
                fh.write('#\n# Template file name done by Kabaret\n#\n\n')

        self.logger.info(
            "The new render folder has been created, here is the path to use:\n{}".format(output_folder)
        )


class PolishRenderProduct(RenderProduct):

    create_new_version = flow.Child(CreateNewRenderVersionAction).ui(hidden=True)

    def on_prod_ready(self, file, *args, **kwargs):
        if file is self.file:
            self.movie.type.set('mp4')
        if not file.path().endswith('EXR') and '_Output' in file.path():
            super(PolishRenderProduct, self).on_prod_ready(file)


class PolishTask(ShotProductTask):
    TYPENAME = 'Polish'
    TASK_SHORT_TYPE = "PLH"
    ICON = 'polish'
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/polish"
    AVAILABLE_PRODUCT_TYPES = {
        PolishRenderProduct
    }

    def __init__(self, parent, name):
        super(PolishTask, self).__init__(parent, name)
        if not self.outputs:
            product = self.outputs.add('', self.get_default_product_type())
            product.main_source.set(self.default_work())

        # Tweak because a scumbag named Raph asked to change AfterFX to AfterEffects
        for work in self.works.mapped_items():
            if not work.file.path_extension():  # these work lose its type
                self.works.change_type(work.name(), AfterEffectsWork)

    @classmethod
    def departments(cls):
        from smks_kabaret.flow.user import UserDepartments
        return [UserDepartments.FX]

    def available_work_types(self):
        return [AfterEffectsWork]

    def get_default_work_type(self, for_basename=''):
        return AfterEffectsWork

    def available_product_types(self):
        return self.AVAILABLE_PRODUCT_TYPES

    def get_default_product_type(self):
        return PolishRenderProduct

    def default_product(self):
        for product in self.products.mapped_items():
            if '_Output' in product.name() and 'EXR' not in product.name():
                return product
        return super(PolishTask, self).default_product()

    def default_images_product(self):
        for product in self.products.mapped_items():
            if '_Output' in product.name() and 'EXR' not in product.name():
                return product
        return super(PolishTask, self).default_images_product()

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

    def get_folder(self, basename, create=True):
        """
        For Dispatcher, create a folder for the given pass
        :param basename:
        :param create:
        :return:
        """
        name = self.make_folder_key(basename)
        try:
            render = self.products.get_mapped(name)
        except flow.MappedNameError:
            if create:
                render = self.products.direct_add_product(name, PolishRenderProduct)
            else:
                raise KeyError("There is no folder with name %r" % basename)
        return render.folder

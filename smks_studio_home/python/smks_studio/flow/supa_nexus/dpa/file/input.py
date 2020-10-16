import os

from kabaret import flow

from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.file.path import FolderMixin, FileMixin
from smks_studio.flow.common.action.edit_action import ExploreEditAction

from .product import ProductRef


class BaseInput(flow.Object, FileMixin):

    def path(self):
        raise NotImplementedError()


class DiskInput(BaseInput):

    file_path = flow.Param()
    explore_edit = flow.Child(ExploreEditAction).ui(label="Explore")

    def path(self):
        return self.file_path.get()


class Input(BaseInput):

    product = flow.Connection(flow.Object)

    def path(self):
        product = self.product.get()
        if product:
            return product.get_direct_read_path()
        return ''


class ImportProductsAction(SmksAction):
    pass


class ImportFilesAction(SmksAction):

    _inputs = flow.Parent()

    path = flow.Param('').ui(editor='path', multi=True, mode='r')

    DEFAULT_MESSAGE = 'Import server files'
    CANCEL, OK = 'Cancel', 'Import'

    def run(self, button):
        if button is self.CANCEL:
            return

        for path in self.path.get().split(';'):
            input_name = os.path.basename(path).replace('-', '_').replace(' ', '_').split('.', 1)[0]
            input = self._inputs.add(input_name, DiskInput)
            input.file_path.set(path)
        self._inputs.touch()


class ImportDirectory(SmksAction):

    _inputs = flow.Parent()

    path = flow.Param('').ui(editor='path', multi=True, mode='d')

    DEFAULT_MESSAGE = 'Import server directory'
    CANCEL, OK = 'Cancel', 'Import'

    def run(self, button):
        if button is self.CANCEL:
            return

        for root, folder, files in os.walk(self.path.get()):
            for file in files:
                file_path = os.path.join(root, file)
                input_name = os.path.basename(file).replace('-', '_').replace(' ', '_').split('.', 1)[0]
                if not self._inputs.has_mapped_name(input_name):
                    input = self._inputs.add(input_name, DiskInput)
                else:
                    input = self._inputs.get_mapped(input_name)
                input.file_path.set(file_path)
        self._inputs.touch()


class Inputs(flow.Map, FolderMixin):
    EXTENSIONS = dict({
        ".ma": "maya",
        ".mb": "maya",
        ".png": "image",
        ".tx": "image",
        ".jpg": "image",
        ".psd": "photoshop",
        ".abc": "alembic",
        ".blend": "blender"
    })

    import_files = flow.Child(ImportFilesAction)
    import_directory = flow.Child(ImportDirectory)
    import_products = flow.Child(ImportProductsAction)

    @classmethod
    def mapped_type(cls):
        return BaseInput

    def columns(self):
        return ["Filename"]

    def _fill_row_cells(self, row, item):
        row['Filename'] = os.path.basename(item.path())

    def _fill_row_style(self, style, item, row):
        if isinstance(item, DiskInput):
            style['activate_oid'] = item.explore_edit.oid()
        extension = os.path.splitext(item.path())[-1]
        style['icon'] = self.EXTENSIONS.get(extension, "file")

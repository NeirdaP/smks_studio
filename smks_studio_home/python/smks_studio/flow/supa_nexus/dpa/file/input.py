import os

from kabaret import flow

from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.file.path import FolderMixin, FileMixin
from smks_studio.flow.common.file.versioning import Versionable
from smks_studio.flow.common.action.edit_action import ExploreEditAction


class SetPriorityAction(SmksAction):
    _input = flow.Parent()
    _inputs = flow.Parent(2)

    priority = flow.SessionParam(0)
    OK = "Set"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.priority.set(self._input.priority.get())
        return super(SetPriorityAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        self._input.priority.set(self.priority.get())
        self._input.touch()
        self._inputs.touch()


class RemoveInputAction(SmksAction):

    _input = flow.Parent()
    _inputs = flow.Parent(2)
    _group = flow.Parent(3)

    DEFAULT_MESSAGE = "Are you sure you want to remove this input"
    OK = "Remove !"

    def run(self, button):
        if button == self.CANCEL:
            return
        _group = self._group
        self._inputs.remove(self._input.name())
        return self.get_result(goto=_group.oid())


class BaseInput(flow.Object, FileMixin):

    priority = flow.Param(0)
    namespace = flow.Param('')
    set_priority = flow.Child(SetPriorityAction)
    remove_input = flow.Child(RemoveInputAction)

    def path(self):
        raise NotImplementedError()

    def file_path(self):
        return self.path()


class DiskInput(BaseInput):

    EXTENSIONS = dict({
        ".ma": "maya",
        ".mb": "maya",
        ".png": "image",
        ".tx": "image",
        ".jpg": "image",
        ".tif": "image",
        ".tiff": "image",
        ".psd": "photoshop",
        ".abc": "alembic",
        ".blend": "blender"
    })

    file = flow.Param()
    explore_edit = flow.Child(ExploreEditAction).ui(label="Explore")

    def path(self):
        return self.file.get() or ''

    def _fill_ui(self, ui):
        ui['activate_oid'] = self.explore_edit.oid()
        extension = os.path.splitext(self.path())[-1]
        ui['icon'] = self.EXTENSIONS.get(extension, "file")


class ProductRefInput(BaseInput):

    product = flow.Connection(flow.Object)
    version = flow.Param("VALID")

    def path(self):
        product = self.product.get()
        version = self.version.get()
        if product:
            if not version or version == "VALID":
                path = product.get_direct_read_path()
                if os.path.exists(path):
                    return path
                return product.file_path()
            else:
                return product.get_version_path(version)
        return ''

    def get_direct_read_path(self):
        return self.path()

    def _fill_ui(self, ui):
        product = self.product.get()
        if product:
            ui['icon'] = product.ICON
            product._fill_ui(ui)

    def update_from_source(self, source):
        session = self.root().session()
        to_remove = []
        refs = self._mng.refs() + self.product._mng.refs()
        for oid in refs:
            try:
                parent_oid = session.cmds.Flow.get_parent_oid(oid)
            except:
                to_remove.append(oid)
            else:
                try:
                    session.cmds.Flow.call(parent_oid, "update_from_source", [self], dict())
                except Exception as e:
                    print("Cannot update ", oid, e)


class VersionableRefInput(BaseInput):

    file = flow.Connection(flow.Object)

    def path(self):
        file = self.file.get()
        if file:
            path = file.get_direct_read_path()
            if os.path.exists(path):
                return path
            return file.path()
        return ''

    def _fill_ui(self, ui):
        file = self.file.get()
        if file:
            ui['icon'] = file.ICON
            file._fill_ui(ui)


class ImportProductsAction(SmksAction):
    pass


class AddFileInputsAction(SmksAction):

    _inputs = flow.Parent()

    path = flow.Param('').ui(editor='path', multi=True, mode='r')
    copy = flow.BoolParam(False).ui(label="Copy/Import")

    DEFAULT_MESSAGE = 'Add new inputs'
    CANCEL, OK = 'Cancel', 'Add'

    def run(self, button):
        if button is self.CANCEL:
            return

        for path in self.path.get().split(';'):
            try:
                self._inputs.add_input_from_file(path, copy=self.copy.get())
            except flow.MappedNameError:
                pass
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
                try:
                    self._inputs.add_input_from_file(file_path)
                except flow.MappedNameError:
                    pass
        self._inputs.touch()


class AddFileConnectAction(flow.ConnectAction):

    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        files = []
        for o in objects:
            if isinstance(o, Versionable):
                files.append(o)
        if files:
            return "Add %i files" % len(files)
        return None

    def run(self, objects, urls):
        for file in objects:
            if not isinstance(file, Versionable):
                continue
            self._inputs.add_input_from_file(file)
        self._inputs.touch()


class AddProductConnectAction(flow.ConnectAction):

    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        from .product import Product

        products = []
        for o in objects:
            if isinstance(o, Product) or isinstance(o, Product.ref_type()):
                products.append(o)
        if products:
            return "Add %i products" % len(products)
        return None

    def run(self, objects, urls):
        from .product import Product

        for product in objects:
            if isinstance(product, Product.ref_type()):
                product = product.get()
            if not isinstance(product, Product):
                continue
            self._inputs.add_input_from_product(product)
        self._inputs.touch()


class AddTaskConnectAction(flow.ConnectAction):

    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        from smks_studio.flow.common.task import Task

        tasks = []
        for o in objects:
            if isinstance(o, Task) or isinstance(o, Task.ref_type()):
                tasks.append(o)
        if tasks:
            return "Add tasks products"
        return None

    def run(self, objects, urls):
        import logging

        from smks_studio.flow.common.task import Task

        for task in objects:
            if isinstance(task, Task.ref_type()):
                task = task.get()
            if not isinstance(task, Task):
                continue
            try:
                for product in task.get_outputs():
                    self._inputs.add_input_from_product(product)
            except NotImplementedError:
                logging.getLogger("kabaret.smks_studio").error("Cannot use %s as Input" % task.name())
        self._inputs.touch()


class Inputs(flow.Map, FolderMixin):

    ICON = "input"

    add_files = flow.Child(AddFileInputsAction)
    import_directory = flow.Child(ImportDirectory)
    import_products = flow.Child(ImportProductsAction)

    _add_file_connect_action = flow.Child(AddFileConnectAction)
    _add_product_connect_action = flow.Child(AddProductConnectAction)
    _add_task_connect_action = flow.Child(AddTaskConnectAction)

    @classmethod
    def mapped_type(cls):
        return BaseInput

    def columns(self):
        return ["Filename"]

    def _fill_row_cells(self, row, item):
        path = item.path()
        dirname = os.path.basename(os.path.dirname(path))
        row['Filename'] = os.path.join(dirname, os.path.basename(path))

    def _fill_row_style(self, style, item, row):
        item._fill_ui(style)

    def mapped_items(self, page_num=0, page_size=None):
        items = super(Inputs, self).mapped_items(page_num, page_size)
        return sorted(items, key=lambda x: x.priority.get())

    def add(self, name, object_type=None):
        input = super(Inputs, self).add(name, object_type)
        input.priority.set(10 + len(self.mapped_names()))
        return input

    def add_input_from_file(self, file, input_name='', priority=-1, copy=False):
        import shutil
        if isinstance(file, Versionable):
            path = file.path()
            input_type = VersionableRefInput
        else:
            path = file
            input_type = DiskInput

        basename = os.path.basename(path)

        if copy:
            try:
                os.makedirs(self.path())
            except:
                pass
            shutil.copyfile(path, os.path.join(self.path(), basename))
            file = os.path.join(self.path(), basename)
            input_type = DiskInput

        if not input_name:
            input_name = basename.replace('-', '_').replace(' ', '_').split('.', 1)[0]
        try:
            input = self.add(input_name, input_type)
        except ValueError:
            input = self.get_mapped(input_name)
        input.file.set(file)
        if priority >= 0:
            input.priority.set(priority)
        return input

    def add_input_from_product(self, product):
        for input in self.mapped_items():
            if isinstance(input, ProductRefInput) and input.product.get() == product:
                return input
        input_name = os.path.basename(product.basename.get()).replace('-', '_').replace(' ', '_').split('.', 1)[0]
        input = self.add(input_name, ProductRefInput)
        input.product.set(product)
        return input

import os

from kabaret import flow

from smks_kabaret.flow import VirtualChild
from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.path import FolderMixin, FileMixin
from smks_studio.flow.common.jobs.local_job import LocalJob, RunJobAction, SingleRunningJobs


class Bank(flow.Map):

    @classmethod
    def mapped_type(cls):
        return ProductRef

    def columns(self):
        return ["Name", "File", "Type"]

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Name=item.name(),
            File=item.filename(),
            Type=item.__class__.__name__
        ))


class ProductRef(flow.Object):
    product = flow.Connection(File)


class MakeProductJob(LocalJob):

    _product = flow.Parent(2)

    def run_job(self, worker):
        self._product.make_product()


class MakeProductJobs(SingleRunningJobs):

    _product = flow.Parent()
    
    def mapped_type(cls):
        return MakeProductJob

    def _get_mapped_item_type(self, mapped_name):
        try:
            return self._product.get_generation_job_type()
        except (NotImplementedError, AttributeError):
            return super(MakeProductJobs, self)._get_mapped_item_type(mapped_name)


class AvailableProductType(flow.values.ChoiceValue):

    _work = flow.Parent(3)

    def __init__(self, parent, name):
        super(AvailableProductType, self).__init__(parent, name)
        self.choices_dict = dict()

    def choices(self):
        from smks_studio.utils.python.string import titlelized

        if not self.choices_dict:
            self.choices_dict = dict((titlelized(type.__name__), type) for type in self._work.available_product_types())
            default = self._work.get_default_product_type()
            if default:
                self.set(titlelized(default.__name__))
            elif not self.get():
                try:
                    self.set(next(iter(self.choices_dict.keys())))
                except StopIteration:
                    pass
        return self.choices_dict.keys()

    def get_type(self):
        from smks_studio.utils.python.string import titlelized

        if not self.choices_dict:
            self.choices_dict = dict((titlelized(type.__name__), type) for type in self._work.available_product_types())
        return self.choices_dict[self.get()]


class UpdateProduct(RunJobAction):
    ICON = 'job'

    _product = flow.Parent()
    validate_after_init = flow.Param(False).ui(editor='bool')

    OK = 'Update'

    def _get_jobs(self, button):
        return self._product.make_product_jobs

    def _configure_job(self, job, button):
        self._product.configure_product_job(job)


class Product(flow.Object, flow.InjectionProvider, FileMixin):
    FAMILY = 'Product'

    _parent = flow.Parent()
    _work = flow.Parent(2)

    basename = flow.Param("").ui(hidden=True).watched()
    source = flow.Connection(flow.Object)
    auto_update = flow.BoolParam(False)
    update = flow.Child(UpdateProduct)
    file = flow.Child(File).injectable().ui(expanded=True)

    with flow.group("Pipe Stuff"):
        make_product_jobs = flow.Child(MakeProductJobs).ui(hidden=True)

    def __init__(self, parent, name):
        super(Product, self).__init__(parent, name)
        if not self.basename.get():
            self.basename.set(self.name())
        if self.file._basename.get() != self.basename.get():
            self.file._basename.set(self.basename.get())

    def configure_product_job(self, job):
        pass

    def _injection_provider(self, slot_name, default_type):
        return None

    def child_value_changed(self, child_value):
        if child_value is self.basename:
            self.file._basename.set(self.basename.get())

    def get_generation_job_type(self):
        raise NotImplementedError()

    def run_make_product_job(self):
        job = self.make_product_jobs.create_job()
        self.configure_product_job(job)
        job.submit()
        self.make_product_jobs.touch()
        self.touch()

    def make_product(self, job, worker):
        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

    def path(self):
        return self._parent.path()


class AddProductAction(SmksAction):

    _products = flow.Parent()
    _work = flow.Parent(2)
    _group = flow.Parent(4)

    type = flow.Param('', AvailableProductType).watched()
    filename = flow.Param('')

    DEFAULT_MESSAGE = 'Add new product:'
    OK = 'Add'

    def __init__(self, parent, name):
        super(AddProductAction, self).__init__(parent, name)
        self.filename.set('')
        if self.type.get():
            try:
                self.filename.set_default_value("%s-%s" % (self._group.files_prefix(), self.type.get_type().FAMILY))
            except AttributeError:
                self.filename.set_default_value("%s-%s" % (self._group.name(), self.type.get_type().FAMILY))

    def child_value_changed(self, child_value):
        try:
            self.filename.set_default_value("%s-%s" % (self._group.files_prefix(), self.type.get_type().FAMILY))
        except AttributeError:
            self.filename.set_default_value("%s-%s" % (self._group.name(), self.type.get_type().FAMILY))

    def run(self, button):
        if button == self.CANCEL:
            return
        self._products.add(self.filename.get(), self.type.get_type())
        self._products.touch()
        self._work.touch()


class Products(flow.Map, FolderMixin):
    _parent = flow.Parent()
    add_product = flow.Child(AddProductAction)

    @classmethod
    def mapped_type(cls):
        return Product

    def path_basename(self):
        return "OUT"

    def new_entry_name(self):
        id = len(self)
        while self.has_mapped_name('P%04i' % id):
            id = id + 1
        return 'P%04i' % id

    def add(self, basename, object_type=None):
        if not basename:
            basename = self._parent.name()

        current_files = self.mapped_items()
        try:
            new_entry = super(Products, self).add(basename, object_type)
        except (ValueError, TypeError):
            new_entry = super(Products, self).add(self.new_entry_name(), object_type)
        new_entry.basename.set(basename)
        basename, ext = os.path.splitext(basename)
        i = 1
        for file in current_files:
            if file.path() == new_entry.path():
                i = i + 1
                new_entry.basename.set('%s%02d%s' % (basename, i, ext))
        new_entry.file._basename.set(new_entry.basename.get())
        return new_entry

    def columns(self):
        return ['Name', 'Type', 'Summary']

    def _fill_row_cells(self, row, item):
        from smks_studio.utils.python.string import titlelized

        try:
            row['Name'] = os.path.relpath(item.file.path(), self.path())
        except:
            row['Name'] = os.path.relpath(item.path(), self.path())
        row['Type'] = titlelized(item.__class__.__name__)
        row['Summary'] = item.summary()

    def _fill_row_style(self, style, item, row):
         item.file._fill_ui(style)


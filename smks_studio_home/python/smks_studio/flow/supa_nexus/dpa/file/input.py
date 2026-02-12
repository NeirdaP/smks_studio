"""
This module contains some classes to list the inputs we want to generate a work.

An "Input" should refer to a Work, a Product or a not "piped" file
"""
import os

from kabaret import flow

from smks_kabaret.flow import SmksAction, SmksConnection, SmksMap, SmksObject
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.file.file import File, Folder
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.versioning import Versionable
from smks_studio.flow.common.jobs.local_job import PythonLocalJob, LocalJob, SingleRunningJobs
from smks_studio.flow.supa_nexus.dpa.file.work_file import InputsVersionsChoice
from smks_studio.flow.common.file import versioning
from kabaret.app import resources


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


class BaseInput(SmksObject):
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
    })

    INGEST_PRIORITY = 150

    _inputs = flow.Parent()
    _task = flow.Parent(2)

    enabled = flow.BoolParam(True)
    priority = flow.Param(0).ui(editable=False)
    namespace = flow.Param('').ui(editable=False)
    version = flow.Param(InputsVersionsChoice.DEFAULT).ui(editable=False)
    set_priority = flow.Child(SetPriorityAction).ui(hidden=True)
    remove_input = flow.Child(RemoveInputAction).ui(hidden=True)

    def get_priority(self):
        return self.INGEST_PRIORITY, self.priority.get()

    def path(self):
        raise NotImplementedError()

    def get_file(self):
        return None

    def get_direct_read_path(self, revision_path=False, in_repo=False, version=""):
        return self.path()

    def is_ref_valid(self):
        """
        Check if the reference is valid. e.g : For a ProductInput it will check if the product is not None
        :return: True or False
        """
        raise NotImplementedError()

    def file_path(self):
        return self.path()

    def summary(self):
        try:
            path = self.file_path()
        except NotImplementedError:
            return "NYI"
        else:
            return os.path.basename(path)

    def _fill_ui(self, ui):
        try:
            extension = os.path.splitext(self.path())[-1]
        except NotImplementedError:
            return
        ui['icon'] = self.EXTENSIONS.get(extension, "file")


class DiskInput(BaseInput):
    file = flow.Param()
    explore_edit = flow.Child(ExploreEditAction).ui(label="Explore")

    def path(self):
        return self.file.get() or ''

    def _fill_ui(self, ui):
        super(DiskInput, self)._fill_ui(ui)
        ui['activate_oid'] = self.explore_edit.oid()

    def is_ref_valid(self):
        if self.file.get():
            return True
        else:
            return False


class ProductRefInput(BaseInput):
    product = SmksConnection(flow.Object).ui(editable=False)

    def get_priority(self):
        if self.product.get():
            return self.product.get().INGEST_PRIORITY, self.priority.get()
        return super(ProductRefInput, self).get_priority()

    def pull_to_local(self, pull_dependencies=True, progress_visitor=None):
        actor = self.product.get()
        if actor:
            return actor.file.pull_to_local(pull_dependencies, progress_visitor)
        return ""

    def is_ref_valid(self):
        if self.product.get():
            return True
        else:
            return False

    def get_file(self):
        product = self.product.get()
        if product:
            return product.file
        return None

    def path(self):
        product = self.product.get()
        version = self.version.get()
        if product:
            if not version or version == versioning.HERO:
                path = product.get_direct_read_path()
                if path and os.path.exists(path):
                    return path
                return product.file_path()
            else:
                return product.get_version_path(version)
        return ''

    def get_prod_ready_versions(self):
        product = self.product.get()
        if product:
            return product.file.get_prod_ready_versions()
        return []

    def _fill_ui(self, ui):
        product = self.product.get()
        if product:
            ui['icon'] = product.ICON
            product.file._fill_ui(ui)

    def update_from_source(self, source, wait_timeout=0):
        import logging
        session = self.root().session()
        to_remove = []
        refs = self._mng.refs() + self.product._mng.refs()
        for oid in refs:
            print("INPUT: ON VALIDATE UPDATE REF", oid)
            try:
                parent_oid = session.cmds.Flow.get_parent_oid(oid)
            except:
                to_remove.append(oid)
            else:
                try:
                    session.cmds.Flow.call(parent_oid, "update_from_source", [self], dict())
                except Exception as e:
                    import traceback
                    logging.getLogger("kabaret.smks_studio.burrow").debug(traceback.format_exc())
                    print("Cannot update ", oid, e)

    def summary(self):
        return self.name()

    def is_latest_version(self):
        product = self.product.get()
        if not product:
            return False

        available_versions = product.file.versions.get()
        if not available_versions:
            return False
        return self.version.get() in [available_versions[0], versioning.HERO]

    def get_direct_read_path(self, revision_path=False, in_repo=False, version=""):
        product = self.product.get()
        if not product:
            return ""

        version = version or self.version.get()
        vs_system = self.root().project().versioning_system()

        if not version or version == vs_system.get_prod_ready_version():
            path = product.file.get_direct_read_path(revision_path, in_repo)
            if os.path.exists(path):
                return path
            return product.file.path()
        else:
            return product.get_version_path(version)


class RenderActorChoice(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    _task = flow.Parent(3)
    _input = flow.Parent()

    def __init__(self, parent, name):
        super(RenderActorChoice, self).__init__(parent, name)
        self._choices = dict()

    def get(self):
        if not self._choices:
            self.compute_choices()
        return super(RenderActorChoice, self).get()

    def compute_choices(self):
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
        asset = self._input.asset.get()
        if not asset:
            return []

        task = asset.get_task_of_type(MayaShadingTask, create=True)
        available = set(output.type_name() for output in task.outputs.mapped_items())
        choices = [(type.type_name(), type) for type in self._task.enabled_casting_actor_types()]
        choices = [type for type in choices if type[0] in available]
        self._choices = dict(choices)
        if choices:
            value = super(RenderActorChoice, self).get()
            if not value or value not in self._choices:
                default_choice = choices[0][0]
                if self._default_value != default_choice:
                    self.set_default_value(default_choice)
                    self.set(default_choice)
        return self._choices

    def choices(self):
        self.compute_choices()
        return list(self._choices.keys())

    def get_actor(self, actor_type=None):
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
        if actor_type and actor_type in self._choices:
            value = actor_type
        else:
            value = self.get()
            if not value or value not in self._choices:
                return None
        asset = self._input.asset.get()
        task = asset.get_task_of_type(MayaShadingTask, create=True)
        return task.get_product_of_type(self._choices[value])

    def get_actor_type(self):
        value = self.get()
        if not value or value not in self._choices:
            return None
        return self._choices[value]

    def set_actor_type(self, actor_type):
        """
        :param type[smks_studio.flow.supa_nexus.dpa.file.product.Product] actor_type:
        """
        self.compute_choices()
        for name, existing_type in self._choices.items():
            if existing_type is actor_type:
                self.set(name)
                return

    def set_from_path(self, path):
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
        asset = self._input.asset.get()
        task = asset.get_task_of_type(MayaShadingTask, create=True)
        basename = os.path.basename(path)
        vs_system = self.root().project().versioning_system()

        if not self._choices:
            self.compute_choices()

        for choice, product_type in self._choices.items():

            product = task.get_product_of_type(product_type)
            if not product:
                print("Task {} of asset {} has no product {}, skipping set actor type from path".format(
                    task, asset, product_type))
                return
            file = product.get_direct_read_path()

            if (os.path.basename(file).replace(f".{vs_system.get_prod_ready_version()}", "") ==
                    basename.replace(f".{vs_system.get_prod_ready_version()}", "")):
                self.set(choice)
                return


class InitInputJob(PythonLocalJob):
    _input = flow.Parent(2)

    do_publish = flow.Param(False).ui(editable=False)
    make_prod_ready = flow.Param(False).ui(editable=False)

    def run_job(self, worker):
        self._input.build(self, worker)


class InitInputJobs(SingleRunningJobs):
    _product = flow.Parent()

    def mapped_type(cls):
        return LocalJob

    def add(self, name, object_type=None):
        if not object_type:
            try:
                object_type = self._product.get_build_input_job_type()
            except (NotImplementedError, AttributeError):
                object_type = InitInputJob
        return super(InitInputJobs, self).add(name, object_type)


class InitializeAction(SmksAction):
    ICON = 'build'

    _input = flow.Parent()

    publish = flow.BoolParam(True)
    validate = flow.BoolParam(False)

    DEFAULT_MESSAGE = 'Initialize:'
    OK, FORCE = 'Initialize', 'Override'

    def get_buttons(self):
        path = self._input.file.path()
        if os.path.isfile(path):
            self.set_warning_message("The file %s already exists" % path, "Override it ?")
            return [self.CANCEL, self.FORCE]
        self.message.set("Initialize %r" % path)
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        self._input.initialize(do_publish=self.publish.get(), make_prod_ready=self.validate.get())


class CopyPathAction(SmksAction):
    _input = flow.Parent()

    def run(self, button):
        try:
            from qtpy import QtWidgets
        except ImportError:
            raise RuntimeError("Copy/Paste is not available without GUI")
        QtWidgets.QApplication.clipboard().setText(self._input.get_direct_read_path())


class VersionableInput(BaseInput, flow.InjectionProvider, FolderMixin):
    basename = flow.Param("").ui(hidden=True).watched()
    initialize_action = flow.Child(InitializeAction).ui(label="Initialize...", hidden=True)
    copy_path = flow.Child(CopyPathAction).ui(hidden=True)

    with flow.group("Files"):
        file = flow.Child(File).injectable(True).ui(expanded=True)

    build_input_jobs = flow.Child(InitInputJobs)

    def __init__(self, parent, name):
        super(VersionableInput, self).__init__(parent, name)

        if not self.basename.get():
            self.basename.set(self.path_basename())

        if self.file._basename.get() != self.basename.get():
            self.file._basename.set(self.basename.get())

    def child_value_changed(self, child_value):
        if child_value is self.basename:
            self.file._basename.set(self.basename.get())

    def is_ref_valid(self):
        if self.file.get():
            return True
        else:
            return False

    def path(self):
        return self._inputs.path()

    def file_path(self):
        return self.file.path()

    def get_file(self):
        return self.file

    def get_direct_read_path(self, revision_path=False, in_repo=False, version=""):
        path = self.file.get_direct_read_path(revision_path, in_repo, version=version)
        if os.path.exists(path):
            return path
        return self.file.path()

    def _fill_ui(self, ui):
        file = self.file
        if file:
            ui['icon'] = file.ICON
            file._fill_ui(ui)

    def configure_input_job(self, job, **kwargs):
        for key, value in kwargs.items():
            try:
                getattr(job, key).set(value)
            except AttributeError:
                pass

    def get_build_input_job_type(self):
        raise NotImplementedError()

    def build(self, job, worker):
        self.file.add_to_versioning()
        with open(self.file.working_path(), 'w'):
            pass

    def run_build_input_job(self, **kwargs):
        """
        Run a building job
        :param kwargs: values which configure the job flow.Parameters. The job type should have "do_publish" and
        "make_prod_ready" parameters
        :return: the creating job, you can use job.wait() to wait for the job process ending
        """
        job = self.build_input_jobs.create_job(force=kwargs.get("force", False))
        self.configure_input_job(job, **kwargs)
        job.submit()
        self.build_input_jobs.touch()
        self.touch()
        return job

    def initialize(self, **kwargs):
        return self.run_build_input_job(**kwargs)


class VersionableRefInput(BaseInput):
    file = SmksConnection(flow.Object).ui(editable=False)

    def path(self):
        file = self.file.get()
        if file:
            path = file.get_direct_read_path()
            if os.path.exists(path):
                return path
            return file.path()
        return ''

    def is_ref_valid(self):
        if self.file.get():
            return True
        else:
            return False

    def _fill_ui(self, ui):
        file = self.file.get()
        if file:
            ui['icon'] = file.ICON
            file._fill_ui(ui)


class ImportProductsAction(SmksAction):
    pass


class AddExternalFileAsInputsAction(SmksAction):
    _inputs = flow.Parent()

    path = flow.Param('').ui(editor='path', multi=True, mode='r')
    copy = flow.BoolParam(False).ui(label="Copy/Import")

    DEFAULT_MESSAGE = 'Add new inputs'
    CANCEL, OK = 'Cancel', 'Add'

    def allow_context(self, context):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return False
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.SUP)

    def run(self, button):
        if button is self.CANCEL:
            return

        for path in self.path.get().split(';'):
            path = path.strip()
            if path and os.path.exists(path):
                try:
                    self._inputs.add_input_from_file(path, copy=self.copy.get())
                except flow.MappedNameError:
                    pass
        self._inputs.touch()


class AddFileInputAction(SmksAction):
    pass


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
        from .product import BaseProduct

        products = []
        for o in objects:
            if isinstance(o, BaseProduct) or isinstance(o, BaseProduct.ref_type()):
                products.append(o)
        if products:
            return "Add %i products" % len(products)
        return None

    def run(self, objects, urls):
        from .product import BaseProduct

        for product in objects:
            if isinstance(product, BaseProduct.ref_type()):
                product = product.get()
            if not isinstance(product, BaseProduct):
                continue
            self._inputs.add_input_from_product(product)
        self._inputs.touch()


class AddTaskConnectAction(flow.ConnectAction):
    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        import logging
        from smks_studio.flow.common.task import Task

        outputs = []
        logger = logging.getLogger("kabaret.smks_studio")
        for o in objects:
            if isinstance(o, Task) or isinstance(o, Task.ref_type()):
                try:
                    outputs += o.get_outputs()
                except (NotImplementedError, AttributeError):
                    logger.debug("Cannot use %s as Input" % o.name())
        if outputs:
            return "Add tasks outputs"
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


class CleanDirtyInputs(SmksAction):
    _inputs = flow.Parent()

    DEFAULT_MESSAGE = "You are about to remove broken and duplicate inputs"

    CLEAR_NONE_DUPLICATES = "Do it"

    def _fill_ui(self, ui):
        self.message.set(self.DEFAULT_MESSAGE)

    def get_buttons(self):
        return [self.CLEAR_NONE_DUPLICATES, self.CANCEL]

    @classmethod
    def clear_none_inputs(cls, inputs):
        """
        Clear the invalid inputs of a given inputs map
        :param inputs: flow map of inputs
        """
        for input in inputs.mapped_items():  # Clear None ref
            if not input.is_ref_valid():
                inputs.remove(input.name())

    @classmethod
    def clear_duplicate_inputs(cls, inputs):
        """
        Clear the duplicate ProductRedInput inputs
        :param inputs: flow map of inputs
        """
        remove_inputs = []
        existing_inputs = set()
        for input in inputs.mapped_items():
            if isinstance(input, ProductRefInput):
                if input.product.get().name() in existing_inputs:
                    remove_inputs.append(input)
                else:
                    existing_inputs.add(input.product.get().name())
        for input in remove_inputs:
            inputs.remove(input.name())

    def run(self, button):
        if button is self.CANCEL:
            return
        if button is self.CLEAR_NONE_DUPLICATES:
            self.clear_none_inputs(self._inputs)
            self.clear_duplicate_inputs(self._inputs)
            self._inputs.touch()


class ClearInputs(SmksAction):
    _inputs = flow.Parent()

    DEFAULT_MESSAGE = "Are you sure to clear all inputs ? You can remove only None and inputs that are duplicates"
    CLEAR_ALL = "Clear all"

    def get_buttons(self):
        return [self.CANCEL, self.CLEAR_ALL]

    def run(self, button):
        if button is self.CANCEL:
            return
        if button is self.CLEAR_ALL:
            self._inputs.clear()
            self._inputs.touch()


class Inputs(SmksMap, FolderMixin):
    _entity = flow.Parent(3)  # type: Entity
    _task = flow.Parent()  # type: ProductTask

    ICON = "input"

    add_external_file_as_input = flow.Child(AddExternalFileAsInputsAction)
    import_directory = flow.Child(ImportDirectory)
    clear_inputs = flow.Child(ClearInputs)
    clean_dirty_inputs = flow.Child(CleanDirtyInputs)

    _add_file_connect_action = flow.Child(AddFileConnectAction)
    _add_product_connect_action = flow.Child(AddProductConnectAction)
    _add_task_connect_action = flow.Child(AddTaskConnectAction)

    @classmethod
    def mapped_type(cls):
        return BaseInput

    def columns(self):
        return ["Input", "Path", "Date", "Version", "Last version", "Prod ready"]

    def _fill_row_cells(self, row, item):
        import os
        from smks_studio.utils.file import file_modification_date
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        import datetime
        project_path = self.root().project().path()
        asset_path = self._task.path()
        row["Input"] = item.summary()
        file = item.get_file()

        if file:
            path = item.get_file().path_dirname()
            date = file.last_modification.get()
        else:
            path = os.path.dirname(item.file_path())
            date = file_modification_date(item.path())

        if path:
            try:
                path_from_project = os.path.relpath(path, project_path)
            except ValueError:
                row["Path"] = path
            else:
                path_from_asset = os.path.relpath(path, asset_path)

                if len(path_from_asset) > len(path_from_project):
                    row["Path"] = path_from_project
                else:
                    row["Path"] = path_from_asset
        else:
            row["Path"] = "?"

        if date:
            row["Date"] = datetime.datetime.fromtimestamp(date).strftime('%Y/%m/%d %Hh%M')
        else:
            row["Date"] = "?"
        row["Version"] = item.version.get()
        product = None
        if isinstance(item, ProductRefInput):
            product = item.product.get()
        if isinstance(item, AssetActorInput):
            product = item.actor.get_actor()

        prod_ready_version = None
        last_version = None

        if product:
            prod_ready_version = product.file.prod_ready_version.get()
            last_version = product.file.prod_ready_version.get()
        row["Last version"] = last_version
        row["Prod ready"] = prod_ready_version

    def _fill_row_style(self, style, item, row):
        item._fill_ui(style)
        if not item.enabled.get():
            style['foreground-color'] = (80, 80, 80)
            style['Path_foreground-color'] = (80, 80, 80)

    def mapped_items(self, page_num=0, page_size=None):
        items = super(Inputs, self).mapped_items(page_num, page_size)
        for item in items:
            try:
                item.__priority
            except AttributeError:
                item.__priority = item.get_priority()
        return sorted(items, key=lambda x: x.__priority)

    def add(self, name, object_type=None):
        input = super(Inputs, self).add(name, object_type)
        input.priority.set(10 + len(self))
        return input

    def add_input_from_file(self, file, input_name='', priority=-1, copy=False):
        from smks_studio.utils.file import file_modification_date
        import shutil
        if isinstance(file, Versionable):
            path = file.path()
            input_type = VersionableRefInput
        else:
            path = file
            input_type = DiskInput

        if copy:
            input_type = VersionableInput

        if not input_name:
            basename = os.path.basename(path)
            input_name = basename.replace('-', '_').replace(' ', '_').replace('.', '_')
        else:
            basename = input_name + os.path.splitext(path)[1]

        if copy:
            try:
                os.makedirs(self.path())
            except:
                pass
            file = os.path.join(self.path(), basename)
            if not os.path.isfile(file) \
                    or file_modification_date(self.path()) - 50 < file_modification_date(path):
                shutil.copyfile(path, file)
            input_type = DiskInput

        try:
            input = self.add(input_name, input_type)
        except ValueError:
            self.change_type(input_name, input_type)
            input = self.get_mapped(input_name)
        input.file.set(file)
        if priority >= 0:
            input.priority.set(priority)
        return input

    def find_product(self, input_name, product):
        """
        find an input from a given product and the formatted input_name
        :param input_name: formatted input name, it is used to optimize the search, we may use an other function
        if only product parameter is available
        :param product: product to search among inputs
        :return: the corresponding product
        """
        for existing_name in self.mapped_names():
            if input_name in existing_name:
                existing_input = self.get_mapped(existing_name)
                if isinstance(existing_input, ProductRefInput):
                    existing_product = existing_input.product.get()
                    if existing_product and existing_product.oid() == product.oid():
                        return existing_input
        return None

    def add_input_from_work(self, work):
        input_name = os.path.basename(work.file.path_basename()).replace('-', '_').replace(' ', '_').split('.', 1)[0]
        return self.add_input_from_product(work, input_name)

    def add_input_from_product(self, product, input_name=None):
        """
        Create a ProductRefInput with the given product and add it to this map
        It create a input with a formatted name. If a similar input exists, it does not create
        a new input and returns directly the existing one
        :param BaseProduct product:
        :param str input_name: Name of the input
        :return: the created input or the existing input
        """
        if not input_name:
            input_name = os.path.basename(product.basename.get()).replace('-', '_').replace(' ', '_').split('.', 1)[0]

        existing_input = self.find_product(input_name, product)
        if existing_input:
            return existing_input

        n = 1
        input = None
        while 1:
            name = input_name if n == 1 else "%s%s" % (input_name, n)
            try:
                input = self.add(name, ProductRefInput)
            except (flow.MappedNameError, ValueError):
                input = self.get_mapped(input_name)
                if not input.product.get():
                    break
            else:
                break

            n += 1
        if input:
            input.product.set(product)
        return input

    def add_input_from_input(self, ipt):
        """
        Creates an exact copy of the given input
        :param ipt: input to copy
        :return: created input
        :rtype: type(ipt)
        """

        duplicated_input = self.add(ipt.name(), type(ipt))
        for relation in ipt._mng.relations():
            attribute = getattr(ipt, relation.name)
            if isinstance(attribute, flow.values.Value):
                duplicated_attribute = getattr(duplicated_input, relation.name)
                duplicated_attribute.set(attribute.get())

        return duplicated_input


class RenderInput(ProductRefInput):
    """
    Input that references the alembic product and it's corresponding render actor
    with a param to switch the actor type similar to AssetActorInput in Anim
    Used in ConfoRenderTask
    """
    ICON = "alembic"
    asset = SmksConnection(flow.Object).ui(editable=False)
    namespace = flow.Param().ui(editable=False)
    actor = flow.Param("", RenderActorChoice)  # type: RenderActorChoice

    def summary(self):
        if not self.asset.get():
            return "UNKNOWN"
        else:
            name = self.name()
            actor_type = self.actor.get()
            if actor_type:
                name = "{}:{}".format(name, actor_type)
            return name

    def path(self):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        if actor:
            return actor.file.path()
        return ""

    def _fill_ui(self, ui):
        ui["icon"] = self.ICON


class GpuRenderActorInput(BaseInput):
    """
    Similar to a RenderInput but they are contained in a GpuRenderInput
    """
    ICON = "alembic"
    asset = SmksConnection(flow.Object).ui(editable=False)
    namespace = flow.Param("").ui(editable=False)
    actor = flow.Param("", RenderActorChoice)

    def path(self):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        if actor:
            return actor.file.path()
        return ""

    def _fill_ui(self, ui):
        ui["icon"] = self.ICON


class SetRenderActors(SmksMap):
    """
    Map of Render actors in a SetRenderInput
    """
    _task = flow.Parent(3)
    ICON = "actor"

    def make_input(self, input_name, input_type):
        try:
            existing_input = self.get_mapped(input_name)
        except flow.MappedNameError:
            pass

        else:
            if existing_input:
                if type(existing_input is not input_type):
                    raise TypeError("{} is not of type {}".format(existing_input, input_type))
                else:
                    return existing_input

        n = 1
        while True:
            name = input_name if n == 1 else "{}{}".format(input_name, n)

            try:
                ipt = self.add(name, input_type)
            except (flow.MappedNameError, ValueError):
                ipt = self.get_mapped(input_name)
                if not ipt.product.get():
                    break
            else:
                break

            n += 1

        return ipt

    def columns(self):
        return ["Name", "Path", "Date"]

    def _fill_row_cells(self, row, item):
        from smks_studio.utils.file import file_modification_date
        import datetime
        name = item.name()
        try:
            actor_type = item.actor.get()
        except AttributeError:
            actor_type = None

        if actor_type:
            name = "{}:{}".format(name, actor_type)
        row["Name"] = name
        try:
            product = item.product.get()
        except AttributeError:
            product = None
        project_path = self.root().project().path()
        asset_path = self._task.path()
        if product:
            path = item.get_file().path_dirname()
            date = product.file.last_modification.get()
        else:
            path = os.path.dirname(item.file_path())
            date = file_modification_date(item.path())

        if path:
            try:
                path_from_project = os.path.relpath(path, project_path)
            except ValueError:
                row["Path"] = path
            else:
                path_from_asset = os.path.relpath(path, asset_path)

                if len(path_from_asset) > len(path_from_project):
                    row["Path"] = path_from_project
                else:
                    row["Path"] = path_from_asset
        else:
            row["Path"] = "?"

        if date:
            row["Date"] = datetime.datetime.fromtimestamp(date).strftime('%Y/%m/%d %Hh%M')
        else:
            row["Date"] = "?"


class GpuRenderActors(SetRenderActors):
    """
    Map of Render Actors in a GpuRenderInput
    """
    ICON = "actor"

    @classmethod
    def mapped_type(cls):
        return GpuRenderActorInput

    def add_render_actor(self, input_name, asset, namespace):
        ipt = self.make_input(input_name, GpuRenderActorInput)
        ipt.asset.set(asset)
        ipt.namespace.set(namespace)

        return ipt

    def make_input(self, input_name, input_type):
        try:
            existing_input = self.get_mapped(input_name)
        except flow.MappedNameError:
            pass

        else:
            if existing_input:
                if type(existing_input) is not input_type:
                    raise TypeError("{} is not of type {}".format(existing_input, input_type))
                else:
                    return existing_input

        n = 1
        while True:
            name = input_name if n == 1 else "{}{}".format(input_name, n)
            try:
                ipt = self.add(name, input_type)
            except (flow.MappedNameError, ValueError):
                ipt = self.get_mapped(input_name)
                if not ipt.product.get():
                    break
            else:
                break

            n += 1

        return ipt


class SetRenderActorInput(BaseInput):
    """
    Similar to a RenderInput but they are contained in a SetRenderInput
    """
    ICON = "Set"
    product = SmksConnection(flow.Object).ui(editable=False)
    asset = SmksConnection(flow.Object).ui(editable=False)
    namespace = flow.Param("").ui(editable=False)
    actors = flow.Child(SetRenderActors)

    def path(self):
        product = self.product.get()

        if not product:
            return ""
        return product.file.dirname.get()

    def summary(self):
        return self.name()

    @classmethod
    def enabled_casting_actor_types(cls):
        from smks_studio.flow.burrow.project.asset.shading import MayaProxyActor, MayaRenderActor
        return [MayaProxyActor, MayaRenderActor]

    def _fill_ui(self, ui):
        ui["icon"] = self.ICON


class GpuRenderInput(ProductRefInput):
    """
    Render Input for gpu alembics in ConfoRender Task
    """
    ICON = "gpu"
    namespace = flow.Param("")
    actors = flow.Child(GpuRenderActors)

    @staticmethod
    def enabled_casting_actor_types():
        from smks_studio.flow.burrow.project.asset.shading import MayaRenderActor, MayaProxyActor
        return [MayaProxyActor, MayaRenderActor]

    def summary(self):
        return self.name()

    def _fill_ui(self, ui):
        ui["icon"] = self.ICON

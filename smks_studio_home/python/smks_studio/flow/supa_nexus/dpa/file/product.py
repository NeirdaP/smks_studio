"""
This module contains the base class of "product" object.
A "Product" is an object which contains a file which should be automatically
generated based on some works or other products.
"""

import logging
import os

from kabaret import flow
from six import string_types as basestring

from smks_kabaret.flow import (
    SmksAction,
    SmksConnection,
    SmksMap,
    SmksObject,
    SmksRelative,
)
from smks_studio.flow.common.action.edit_action import ExploreEditAction, EditAction
from smks_studio.flow.common.file.file import Versionable, File
from smks_studio.flow.common.file.path import FolderMixin, FileMixin
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.jobs.local_job import (
    LocalJob,
    PythonLocalJob,
    SingleRunningJobs,
)

from smks_kabaret import flow as smks_flow

from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.versioning import MakeProdReadyValue

class Bank(flow.Map):
    @classmethod
    def mapped_type(cls):
        return ProductRef

    def columns(self):
        return ["Name", "File", "Type"]

    def _fill_row_cells(self, row, item):
        row.update(
            dict(Name=item.name(), File=item.filename(), Type=item.__class__.__name__)
        )


class ProductRef(flow.Object):
    product = flow.Connection(File)


class MakeProductJob(PythonLocalJob):
    _product = flow.Parent(2)

    do_publish = flow.BoolParam(False)
    make_prod_ready = flow.BoolParam(False)
    publish_message = flow.Param()

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._product.build(self, worker)

    def title(self):
        return "Make {} Job".format(self._product.type_name())


class MakeProductJobs(SingleRunningJobs):
    _product = flow.Parent()

    def mapped_type(cls):
        return LocalJob

    def add(self, name, object_type=None):
        if not object_type:
            try:
                object_type = self._product.get_make_product_job_type(
                    self._product.main_source.get()
                )
            except (NotImplementedError, AttributeError):
                object_type = MakeProductJob
        return super(MakeProductJobs, self).add(name, object_type)


class GenerateProductAction(SmksAction):
    ICON = "build"

    _product = flow.Parent()
    make_prod_ready = flow.BoolParam(False, MakeProdReadyValue)
    DEFAULT_MESSAGE = "Initialize:"
    OK, FORCE = "Initialize", "Override"

    def get_buttons(self):
        path = self._product.file.path()
        if os.path.isfile(path):
            self.set_warning_message(
                "The file %s already exists" % path, "Override it ?"
            )
            return [self.CANCEL, self.FORCE]
        self.message.set("Initialize {}".format(path))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        self._product.generate(
            force=True,
            do_publish=True,
            make_prod_ready=self.make_prod_ready.get()
        )

    def _fill_ui(self, ui):
        if ui.get("label") is None:
            path = self._product.file.path()
            if os.path.isfile(path):
                ui["label"] = "Re-Generate..."
            else:
                ui["label"] = "Generate..."
        super(GenerateProductAction, self)._fill_ui(ui)


class AvailableProductType(flow.values.ChoiceValue):
    _task = flow.Parent(3)

    def __init__(self, parent, name):
        super(AvailableProductType, self).__init__(parent, name)
        self.choices_dict = dict()

    def choices(self):
        if not self.choices_dict:
            self.choices_dict = dict(
                (type.type_name(), type)
                for type in self._task.available_product_types()
            )
            if self.choices_dict:
                default = self._task.get_default_product_type()
                if default:
                    self.set_default_value(default.type_name())

                    try:
                        self.set(default.type_name())
                    except ValueError as e:
                        print(e)
                else:
                    default = next(iter(self.choices_dict.keys()))
                    self.set_default_value(default)
                    if not self.get() or self.get() not in self.choices_dict:
                        self.set(default)
        return self.choices_dict.keys()

    def get_type(self):
        try:
            return self.choices_dict[self.get()]
        except KeyError:
            return self._task.get_default_product_type()


class CopyReadPath(SmksAction):
    _product = flow.Parent()

    def allow_context(self, context):
        try:
            from qtpy import QtWidgets
        except ImportError:
            return False
        return os.path.exists(self._product.file_path())

    def run(self, button):
        try:
            from qtpy import QtWidgets
        except ImportError:
            raise RuntimeError("Copy/Paste is not available without GUI")
        QtWidgets.QApplication.clipboard().setText(self._product.get_direct_read_path())


class RemoveProductAction(SmksAction):
    _task = flow.Parent(3)
    _products = flow.Parent(2)
    _product = flow.Parent()

    OK = "Remove !"
    DEFAULT_MESSAGE = "Remove this product from the list ? (It does not remove files)"

    def run(self, button):
        task = self._task
        products = self._products
        products.remove(self._product.name())
        products.touch()
        return self.get_result(goto=task.oid())


class ChangeProductTypeChoices(AvailableProductType):
    _task = flow.Parent(4)


class ChangeTypeAction(flow.Action):
    ICON = "disguise"
    types = flow.Param("", ChangeProductTypeChoices)
    _product = flow.Parent()
    _map = flow.Parent(2)

    def get_buttons(self):
        self.message.set("Choose a type to change the product to")
        return ["Change"]

    def run(self, button):
        self._map.change_type(self._product.name(), self.types.get_type())
        self._map.touch()


class OpenLastJobLogAction(SmksAction):

    _product = flow.Parent()

    def run(self, button):
        try:
            job_name = self._product.make_product_jobs.mapped_names()[-1]
        except IndexError:
            pass
        else:
            return self.get_result(
                next_action=self._product.make_product_jobs.get_mapped(job_name).open_log.oid()
            )


class BaseProduct(SmksObject, flow.InjectionProvider, FileMixin):
    # defines when this product should be handled in a build, a higher value makes it handled later
    INGEST_PRIORITY = 100
    TYPENAME = "Product"

    _products = flow.Parent()
    _task = flow.Parent(2)
    _asset = flow.Parent(4)  # type: EntityWithMontage

    basename = flow.Param("").ui(hidden=True).watched()
    main_source = SmksConnection(flow.Object)
    file = flow.Child(Versionable).injectable(inherit_default=False).ui(expanded=True)
    edit = SmksRelative(default_type=flow.Action).ui(hidden=True)  # Hidden for non-contextual menu
    generated_from_version = flow.Param("").ui(editable=False)
    generate_action = flow.Child(GenerateProductAction)
    publish = SmksRelative(default_type=flow.Action)
    with flow.group("File"):
        explore = smks_flow.SmksRelative(default_type=flow.Action)
        inject_file = smks_flow.SmksRelative(default_type=flow.Action)
        copy_read_path = flow.Child(CopyReadPath)

    with flow.group("Versioning"):
        make_last_version_prod_ready_action = smks_flow.SmksRelative(
            default_type=flow.Action).ui(label="Make last version prod ready")
        steal_work = smks_flow.SmksRelative(default_type=flow.Action)
        open_history = smks_flow.SmksRelative(default_type=flow.Action)
        trash_work = smks_flow.SmksRelative(default_type=flow.Action)

    with flow.group("More Actions"):
        remove_product = flow.Child(RemoveProductAction)
        change_type = flow.Child(ChangeTypeAction).ui(hidden=True)

    with flow.group("Pipe Stuff"):
        open_last_log = flow.Child(OpenLastJobLogAction)
        make_product_jobs = flow.Child(MakeProductJobs)

    def __init__(self, parent, name):
        super(BaseProduct, self).__init__(parent, name)
        if not self.basename.get():
            self.basename.set(self.name())
        try:
            if self.file._basename.get() != self.basename.get():
                self.file._basename.set(self.basename.get())
        except AttributeError:
            pass

    def _fill_ui(self, ui):
        if not self.ICON or self.ICON == "object":
            self.file._fill_ui(ui)

    def get_child_relative_oid(self, relation):
        if relation is BaseProduct.edit:
            try:
                edit_action = self.file.get_edit_action()
            except AttributeError:
                edit_action = None
            return edit_action.oid() if edit_action else None
        elif relation is BaseProduct.publish:
            return self.file.publish.oid()
        elif relation is BaseProduct.make_last_version_prod_ready_action:
            return self.file.make_last_version_prod_ready_action.oid()
        elif relation is BaseProduct.steal_work:
            return self.file.steal_work.oid()
        elif relation is BaseProduct.open_history:
            return self.file.open_history.oid()
        elif relation is BaseProduct.trash_work:
            return self.file.trash_work.oid()
        elif relation is BaseProduct.explore:
            return self.file.explore.oid()
        elif relation is BaseProduct.inject_file:
            try:
                return self.file.inject_file.oid()
            except AttributeError:
                return None

        return super(BaseProduct, self).get_child_relative_oid(relation)

    @classmethod
    def type_name(cls):
        from smks_studio.utils.python.string import titlelized

        return titlelized(cls.__name__)

    def get_environment_namespace(self):
        return self._task.get_environment_namespace()

    def path(self):
        return self._products.path()

    def get_direct_read_path(self, revision_path=False, in_repo=False, ensure_version=False, version=""):
        """
        return path to use when using the product for reading (usage only and no writing).
        It returns the "PROD_READY" version

        :param revision_path: return the actual physical path rather than a named alias
        :param in_repo: this parameter is actually relevant only for Reversion system which
        has a mirrored folder which is connected to the actual repo (it is faster to read from the
        actual repo)
        :param ensure_version: In current supa systems, read version is named "PROD_READY", if ensure_version
        is True, ensure to get "PROD_READY" version and if not exists it raise an error, otherwise it
        returns the last available version
        :rtype: str
        """
        return self.file.get_direct_read_path(revision_path, in_repo, version=version)

    def do_publish(
            self,
            message,
            make_prod_ready=False,
            trigger_on_prod_ready=True,
            trigger_makes_prod_ready=False):
        self.file.do_publish(
            message=message,
            make_prod_ready=make_prod_ready,
            trigger_on_prod_ready=trigger_on_prod_ready,
            trigger_makes_prod_ready=trigger_makes_prod_ready)

    def make_last_version_prod_ready(self):
        return self.file.make_last_version_prod_ready()

    def get_version_path(self, version, in_repo=True):
        return self.file.get_version_path(version, in_repo=in_repo)

    def get_version_entry(self, version):
        """
        return revision info
        :return: tuple (id: variant, timestamp: str, author: str, message: str, versions: list, path: str)
        """
        return self.file.get_version_entry(version)

    def get_prod_ready_versions(self):
        return self.file.get_prod_ready_versions()

    def file_path(self):
        return self.file.path()

    def _injection_provider(self, slot_name, default_type):
        """
        method used by kabaret to override a child type, override it to make a product specific to a DCC
        """
        logging.getLogger("kabaret.smks_studio.dev").debug(
            "WARNING: you should override this method"
        )
        return File

    def child_value_changed(self, child_value):
        if child_value is self.basename:
            self.file._basename.set(self.basename.get())

    def configure_product(self, job, **kwargs):
        for key, value in kwargs.items():
            try:
                getattr(job, key).set(value)
            except AttributeError:
                pass

        source = self.main_source.get()
        source_last_version = None
        if source:
            source_versions = source.file.get_versions()
            if source_versions:
                source_last_version = source_versions[0]
        self.generated_from_version.set(source_last_version)

    def get_make_product_job_type(self, for_source):
        raise NotImplementedError()

    def build(self, job, worker):
        """
        One of the main methods, it is used in the initialisation process/job to build the file.
        Use worker to notify the progression of your build
        :param LocalJob job: the Job object describing and running the initialisation process
        :param worker.WorkerSession worker: Kabaret session which host the job
        """
        try:
            os.makedirs(os.path.dirname(self.file.working_path()))
        except OSError:
            pass
        self.file.add_to_versioning()

    def _update_main_source(self):
        source = None
        source = self._task.default_work()
        if not source:
            sources = self._task.inputs.mapped_items()
            if sources:
                source = sources[0]
        else:
            source = source.file
        self.main_source.set(source)

        with open(self.file.working_path(), "w"):
            pass

    def pre_make_product(self):
        """
        Callback called before running product generation job
        """
        pass

    def run_make_product_job(self, force=False, **kwargs):
        if not self.main_source.get():
            self._update_main_source()

        job_type = self.get_make_product_job_type(self.main_source.get())
        job = self.make_product_jobs.create_job(force=force, job_type=job_type)
        self.configure_product(job, **kwargs)
        job.submit()
        self.make_product_jobs.touch()
        self.touch()
        return job

    def generate(self, force=False, **kwargs):
        self.pre_make_product()
        return self.run_make_product_job(force=force, **kwargs)

    def update_from_source(self, source, wait_timeout=0):
        """
        Update the product with the given source
        It is mainly called after validating a Work
        See :py:func:`smks_studio.flow.supa_nexus.dpa.file.work_file.BaseWork.on_validate`
        > session.cmds.Flow.call(referenced_oid, "update_from_source", [self], dict())

        :param source: can be a BaseProduct or work_file.BaseWork, it will be used as
        the main source of this product
        :param wait_timeout: if different to 0, wait for the job for the given time in seconds,
        if wait_timeout is negative, it will wait until the job end
        """
        from .input import ProductRefInput

        versions = None
        if not isinstance(source, basestring):
            if isinstance(source, ProductRefInput):
                source = source.product.get()
                versions = source.file.get_prod_ready_versions()
            if source is self:
                return
            source = source.file_path()
        message = "Update from %s" % os.path.basename(source)
        if versions:
            message = "Update from %s:[%s]" % (
                os.path.basename(source),
                ", ".join(versions),
            )
        job = self.generate(
            force=True, do_publish=True, publish_message=message, make_prod_ready=True
        )
        if wait_timeout != 0:
            job.wait(wait_timeout)

    def on_prod_ready(self, file, *args, **kwargs):
        import logging

        try:
            self._mng.cleanup_refs()
        except AttributeError:  # retro compatibility
            print("PRODUCT: CANNOT CLEANUP REF")
        else:
            file._mng.cleanup_refs()

        refs = file._mng.refs() + self._mng.refs()
        session = self.root().session()
        to_remove = []
        for oid in refs:
            print("PRODUCT: ON VALIDATE UPDATE REF", oid)
            try:
                parent_oid = session.cmds.Flow.get_parent_oid(oid)
            except:
                to_remove.append(oid)
            else:
                try:
                    session.cmds.Flow.call(
                        parent_oid, "update_from_source", [self], dict()
                    )
                except Exception as e:
                    import traceback

                    logging.getLogger("kabaret.smks_studio.burrow").debug(
                        traceback.format_exc()
                    )
                    print("Cannot update ", oid, e)
        try:
            self._task.on_prod_ready(self)
        except AttributeError as e:
            import traceback

            logging.getLogger("kabaret.smks_studio.burrow").debug(
                traceback.format_exc()
            )
            print("Cannot update ", self._task.name(), e)

    def pull_valid(
        self, pull_dependencies=False, progress_visitor=None, force_local=False
    ):
        return self.file.pull_valid(pull_dependencies, progress_visitor, force_local)

    def pull_to_local(self, pull_dependencies=False, progress_visitor=None):
        return self.file.pull_valid(pull_dependencies, progress_visitor)

    def _publish_from_job(self, worker, job, default_message=None):
        if job.do_publish.get():
            worker.message("Publish")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                main_source = self.main_source.get()
                message = default_message or "Initialize Product From {}:{}".format(
                    main_source, main_source.get_prod_ready_versions()
                )
            self.file.do_publish(message, job.make_prod_ready.get())
            self.touch()

    def summary(self):
        return self.file.summary()

    def get_task(self):
        return self._task

    def get_asset(self):
        return self._asset


class OpenProductAction(ActionMirror):
    _product = flow.Parent()

    def __init__(self, parent, name):
        super(OpenProductAction, self).__init__(parent, name)
        for relation in reversed(self._product.file._mng.relations()):
            attribute = getattr(self._product.file, relation.name)
            if isinstance(attribute, EditAction):
                self._mirrored = attribute
                break


class Product(BaseProduct):
    open = flow.Child(OpenProductAction)

    def __init__(self, parent, name):
        super(Product, self).__init__(parent, name)

    def pre_make_product(self):
        if not self.main_source.get():
            work = self._task.default_work()
            if work:
                self.main_source.set(work)

    def _injection_provider(self, slot_name, default_type):
        if default_type == Versionable:
            return File
        return super(Product, self)._injection_provider(slot_name, default_type)

    def get_entity(self):
        return self.get_task().get_entity()

    def _apply_hooks(self, when=None, **kwargs):
        """
        Apply custom hooks from common resources
        :param str when: the step when the hook should be executed, see WhenToExecuteChoice
        """
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice

        if not when:
            when = WhenToExecuteChoice.OPEN
        for hook in self.root().project().common_resources.hook_scripts.get_hooks(self, when):
            self.logger.debug("Applying Hook {}".format(hook.path()))
            try:
                hook.apply(
                    self, task=self.get_task(), asset=self.get_entity(), entity=self.get_entity(),
                    **kwargs
                )
            except Exception:
                import traceback
                self.logger.warning("Execution of Hook {} failed !".format(hook.name()))
                self.logger.debug(traceback.format_exc())

    def _apply_init_hooks(self, **kwargs):
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice
        self._apply_hooks(WhenToExecuteChoice.INIT, **kwargs)

    def _apply_open_hooks(self, **kwargs):
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice
        self._apply_hooks(WhenToExecuteChoice.OPEN, **kwargs)

    def _apply_save_hooks(self, **kwargs):
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice
        self._apply_hooks(WhenToExecuteChoice.SAVE, **kwargs)

    def _apply_publish_hooks(self, **kwargs):
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice
        self._apply_hooks(WhenToExecuteChoice.PUBLISH, **kwargs)


class ExploreProductAction(ExploreEditAction):
    _product = flow.Parent()

    def _get_edited_path(self, button):
        hero = self._product.folder.get_version_path(self.root().project().versioning_system().get_hero_version())
        if hero and os.path.isdir(hero) and os.listdir(hero):
            return hero
        return self._product.folder.path()


class FolderProduct(BaseProduct):
    ICON = "folder"
    open = flow.Child(ExploreProductAction)

    def __init__(self, parent, name):
        super(FolderProduct, self).__init__(parent, name)
        self.folder = self.file  # type: ReviewableFolder

    def _injection_provider(self, slot_name, default_type):
        """
        method used by kabaret to override a child type
        """
        if default_type == Versionable:
            return ReviewableFolder
        return super(FolderProduct, self)._injection_provider(slot_name, default_type)

    def on_prod_ready(self, file, *args, **kwargs):
        self.folder.update_products_list()
        super(FolderProduct, self).on_prod_ready(file)


class AvailableWork(flow.values.ChoiceValue):
    _task = flow.Parent(3)

    def choices(self):
        choices = self._task.works.mapped_names()
        return choices


class AddProductAction(SmksAction):
    _products = flow.Parent()
    _task = flow.Parent(2)
    _group = flow.Parent(4)

    main_source = flow.Param("", AvailableWork)
    type = flow.Param("", AvailableProductType)
    filename = flow.Param("")

    DEFAULT_MESSAGE = "Add new product:"
    OK = "Add"

    def __init__(self, parent, name):
        super(AddProductAction, self).__init__(parent, name)
        basename = self._task.get_default_product_name()
        self.filename.set_default_value(basename)
        self.filename.set(basename)

    def run(self, button):
        if button == self.CANCEL:
            return
        main_source = self._task.works.get_mapped(self.main_source.get())
        self._products.add(self.filename.get(), self.type.get_type(), main_source)
        self._products.touch()
        self._task.touch()


class ClearOutputs(SmksAction):
    _outputs = flow.Parent()

    DEFAULT_MESSAGE = "Are you sure to clear all outputs"
    OK = "Clear"

    def run(self, button):
        if button is self.CANCEL:
            return
        self._outputs.clear()
        self._outputs.touch()


class Products(SmksMap, FolderMixin):
    ICON = "output"

    _task = flow.Parent()
    _asset = flow.Parent(3)

    add_product_action = flow.Child(AddProductAction).ui(label="Add Product")
    clear_outputs = flow.Child(ClearOutputs)

    @classmethod
    def mapped_type(cls):
        return BaseProduct

    def columns(self):
        return ["Name", "Type", "Summary", "Date", "Generated from work", "Last version", "Prod ready"]

    def _fill_row_cells(self, row, item):
        from smks_studio.flow.common.file import versioning
        import datetime

        try:
            row["Name"] = os.path.relpath(item.file.path(), self.path())
        except:
            row["Name"] = os.path.relpath(item.path(), self.path())
        row["Type"] = item.type_name()
        row["Summary"] = item.summary()
        date = item.file.last_modification.get()
        if date:
            row["Date"] = datetime.datetime.fromtimestamp(date).strftime(
                "%Y/%m/%d %Hh%M"
            )
        else:
            row["Date"] = "?"
        row["Generated from work"] = item.generated_from_version.get()
        prod_ready_version_entry = item.file.get_history().get_prod_ready_version_history_entry()
        prod_ready_version = None
        if prod_ready_version_entry:
            versions = prod_ready_version_entry.versions.get()
            versions = [version for version in versions if version.startswith(versioning.VERSION_PREFIX)]
            if versions:
                prod_ready_version = versions[0]
        row["Prod ready"] = prod_ready_version
        versions = item.file.get_versions()

        last_version = None
        if versions:
            last_version = versions[0]

        row["Last version"] = last_version

    def path_basename(self):
        return "OUTPUTS"

    def new_entry_name(self):
        id = len(self)
        while self.has_mapped_name("P%04i" % id):
            id = id + 1
        return "P%04i" % id

    def add_product_from(self, input, object_type=None):
        product = self.add("", object_type)
        product.main_source.set(input)
        return product

    def get_product_mapped_name(self, basename, object_type=None):
        if not object_type:
            object_type = self._task.get_default_product_type()

        basename = self.get_product_basename(basename, object_type)
        mapped_name = basename.replace("-", "_")
        return mapped_name

    def get_product_basename(self, basename, object_type=None):
        if not object_type:
            object_type = self._task.get_default_product_type()
        basename = f"{basename}-{object_type.TYPENAME}_{self._task.TASK_SHORT_TYPE}"
        return basename

    def add(self, basename, object_type=None, main_source=None):
        if not basename:
            basename = self._task.get_default_product_name()
        if not object_type:
            object_type = self._task.get_default_product_type()

        current_files = [product.file for product in self.mapped_items()]

        basename = self.get_product_basename(basename, object_type)
        mapped_name = self.get_product_mapped_name(basename, object_type)

        if self.has_mapped_name(mapped_name):
            if object_type:
                self.change_type(mapped_name, object_type)
            return self.get_mapped(mapped_name)
        new_entry = super(Products, self).add(mapped_name, object_type)

        new_entry.basename.set(basename)
        basename, ext = os.path.splitext(basename)
        i = 1
        for file in current_files:
            if file.path() == new_entry.path():
                i = i + 1
                new_entry.basename.set("%s%02d%s" % (basename, i, ext))
        new_entry.file._basename.set(new_entry.basename.get())
        new_entry.main_source.set(main_source)
        return new_entry

    def direct_add_product(self, basename, object_type):
        """
        like add method but without name process or other shits
        """
        try:
            return self.get_mapped(basename.replace("-", "_"))
        except flow.MappedNameError:
            pass

        new_entry = super(Products, self).add(
            basename.replace("-", "_"), object_type
        )

        new_entry.basename.set(basename)
        new_entry.file._basename.set(new_entry.basename.get())
        return new_entry

    def _fill_row_style(self, style, item, row):
        from smks_studio.utils.color import WARNING_DARK_COLOR

        item._fill_ui(style)
        if not any(isinstance(item, product_type) for product_type in self._task.available_product_types()):
            style["background_color"] = WARNING_DARK_COLOR
            style["icon"] = ('icons.status', "WARN")

    def get_product_of_type(self, product_type, create=False, strict=False):
        for item in self.mapped_items():
            if strict:
                if type(item) is product_type:
                    return item
            else:
                if isinstance(item, product_type):
                    return item
        if create:
            return self.add("", product_type)
        return None



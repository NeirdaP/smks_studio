"""
Module which describe a task using DPA system (product/conso)
# TODO: move supa_nexus.dpa here
"""
import os
import shutil
import logging

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_kabaret import flow as smks_flow
from smks_studio.flow.supa_nexus.dpa.file.product import Products
from smks_studio.flow.supa_nexus.dpa.file.input import Inputs
from smks_studio.flow.supa_nexus.dpa.file.work_file import Works

from smks_studio.flow.common.file.path import FileMixin, FolderMixin
from smks_studio.flow.common.user import UserType, AssignedUser
from smks_studio.flow.common.task.status import SmksTaskStatusChoice
from . import Task
from smks_kabaret.flow import indexed_relation


class Reference(flow.ThumbnailInfo, FileMixin):

    basename = flow.Param("")

    def get_thumbnail_object(self):
        return self

    def is_resource(self):
        return False

    def get_resource(self):
        return None

    def is_image(self):
        return os.path.isfile(self.path())

    def is_sequence(self):
        return False

    def get_path(self):
        return self.path()

    def get_first_last_fps(self):
        return 0, 0, 0

    def path_basename(self):
        return self.basename.get()


class DiskReference(flow.ThumbnailInfo):

    image_path = flow.SessionParam("")

    def get_thumbnail_object(self):
        return self

    def is_resource(self):
        return False

    def get_resource(self):
        return None

    def is_image(self):
        from smks_studio.utils.file import is_image
        return os.path.isfile(self.image_path.get()) and is_image(self.image_path.get())

    def is_sequence(self):
        return False

    def get_path(self):
        return self.image_path.get()

    def get_first_last_fps(self):
        return 0, 0, 0


class AddReferenceAction(flow.Action):
    _references = flow.Parent()

    source = flow.Param('').ui(editor='path', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')
    update_prod_tracker = flow.BoolParam(False)

    CANCEL, OK = 'Cancel', 'Add'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a new reference in %r" % self._references.path())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        path = self.source.get()

        if not os.path.isfile(path):
            self.message.set("<font color='#F05656'>The file %r does not exist</font>" % path)
            return self.get_result(close=False)

        try:
            self._references.add_reference_from_file(path, self.update_prod_tracker.get())
        except flow.MappedNameError:
            self.message.set("The file already exists")
            return self.get_result(close=False)
        else:
            self.touch()

class SyncWithProdTracker(flow.Action):

    _references = flow.Parent()

    running = flow.BoolParam().ui(hidden=True)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._references.update_prod_tracker_references()


class References(flow.Map, FolderMixin):

    _task = flow.Parent()

    add_reference = flow.Child(AddReferenceAction)
    _sync_from_prod_tracker = flow.Child(SyncWithProdTracker).ui(label="Synchronize from Prod Tracker")
    _prod_tracker_refs = flow.Param({})

    def __init__(self, parent, name):
        super(References, self).__init__(parent, name)
        self._pt_references_cache = dict()

    @classmethod
    def mapped_type(cls):
        return flow.ThumbnailInfo

    def path_basename(self):
        return 'REFS'

    def _fill_row_cells(self, row, item):
        pass

    def rows(self):
        page_num = self.current_page_num()
        page_size = self.page_size()
        rows = []
        for item in self.mapped_items(page_num, page_size):
            if item.is_image():
                rows.append(self.row(item))
        return rows

    def update_prod_tracker_references(self):
        prod_id = self._task._prod_tracker_id.get()
        if not prod_id:
            return

        self._pt_references_cache = dict()
        try:
            prod_tracker = self.root().project().production_tracker_client()
        except Exception:
            return
        # TOO heavy
        # for preview in prod_tracker.get_previews(prod_id):
        #     key = 'K' + preview['id'].replace('-', '')
        #     self._pt_references_cache[key] = preview
        # self._prod_tracker_refs.set(self._pt_references_cache)

    def _refresh_cache(self):
        if not self._prod_tracker_refs.get():
            self.update_prod_tracker_references()
        else:
            self._pt_references_cache = self._prod_tracker_refs.get()

    def mapped_names(self, page_num=0, page_size=None):
        self._refresh_cache()
        return list(self._pt_references_cache.keys()) + super(References, self).mapped_names()

    def _configure_child(self, child):
        if isinstance(child, DiskReference):
            prod_tracker = self.root().project().production_tracker_client()
            try:
                preview = self._pt_references_cache[child.name()]
            except KeyError:
                pass
            # else:
            #     child.image_path.set(prod_tracker.download_preview(preview))

    def _get_mapped_item_type(self, mapped_name):
        if not self._pt_references_cache:
            self._refresh_cache()
        if mapped_name in self._pt_references_cache:
            return DiskReference
        return super(References, self)._get_mapped_item_type(mapped_name)

    def add_reference_from_file(self, path, update_prod_tracker=False):
        basename = os.path.basename(path)
        entry_name = basename.split('.', 1)[0].replace(' ', '_').replace('-', '_')

        reference = self.add(entry_name, Reference)
        reference.basename.set(basename)

        try:
            os.makedirs(os.path.dirname(reference.path()))
        except OSError:
            pass
        shutil.copyfile(path, reference.path())

        if update_prod_tracker:
            prod_tracker = self.root().project().production_tracker_client()
            task_id = self._task._prod_tracker_id.get()
            if task_id:
                prod_tracker.add_preview(task_id, reference.path())

    def clear(self):
        self._prod_tracker_refs.set({})
        super(References, self).clear()

    def clear_references(self, clear_in_prod_tracker=False):
        self.clear()
        if clear_in_prod_tracker:
            prod_tracker = self.root().project().production_tracker_client()
            task_id = self._task._prod_tracker_id.get()
            if task_id:
                prod_tracker.clear_previews(task_id)
                self.update_prod_tracker_references()

    def add_references_from_file(self, paths, overwrite_existing=False, update_prod_tracker=False, status=None):
        if update_prod_tracker:
            prod_tracker = self.root().project().production_tracker_client()
            task_id = self._task._prod_tracker_id.get()
            if task_id:
                sent = prod_tracker.add_previews(task_id, paths, status=status)
                self.update_prod_tracker_references()
                return sent

        for path in paths:
            basename = os.path.basename(path)
            entry_name = basename.split('.', 1)[0].replace(' ', '_').replace('-', '_')

            try:
                reference = self.add(entry_name, Reference)
            except ValueError:
                reference = self.get_mapped(entry_name)
                if not overwrite_existing:
                    continue
            reference.basename.set(basename)
            ref_path = reference.path()
            try:
                os.makedirs(os.path.dirname(ref_path))
            except OSError:
                pass
            shutil.copyfile(path, ref_path)
        return []


class ProductTask(Task):
    """
    Base class describing a task producing Products using Works intialised from Inputs
    """

    AVAILABLE_FILE_TYPES = set()
    AVAILABLE_PRODUCT_TYPES = set()

    TYPENAME = "Product Creation"

    _tasks = flow.Parent()
    _group = flow.Parent(2)
    _references = flow.Child(References).ui(inline_view=True, expanded=True)  # Maybe useless so we hide it for now

    status = indexed_relation(flow.Param("", SmksTaskStatusChoice).ui(hidden=True), 1)
    works = flow.Child(Works).ui(expanded=True)
    inputs = flow.Child(Inputs).ui(expanded=False)
    outputs = flow.Child(Products).ui(expanded=False)

    open_work = smks_flow.SmksRelative(default_type=flow.Action)

    def __init__(self, parent, name):
        super(ProductTask, self).__init__(parent, name)
        self.products = self.outputs
        if isinstance(self.status, SmksTaskStatusChoice):
            if self.status.is_task_connected():
                self.status.set_task_status_from_prod_tracker()

    @classmethod
    def register_work_file_class(cls, work_file_class):
        cls.AVAILABLE_FILE_TYPES.add(work_file_class)

    @classmethod
    def register_product_file_class(cls, product_file_class):
        cls.AVAILABLE_PRODUCT_TYPES.add(product_file_class)

    def get_environment_namespace(self):
        return self.TYPENAME

    def get_child_relative_oid(self, relation):
        if relation is ProductTask.open_work:
            relative = None
            try:
                if self.default_work():
                    relative = self.default_work().edit
                else:
                    pass
                    # Todo :Add work
            except AttributeError:
                pass
            return relative.oid() if relative else None
        return None

    def default_product(self):
        default_product_type = self.get_default_product_type()
        if not default_product_type:
            try:
                return self.outputs.mapped_items(1, 0)[0]
            except IndexError:
                return None
        for name in self.outputs.mapped_names():
            product = self.outputs.get_mapped(name)
            if isinstance(product, default_product_type):
                return product
        return None

    def default_images_product(self):
        from smks_studio.flow.supa_nexus.dpa.file.product import FolderProduct
        return self.get_product_of_type(FolderProduct)

    def default_work(self):
        default_work_type = self.get_default_work_type()
        if not default_work_type:
            try:
                return self.works.mapped_items(1, 0)[0]
            except IndexError:
                return None
        for name in self.works.mapped_names():
            work = self.works.get_mapped(name)
            if isinstance(work, default_work_type):
                return work
        return None

    def get_work_of_type(self, work_type, create=False, strict=False):
        for work in self.works.mapped_names():
            work = self.works.get_mapped(work)
            if not strict and isinstance(work, work_type):
                return work
            elif type(work) is work_type:
                return work
        if create:
            return self.works.add('', work_type)
        return None

    def get_product_of_type(self, product_type, create=False, strict=False):
        for product in self.outputs.mapped_names():
            product = self.outputs.get_mapped(product)
            if not strict and isinstance(product, product_type):
                return product
            elif type(product) is product_type:
                return product
        if create:
            return self.outputs.add('', product_type)
        return None

    def available_product_types(self):
        return self.AVAILABLE_PRODUCT_TYPES

    def get_default_product_type(self):
        return None

    def available_work_types(self):
        return self.AVAILABLE_FILE_TYPES

    def get_default_work_type(self, for_basename=''):
        return None

    def get_default_work(self, create=False):
        type = self.get_default_work_type()
        if type is not None:
            for work in self.works.mapped_items():
                if isinstance(work, type):
                    return work
            if create:
                return self.add_work_file('', type)
        try:
            return next(self.works.mapped_items())
        except:
            if create:
                return self.add_work_file('', None)

    def get_default_work_name(self):
        try:
            return "%s-%s" % (self._group.files_prefix(), self.name())
        except AttributeError:
            return "%s-%s" % (self._group.name(), self.name())

    def get_default_product_name(self):
        try:
            return self._group.files_prefix()
        except AttributeError:
            return self._group.name()

    def get_thumbnail_path(self):
        names = self._references.mapped_names()
        if not len(names):
            return ""
        return self._references.get_mapped(names[0]).get_path()

    def get_inputs(self):
        return self.inputs.mapped_items()

    def add_work_file(self, name, type):
        return self.works.add(name, type)

    def get_outputs(self):
        return self.outputs.mapped_items()

    def on_validate(self, product):
        """
        Callback called when a product or a work has been validated
        """
        pass

    def ensure_product_from_work(self, work, product_type, wait_timeout=0, force_source=False):
        """
        Ensure that the first product of the given task is created and generate it (and publish valid).
        :param work: Origin work use as main source
        :param product_type: Type of the product
        :param wait_timeout: if different to 0, wait for the job for the given time in seconds,
        if wait_timeout is negative, it will wait until the job end
        :param force_source:
        :return: None or a Job if it's generate a new product
        """
        if not work:
            work = self.default_work()
        new_product = self.products.get_product_of_type(product_type, create=True)

        if not new_product.main_source.get():
            new_product.main_source.set(work)
        elif new_product.main_source.get() != work and force_source:
            new_product.main_source.set(work)

        if new_product.main_source.get():
            job = new_product.generate(force=True, do_publish=True, do_validate=True)
            if wait:
                job.wait()

    def get_prod_tracker_task(self):
        """
        Override this by returning the prod tracker dict you want to associate with this task
        Returning an empty dict will make the task disconnected from prod tracker
        :return: prod tracker's task dict
        :rtype: dict
        """

        return dict()

    @classmethod
    def conform_name_for_prod_tracker(cls, smks_task_name, prod_tracker_task_name):
        """
        Function that will be given to some functions of prod tracker client
        This allows us some flexibility when looking for existing tasks in prod tracker
        For example we can ignore the case, or remove undersocres etc...
        So that a task named 'Confo_Anim' in smks_studio, but named 'confo anim' in prod tracker,
        will still be connected to prod tracker.
        :param str smks_task_name: smks task name
        :param str prod_tracker_task_name: prod tracker task name
        :return: True if the two names should be connected, else False
        :rtype: bool
        """
        return smks_task_name.lower().replace("_", " ") == prod_tracker_task_name.lower().replace("_", " ")

    def get_prod_tracker_id(self):
        return self._prod_tracker_id.get()

    def set_prod_tracker_id(self, prod_tracker_id):
        self._prod_tracker_id.set(prod_tracker_id)





    def get_prod_tracker_task(self):
        """
        Override this by returning the prod tracker dict you want to associate with this task
        Returning an empty dict will make the task disconnected from prod tracker
        :return: prod tracker's task dict
        :rtype: dict
        """

        return dict()

    @classmethod
    def conform_name_for_prod_tracker(cls, smks_task_name, prod_tracker_task_name):
        """
        Function that will be given to some functions of prod tracker client
        This allows us some flexibility when looking for existing tasks in prod tracker
        For example we can ignore the case, or remove undersocres etc...
        So that a task named 'Confo_Anim' in smks_studio, but named 'confo anim' in prod tracker,
        will still be connected to prod tracker.
        :param str smks_task_name: smks task name
        :param str prod_tracker_task_name: prod tracker task name
        :return: True if the two names should be connected, else False
        :rtype: bool
        """
        return smks_task_name.lower().replace("_", " ") == prod_tracker_task_name.lower().replace("_", " ")

    def get_prod_tracker_id(self):
        return self._prod_tracker_id.get()

    def set_prod_tracker_id(self, prod_tracker_id):
        self._prod_tracker_id.set(prod_tracker_id)





    def get_prod_tracker_task(self):
        """
        Override this by returning the prod tracker dict you want to associate with this task
        Returning an empty dict will make the task disconnected from prod tracker
        :return: prod tracker's task dict
        :rtype: dict
        """

        return dict()

    @classmethod
    def conform_task_name_for_prod_tracker(cls, smks_task_name, prod_tracker_task_name):
        """
        Function that will be given to some functions of prod tracker client
        This allows us some flexibility when looking for existing tasks in prod tracker
        For example we can ignore the case, or remove undersocres etc...
        So that a task named 'Confo_Anim' in smks_studio, but named 'confo anim' in prod tracker,
        will still be connected to prod tracker.
        :param str smks_task_name: smks task name
        :param str prod_tracker_task_name: prod tracker task name
        :return: True if the two names should be connected, else False
        :rtype: bool
        """
        return smks_task_name.lower().replace("_", " ") == prod_tracker_task_name.lower().replace("_", " ")

    def get_prod_tracker_id(self):
        return self._prod_tracker_id.get()

    def set_prod_tracker_id(self, prod_tracker_id):
        self._prod_tracker_id.set(prod_tracker_id)






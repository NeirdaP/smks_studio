from kabaret import flow

from smks_kabaret.flow import SmksMap
from smks_kabaret.utils import find_attr_in_parents
from smks_kabaret.utils import copy_child
from smks_kabaret.values.choices import SmksMultiChoice
from smks_kabaret.flow import SmksObject, SmksAction

from smks_studio.flow.common.file.path import FolderMixin

from . import Task


class TaskTypes(flow.values.ChoiceValue):

    _add_action = flow.Parent()

    def __init__(self, parent, name):
        super(TaskTypes, self).__init__(parent, name)
        self.types = {}

    def choices(self):
        if not self.types:
            self.types = self._add_action.get_tasks().available_task_types()
            choices = self.types.keys()
            try:
                self.set(next(iter(choices)))
            except StopIteration:
                pass
        return list(self.types.keys())

    def get_task_type(self):
        return self.types[self.get()]


class AddTask(flow.Action):

    _tasks = flow.Parent()

    CANCEL, OK, OK_N_CONTINUE = "Cancel", "Add and Open It", "Add and Keep Going"

    task_type = flow.Param("", TaskTypes)
    task_name = flow.Param("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a task (separate with spaces to add several tasks):")
        return [self.CANCEL, self.OK, self.OK_N_CONTINUE]

    def get_tasks(self):
        return self._tasks

    def run(self, button):
        if button is self.CANCEL:
            return
        tasks = self.get_tasks()
        task_names = self.task_name.get()
        if task_names:
            task_names = task_names.replace(';', ' ').replace('\n', ' ').split(' ')
        else:
            task_names = [self.task_type.get()]

        for task_name in task_names:
            if tasks.has_mapped_name(task_name):
                self.message.set("<font color='orange'>%r already exists</font>" % task_name)
                return self.get_result(close=False)
            else:
                task = tasks.add(task_name, self.task_type.get_task_type())
            tasks.touch()

        if button is self.OK:
            return self.get_result(close=True, goto=task.oid())
        else:
            return self.get_result(close=False)


class ToggleShowDoneAction(flow.Action):

    _tasks = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._tasks._show_done = not self._tasks._show_done
        self._tasks.touch()

    def _fill_ui(self, ui):
        ui['label'] = "Show Done" if not self._tasks._show_done else "Hide Done"
        ui['icon'] = "show" if not self._tasks._show_done else "hide"


class ToggleShowOmitAction(flow.Action):

    _tasks = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._tasks._show_omit = not self._tasks._show_omit
        self._tasks.touch()

    def _fill_ui(self, ui):
        ui['label'] = "Show Omit" if not self._tasks._show_omit else "Hide Omit"
        ui['icon'] = "show" if not self._tasks._show_omit else "hide"


class ToggleShowAssignedAction(flow.Action):

    _tasks = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._tasks._show_assigned = not self._tasks._show_assigned
        self._tasks.touch()

    def _fill_ui(self, ui):
        ui['label'] = "Show Assigned" if not self._tasks._show_assigned else "Hide Assigned"
        ui['icon'] = "show" if not self._tasks._show_assigned else "hide"


class AssetsChoices(SmksMultiChoice):

    _assets = flow.Parent(2)

    def unfiltered_choices(self):
        return self._assets.mapped_names()


class CopyAssetsAction(SmksAction):
    _assets = flow.Parent()

    destination_folder = flow.Param(r"\\192.168.1.203\ftpubisoftanima\anima\From_Supa\RRSpecial") \
        .ui(editor="path", mode="d")
    assets = flow.Param([], AssetsChoices)

    DEFAULT_MESSAGE = "Copy Valid files to destination folder:"
    OK = 'Copy'

    def process(self):
        import shutil
        import logging
        import os

        max = len(self.assets.get()*10)
        logger = logging.getLogger("kabaret.smks_studio")
        dst_folder = self.destination_folder.get()
        src_path = self.root().project().path()

        for i, asset_name in enumerate(self.assets.get()):
            logger.info("Asset copy %s %d/%d \nprogress:%s"
                        % (asset_name, i + 1, max, 1000 * i / max))
            asset = self._assets.get_mapped(asset_name)
            to_copy = []
            for root, folders, files in os.walk(asset.path()):
                for file in files:
                    if ".VALID." in file and not file.endswith('spp'):  # do not copy substance files
                        to_copy.append(os.path.join(root, file))
                        work_file = os.path.join(os.path.dirname(root), file.replace(".VALID", ""))
                        if os.path.isfile(work_file):
                            to_copy.append(work_file)

            if to_copy:
                copy_progress_coef = 10.0/len(to_copy)
                for j, src in enumerate(to_copy):
                    dst = os.path.join(dst_folder, os.path.relpath(src, src_path))
                    logger.info("File Copy %s -> %s \nprogress:%s"
                                % (src, dst, 100 * (i * 10 + j * copy_progress_coef) / max))
                    try:
                        os.makedirs(os.path.dirname(dst))
                    except OSError:
                        pass
                    shutil.copyfile(src, dst)
        logging.getLogger("kabaret.smks_studio").info("Asset Ingesting\nprogress:100")

    def run(self, button):
        import threading
        threading.Thread(target=self.process).start()


class Tasks(SmksMap, FolderMixin):

    _parent = flow.Parent()
    _tasks_group = flow.Parent(2)

    add_task = flow.Child(AddTask)

    with flow.group("filter"):
        toggle_show_done = flow.Child(ToggleShowDoneAction)
        toggle_show_assigned = flow.Child(ToggleShowAssignedAction)
        toggle_show_omit = flow.Child(ToggleShowOmitAction)

    with flow.group("Files"):
        copy_asset_to = flow.Child(CopyAssetsAction)

    def __init__(self, parent, name):
        super(Tasks, self).__init__(parent, name)
        self._show_done = False
        self._show_assigned = False
        self._show_omit = False

    @classmethod
    def mapped_type(cls):
        return Task

    def get_task_of_type(self, type, create=False):
        for name in self.mapped_names():
            item = self.get_mapped(name)
            if isinstance(item, type):
                return item
        if create:
            return self.add(type.TYPENAME, type)
        return None

    def path_basename(self):
        return super(Tasks, self).path_basename().upper()

    def _get_mapped_item_type(self, mapped_name):
        '''
        Returns the type of the given mapped item.
        NB: The GUI assumes that the returned type is a subclass
        of mapped_type().

        '''
        object_qualified_type_name = self._mapped_types.get_key(mapped_name)
        try:
            object_type = self._mng.qualified_type_name_to_type(
                object_qualified_type_name
            )
        except ImportError:
            try:
                mapped_type = self._tasks_group.default_tasks_type()
            except AttributeError:
                mapped_type = self.mapped_type()
            object_type = mapped_type
        return object_type

    def rows(self, filter=''):
        from smks_studio.flow.common.task import STATUS_DONE, STATUS_CANCELLED
        page_num = self.current_page_num()
        page_size = self.page_size()
        filter = filter.lower()
        for name in self.mapped_names(page_num, page_size):
            if filter and filter not in name.lower():
                continue
            item = self.get_mapped(name)
            if not self._show_done and item.status.get() == STATUS_DONE:
                continue
            if not self._show_omit and item.status.get() == STATUS_CANCELLED:
                continue
            yield self.row(item)

    def columns(self):
        columns = ['Title', 'Type', 'Status']
        if self._show_assigned:
            columns.append("Assigned")
        return columns

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.title(),
            Type=task.TYPENAME,
            Status=task.status.get(),
        ))
        if self._show_assigned:
            row["Assigned"] = task.assigned.summary()

    def _fill_row_style(self, style, task, row):
        style['icon'] = task.get_icon_ref()

    def available_task_types(self):
        parent = self._mng.parent
        while parent:
            try:
                return parent.available_task_types()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent

    def default_tasks_type(self):
        return next(iter(self.available_task_types().values()))

    def available_user_names(self):
        raise NotImplementedError()

    def get_user(self, name):
        raise NotImplementedError()

    def get_settings(self):
        get_settings = find_attr_in_parents(self, "get_settings")
        if get_settings:
            return get_settings()
        return dict()


class TasksGroupTask(Task):

    TYPENAME = "Group"

    tasks = flow.Child(Tasks).ui(expanded=True,
                                 columns_width=(20, 20, 10, 20),
                                 default_height=400, auto_fit=False)

    def get_tasks(self):
        return self.tasks

    def get_task(self, task_name):
        """
        :rtype: Task
        """
        return self.tasks.get_mapped(task_name)

    def get_task_of_type(self, type, create=False):
        """
        :rtype: Task
        """
        return self.tasks.get_task_of_type(type, create=create)

    def add_task(self, task_name, task_type=None):
        """
        :rtype: Task
        """
        return self.tasks.add(task_name, task_type)

    def available_task_types(self):
        from .product_task import ProductTask

        return {
            ProductTask.TYPENAME: ProductTask,
            TasksGroupTask.TYPENAME: TasksGroupTask,
        }

    def get_task_duration(self):
        _max = 0
        for task in self.tasks.mapped_items():
            _max = max(_max, task.start.get() + task.get_duration())
        return _max

    def update_from_prod_tracker(self):
        from smks_studio.flow.common.prod_trackers import InvalidIDError
        from .product_task import ProductTask

        super(TasksGroupTask, self).update_from_prod_tracker()
        task_id = self._prod_tracker_id.get()
        if not task_id:
            return

        prod_tracker = self.root().project().production_tracker_client()
        try:
            tasks = prod_tracker.get_shot_tasks(task_id)
        except InvalidIDError:
            tasks = prod_tracker.get_asset_tasks(task_id)

        for task in tasks:
            task_name = task['type']['name']
            if not self.tasks.has_mapped_name(task_name):
                task_object = self.tasks.add(task_name, ProductTask)
            else:
                task_object = self.tasks.get_mapped(task_name)
            task_object._prod_tracker_id.set(task['id'])
            self.tasks.set_mapped_score(task_name, task['type']['priority'])

            task_object.update_from_prod_tracker()

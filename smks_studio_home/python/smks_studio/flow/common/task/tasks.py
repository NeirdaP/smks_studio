import logging
import os
import csv
import contextlib

from kabaret import flow

from smks_kabaret.flow import SmksMap
from smks_kabaret.utils import find_attr_in_parents
from smks_kabaret.values.choices import SmksMultiChoice
from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.task import STATUS_DONE, STATUS_CANCELLED
from smks_studio.flow.burrow.project.admin import SendToProdTrackerValue
from . import Task


class TaskTypes(flow.values.ChoiceValue):

    _tasks = flow.Parent(2)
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

    def _fill_ui(self, ui):
        from smks_studio.utils.python.string import titlelized

        super(TaskTypes, self)._fill_ui(ui)
        label = self._add_action.get_label()
        if label.endswith('s'):
            label = label[:-1]
        ui['label'] = titlelized(label) + ' Type'


class TaskName(flow.values.Value):

    _add_action = flow.Parent()

    def _fill_ui(self, ui):
        from smks_studio.utils.python.string import titlelized

        super(TaskName, self)._fill_ui(ui)
        label = self._add_action.get_label()
        if label.endswith('s'):
            label = label[:-1]
        ui['label'] = titlelized(label) + ' Name'


class AddTask(SmksAction):
    ICON = 'add'
    _tasks = flow.Parent()
    DEFAULT_MESSAGE = "Add a task (separate with spaces to add several tasks)"
    CANCEL, OK, OK_N_CONTINUE = "Cancel", "Add", "Add and Keep Going"

    task_type = flow.Param("", TaskTypes)  # type: TaskTypes
    task_name = flow.Param("", TaskName).ui(hidden=True)
    connect_to_prod_tracker = flow.Param(True, SendToProdTrackerValue).ui(
        hidden=True,
        tooltip="Ensure task exists "
                "in production tracker, "
                "and links it to the "
                "corresponding task in kabaret")

    def needs_dialog(self):
        return True

    def get_label(self):
        return "task"

    def get_tasks(self):
        """
        :rtype: Tasks
        """
        return self._tasks

    def _add_task(self, connect_to_prod_tracker=False):
        tasks = self.get_tasks()
        task_name = self.task_name.get()

        if not task_name:
            task_name = self.task_type.get()

        if tasks.has_mapped_name(self.task_name.get()):
            self.set_warning_message("%r already exists" % task_name)
            return None

        task = tasks.add(task_name, self.task_type.get_task_type())
        task.init_folders()
        tasks.touch()
        if connect_to_prod_tracker:
            self._connect_task_to_prod_tracker(task)
        return task

    def _connect_task_to_prod_tracker(self, task):
        try:
            task.connect_to_prod_tracker()
        except (AttributeError, NotImplementedError):
            self.logger.debug("Cannot connect to prod tracker, the method is not available")

    def run(self, button):

        if button is self.CANCEL:
            return

        project = self.root().project()
        connect_prod_tracker = project.admin.production_tracker.is_enabled() \
                               and self.connect_to_prod_tracker.get()

        task = self._add_task(connect_prod_tracker)
        task.ensure_path_exists()
        task.ensure_expected_folders_exist()
        if task and button is self.OK:
            return self.get_result(close=True)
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

class UpdateDeliveryInformation(flow.Action):

    _copy_assets_action = flow.Parent()  # Is it good ?
    _lock = False

    def __init__(self, parent, name):
        super(UpdateDeliveryInformation, self).__init__(parent, name)
        self._info = ''

    def needs_dialog(self):
        _lock = False
        return False

    def get_related_shot_from_sequences(self, map_list, sequences_name):
        """
        :param map_list:
        :param (str) sequences_name:
        :param set() related_shot_list:
        :return: Return the list name of the related
        """
        related_shots = set()
        filter = str(sequences_name).lower()
        related_shots.update(name for name in map_list if (filter in name.lower() and 'sh' in name.lower()))
        return related_shots

    def summary(self):
        """
        :return: (str) Label string that will be added to the right of the button
                    It will display asset that are selected or display the number of shots/sequences selected
                    if the map is related to the shot
        """
        if not self._lock:
            package = self._copy_assets_action.to_package.get()
            if self._copy_assets_action.is_asset_delivery():
                asset_number = len(package)
                self._info = '<b>%s</b> Asset' % asset_number
                self._info += 's' if asset_number > 1 else ''
                self._info += ' selected'
            else:
                shot_list = set()
                sequence_list = set()
                for item in package:
                    if not '_Sh' in item and 'SEQ' in item:
                        all_shots = self._copy_assets_action.to_package.unfiltered_choices()
                        # add the related shot of the sequence selected
                        shot_list.update(self.get_related_shot_from_sequences(all_shots, item))
                        # from "ACT01_SEQ0020" take just "seq0020"
                        sequence_list.add(str(item).lower().split('_')[1])
                    else:
                        # from "Act01_Seq0020_Sh0010" take just "seq0020"
                        sequence_list.add(str(item).lower().split('_')[1])
                        shot_list.add(item)

                shot_number = len(shot_list)
                sequence_number = len(set(sequence_list))
                self._info = "<b>%s</b> Shot" % shot_number
                self._info += 's' if shot_number > 1 else ''
                self._info += " in <b>%s</b> Sequence" % sequence_number
                self._info += 's' if sequence_number > 1 else ''
            self._lock = True
        return self._info

    def run(self, button):
        self._lock = False
        self.touch()


class Tasks(SmksMap, FolderMixin):
    ICON = "clipboard"
    _parent = flow.Parent()
    _tasks_group = flow.Parent()

    add_task = flow.Child(AddTask)

    TASK_COLORS = {}
    with flow.group("filter"):
        toggle_show_done = flow.Child(ToggleShowDoneAction)
        toggle_show_omit = flow.Child(ToggleShowOmitAction)

    def __init__(self, parent, name):
        super(Tasks, self).__init__(parent, name)
        self._show_done = True
        self._show_assigned = False
        self._show_omit = True

    @classmethod
    def mapped_type(cls):
        return Task

    def get_task_of_type(self, task_type, create=False, strict=False):
        """
        Get the first task of the map that match with the given task_type
        :param type task_type:
        :param bool create: create a task of this type if not exists
        :param bool strict: if True, find exactly this type and not a subclass
        :rtype: smks_studio.flow.common.task.product_task.ProductTask
        """
        for name in self.mapped_names():
            item = self.get_mapped(name)
            if not strict and isinstance(item, task_type):
                return item
            elif type(item) is task_type:
                return item
        if create:
            if self.has_mapped_name(task_type.TYPENAME):
                self.change_type(task_type.TYPENAME, task_type)
                return self.get_mapped(task_type.TYPENAME)
            return self.add(task_type.TYPENAME, task_type)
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

    def _filter_item(self, item_name, filters, extra_filters):
        item = super(Tasks, self)._filter_item(item_name, filters, extra_filters)
        if item:
            status = item.status.get()
            if not self._show_done and status == STATUS_DONE:
                return None
            if not self._show_omit and status == STATUS_CANCELLED:
                return None
        return item

    def columns(self):
        columns = ["Title", "Type"]
        if self._show_assigned:
            columns.append("Assigned")
        return columns

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.name(),
            Type=task.TYPENAME,
            Status=task.status.get(),
        ))
        if self._show_assigned:
            row["Assigned"] = task.assigned.summary()

    def _fill_row_style(self, style, task, row):
        style["color"] = self.TASK_COLORS.get(task.TYPENAME)
        style["icon"] = task.get_icon_ref()

    def available_task_types(self):
        parent = self._mng.parent
        while parent:
            try:
                return parent.available_task_types()
            except (AttributeError, NotImplementedError) as err:
                print(err)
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

    def mapped_items(self, page_num=0, page_size=None):
        items = super(Tasks, self).mapped_items(page_num, page_size)
        try:
            self._parent.get_task_order
        except AttributeError as e:
            logging.getLogger('kabaret.smks_studio.burrow').debug(str(e))
        else:
            for item in items:
                order = self._parent.get_task_order(item)
                self.set_mapped_score(item.name(), order)
        return items

    def reset_task_order(self):
        items = super(Tasks, self).mapped_items()
        try:
            self._parent.get_task_order
        except AttributeError as e:
            logging.getLogger('kabaret.smks_studio.burrow').debug(str(e))
            for item in items:
                self.set_mapped_score(item.name(), 0)
        else:
            for item in items:
                order = self._parent.get_task_order(item)
                self.set_mapped_score(item.name(), order)

    def object_from_path(self, path):
        from kabaret import flow

        self_path = os.path.realpath(self.path())

        if self_path in path:
            if self_path == path:
                return self
            else:
                task_name = path[len(self_path):]
                if task_name.startswith(os.sep):
                    task_name = task_name[1:]
                task_name = task_name.split(os.sep, 1)[0]

                try:
                    child = self.get_mapped(task_name)
                    result = child.object_from_path(path)
                except (AttributeError, TypeError, flow.MappedNameError):
                    pass
                else:
                    if result:
                        return result
        return None

    def add(self, name, object_type=None):
        """
        :rtype: Task
        """
        item = super(Tasks, self).add(name, object_type)
        try:
            self.set_mapped_score(name, self._parent.get_task_order(item))
            logging.getLogger('kabaret.smks_studio.burrow').debug("Added {} = {}".format(
                name, self._parent.get_task_order(item)
            ))
        except AttributeError as e:
            logging.getLogger('kabaret.smks_studio.burrow').debug(str(e))
        return item

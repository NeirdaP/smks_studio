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
        label = self._tasks.name()
        if label.endswith('s'):
            label = label[:-1]
        ui['label'] = titlelized(label) + ' Type'


class TaskName(flow.values.Value):

    _tasks = flow.Parent(2)

    def _fill_ui(self, ui):
        from smks_studio.utils.python.string import titlelized

        super(TaskName, self)._fill_ui(ui)
        label = self._tasks.name()
        if label.endswith('s'):
            label = label[:-1]
        ui['label'] = titlelized(label) + ' Name'


class AddTask(SmksAction):
    ICON = 'add'
    _tasks = flow.Parent()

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

    def get_buttons(self):
        self.message.set("Add a task (separate with spaces to add several tasks):")
        return [self.CANCEL, self.OK, self.OK_N_CONTINUE]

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

class CopyAssetsAction(SmksAction):

    REPORT_STYLE = """
        h1, h5, th { text-align: center; }
        table { margin: auto; font-family: Segoe UI; border: thin ridge grey; }
        th { background: #0046c3; color: #fff; max-width: 400px; padding: 5px 10px; }
        td { vertical-align: top; font-size: 11px; padding: 5px 20px; color: #000; }
        tr { background: #b8d1f3; }
        tr:nth-child(even) { background: #dae5f4; }
        tr:nth-child(odd) { background: #b8d1f3; }
        """

    _assets = flow.Parent()

    # TODO: Appeler Steeve
    #_jobs = flow.Map()

    destination_folder = flow.Param(r"\\192.168.1.203\ftpubisoftanima\anima\From_Supa\RRSpecial") \
        .ui(editor="path", mode="d")
    package_name = flow.Param("SmksDelivery")
    to_package = flow.Param([], AssetsChoices)

    update_information = flow.Child(UpdateDeliveryInformation)


    DEFAULT_MESSAGE = "Copy Valid files to destination folder:"
    OK = 'Copy'

    def __init__(self, parent, name):
        super(CopyAssetsAction, self).__init__(parent, name)
        self.package_csv = None
        self.package_html = None
        self.csv_writer = None

    def init_report(self, dst_folder, package_name):
        self.package_csv = open(os.path.join(dst_folder, package_name) + '.csv', 'w')
        self.package_html = open(os.path.join(dst_folder, package_name) + '.html', 'w')
        self.csv_writer = csv.writer(self.package_csv, quotechar='|', quoting=csv.QUOTE_MINIMAL)

        self.package_html.write("""<style>%s</style>""" % self.REPORT_STYLE)

    def is_asset_delivery(self):
        """
        Override this function if you want to make a shot delivery
        :return: True if the delivery is an asset delivery
        """
        return True


    def add_report_row(self, row):
        # write report
        line = []
        for elem in row:
            if isinstance(elem, list):
                line.append(' - '.join(elem))
            else:
                line.append(str(elem))

        self.csv_writer.writerow(line)

        self.package_html.write("<tr>")
        for element in row:
            if isinstance(element, list):
                self.package_html.write("<td><table>%s</table></td>" % ''.join(
                    '<tr><td>%s</td></tr>' % file for file in element
                ))
            else:
                self.package_html.write("<td>%s</td>" % element)
                self.package_html.write("</tr>")


    @contextlib.contextmanager
    def open_report_table(self, header):
        self.csv_writer.writerow(header)
        self.package_html.write('<table><tr>')
        for h in header:
            self.package_html.write("<th scope=\"col\">%s</th>" % h)
        self.package_html.write("</tr>")
        yield
        self.package_html.write("</table>")

    def close_report(self):
        self.package_csv.close()
        self.package_html.close()

    def _add_product_task(self, task, to_copy, asset_dependencies):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.project.asset.actors import ActorizationTask
        from smks_studio.flow.burrow.products.blender import BlenderProduct

        for input in task.inputs.mapped_items():
            if isinstance(input, AssetActorInput):
                asset = input.asset.get()
                sub_task = asset.get_task_of_type(ActorizationTask)
                for output in sub_task.outputs.mapped_items():
                    to_copy.append(output.get_direct_read_path())
            else:
                to_copy.append(input.get_direct_read_path())
        for work in task.works.mapped_items():
            to_copy.append(work.get_direct_read_path())
            to_copy.append(work.file_path())
        for output in task.outputs.mapped_items():
            to_copy.append(output.get_direct_read_path())
            to_copy.append(output.file_path())

    def _add_valid_objects_from_map(self, valid_objects, types, search_map):
        """
        :param set() valid_objects: set() list where we add the objects
        :param search_map: flowMap where that will search the valid objects
        :param (tuple[type]) types: types of objects
        :return: integer of the number of valid files with the given types that had been added
        """
        number_valid_objects = 0
        for item in search_map:
            if isinstance(item, types):
                item_path = item.get_direct_read_path()
                if 'VALID' in item_path:
                    valid_objects.add(item_path)
                    number_valid_objects += 1
        return number_valid_objects

    def _add_valid_objects_from_task(self, valid_objects, types, task,
                                     search_in_outputs=True,
                                     search_in_works=False,
                                     search_in_inputs=False):
        """
        :param valid_objects: set() list where we add the objects
        :param (tuple) types: types of objects
        :param task: given task where the research is going to be done
        :param (boolean) search_in_outputs: True by default, will search into outputs map if True
        :param (boolean) search_in_works: False by default, will search into the works map if True
        :param (boolean) search_in_inputs: False by default, will search into the inputs map if True
        :return: integer of the number of valid files with the given types that had been added
        """
        number_valid_objects = 0
        if search_in_outputs:
            number_valid_objects += self._add_valid_objects_from_map(valid_objects, types, task.outputs.mapped_items())
        if search_in_works:
            number_valid_objects += self._add_valid_objects_from_map(valid_objects, types, task.works.mapped_items())
        if search_in_inputs:
            number_valid_objects += self._add_valid_objects_from_map(valid_objects, types, task.inputs.mapped_items())

        return number_valid_objects

    def process(self):
        import csv
        import shutil
        import logging

        from smks_studio.utils.file import file_modification_date
        # TODO: this function was for RR delivery, we have to clean it to make it generic

        max = len(self.to_package * 10)
        logger = logging.getLogger("kabaret.smks_studio")
        dst_folder = self.destination_folder.get()
        package_name = self.package_name.get()
        src_path = self.root().project().path()
        to_copy = set()

        if not os.path.isdir(dst_folder):
            os.makedirs(dst_folder)

        package_csv = open(os.path.join(dst_folder, package_name) + '.csv', 'w')
        package_html = open(os.path.join(dst_folder, package_name) + '.html', 'w')
        csv_writer = csv.writer(package_csv, quotechar='|', quoting=csv.QUOTE_MINIMAL)
        header = [self._assets.name().title(), "Sequence", "Shot", "Scene Work", "Casting/Dependencies"]
        csv_writer.writerow([self._assets.name().title(), "Sequence", "Shot", "Scene Work", "Casting/Dependencies"])
        package_html.write("""
<style>
h1, h5, th { text-align: center; }
table { margin: auto; font-family: Segoe UI; border: thin ridge grey; }
th { background: #0046c3; color: #fff; max-width: 400px; padding: 5px 10px; }
td { vertical-align: top; font-size: 11px; padding: 5px 20px; color: #000; }
tr { background: #b8d1f3; }
tr:nth-child(even) { background: #dae5f4; }
tr:nth-child(odd) { background: #b8d1f3; }
</style>

<table><tr>
""")
        for h in header:
            package_html.write("<th scope=\"col\">%s</th>" % h)
        package_html.write("</tr>")

        copy_progress_coef = 25.0/max
        for i, asset_name in enumerate(self.to_package.get()):
            logger.info("Asset copy %s %d/%d \nprogress:%s"
                        % (asset_name, i + 1, max, i * copy_progress_coef))
            asset = self._assets.get_mapped(asset_name)
            asset_files = []
            for task in asset.tasks.mapped_items():
                self._add_product_task(task, asset_files)
        package_html.write("</table>")

        csv_writer.writerow([])
        csv_writer.writerow(["Delivered Files"])
        package_html.write("<table><tr><th>Delivered Files</th></tr>")

        copy_progress_coef = 75.0/len(to_copy)
        for j, src in enumerate(sorted(to_copy)):
            dst = os.path.join(dst_folder, os.path.relpath(src, src_path))
            logger.info("File Copy %s -> %s \nprogress:%s"
                        % (src, dst, 25 + j * copy_progress_coef))
            try:
                os.makedirs(os.path.dirname(dst))
            except OSError:
                pass
            try:
                if file_modification_date(dst) + 50 < file_modification_date(src):
                    shutil.copyfile(src, dst)
            except Exception as e:
                print(e)
            else:
                csv_writer.writerow([dst])
                package_html.write("<tr><td>%s</td></tr>" % dst)
        package_html.write("</table>")

        package_csv.close()
        package_html.close()
        logging.getLogger("kabaret.smks_studio").info("Asset Ingesting\nprogress:100")

    def run(self, button):
        import threading
        if button == self.OK:
            threading.Thread(target=self.process).start()


class Tasks(SmksMap, FolderMixin):

    _parent = flow.Parent()
    _tasks_group = flow.Parent()

    add_task = flow.Child(AddTask)

    TASK_COLORS = {}
    with flow.group("filter"):
        toggle_show_done = flow.Child(ToggleShowDoneAction)
        toggle_show_omit = flow.Child(ToggleShowOmitAction)

    with flow.group("Files"):
        copy_files_to = flow.Child(CopyAssetsAction)

    def __init__(self, parent, name):
        super(Tasks, self).__init__(parent, name)
        self._show_done = True
        self._show_assigned = True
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
        columns = ['Title', 'Type', 'Status']
        if self._show_assigned:
            columns.append("Assigned")
        return columns

    def _fill_row_cells(self, row, task):
        from smks_studio.utils.python.string import titlelized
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


class TasksGroupTask(Task):

    TYPENAME = "Group"

    status = flow.Param("").ui(hidden=True)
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

    def get_task_of_type(self, task_type, create=False, strict=False):
        """
        :param type task_type:
        :param bool create: create a task of this type if not exists
        :param bool strict: if True, find exactly this type and not a subclass
        :rtype: smks_studio.flow.common.task.product_task.ProductTask
        """
        return self.tasks.get_task_of_type(task_type, create=create, strict=strict)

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
            try:
                tasks = prod_tracker.get_asset_tasks(task_id)
            except InvalidIDError:
                self._prod_tracker_id.set(None)
                return

        for task in tasks:
            task_name = task['type']['name']
            if not self.tasks.has_mapped_name(task_name):
                task_object = self.tasks.add(task_name, ProductTask)
            else:
                task_object = self.tasks.get_mapped(task_name)
            task_object._prod_tracker_id.set(task['id'])
            self.tasks.set_mapped_score(task_name, task['type']['priority'])

            task_object.update_from_prod_tracker()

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
                    child = self.get_task(task_name)
                    result = child.object_from_path(path)
                except (AttributeError, TypeError, flow.MappedNameError):
                    pass
                else:
                    if result:
                        return result
        return None

    def full_name(self):
        """
        Implement this by returning the conformed name of the entire path of the task
        Can be used for scene names for example
        """
        raise NotImplementedError()

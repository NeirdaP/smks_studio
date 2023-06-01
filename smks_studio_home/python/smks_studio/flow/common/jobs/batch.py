"""
Batch Module
A Batch can run a script for each item it contains
Each script is launched in an OrganLocalJob process

.. seealso:: smks_studio.flow.organ.jobs.local_job.OrganLocalJob
"""

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import time
import os

from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksConnection, SmksAction
from smks_kabaret.values.choices import SmksChoiceValue

from smks_studio.flow.common.file.file import FolderMixin
from smks_kabaret.flow.user import UserType

from .local_job import PythonLocalJob, RunJobAction, Jobs, ShowWarning, ShowFormattedLog


class SubmitBatchJob(RunJobAction):

    _batch = flow.Parent()
    show_console = flow.Child(RunJobAction.show_console.related_type).ui(hidden=True)

    CANCEL, OK = "Cancel", "Run"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if not self._batch.destination_folder.get():
            self.message.set("<font color='orange'>Please set a destination folder.</font>")
            return [self.CANCEL]
        self.message.set("Execute script for destination %s" % (self._batch.destination_folder.get()))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            super(SubmitBatchJob, self).run(button)

    def _configure_job(self, job, button):
        pass


class BatchJob(PythonLocalJob):

    batch = flow.Parent(2)

    show_console = flow.Child(PythonLocalJob.show_console.related_type).ui(hidden=True)
    show_warnings = flow.Child(ShowWarning)
    show_formatted_log = flow.Child(ShowFormattedLog)
    current_item = flow.Connection(flow.Object)

    def get_environment_namespace(self):
        if self.batch.type.get() == BatchType.MAYA:
            return "Maya"
        return super(BatchJob, self).get_environment_namespace()

    def submit(self):
        if self.batch.type.get() == BatchType.MAYA:
            import smks_studio.flow.common.jobs.worker.maya_worker as maya_worker

            env = self.root().project().get_environment(self.get_environment_namespace())
            command_args = [env.get_mayapy(), '-m', maya_worker.__name__, self.oid()]
            return self._create_process(command_args)
        return super(BatchJob, self).submit()

    def run_job(self, worker):
        import shutil

        worker.set_log_filename(self.get_log_filename())
        destination = self.batch.get_folder()
        script = self.batch.script.get()
        items = self.batch.items.mapped_items()

        try:
            os.makedirs(destination)
        except OSError:
            pass

        errors = []
        NB_STEPS = len(items)+1

        for i, item in enumerate(items, start=1):
            if item.status.get() in ("DONE", "WIP", SetCancelledAction.VALUE_TO_SET):
                continue

            worker.set_progress(i, NB_STEPS, 'Execute script for %s' % item.flow_object.get().name())
            outputs = []
            self.current_item.set(item)
            item.status.set("WIP")
            try:
                exec(script, globals(), {'item': item, 'flow_object': item.flow_object.get(), 'outputs': outputs})
            except Exception as e:
                import traceback
                item.status.set("ERR")
                item.message.set(traceback.format_exc())
                errors.append((item, e))
                print(traceback.format_exc())
                worker.message("ERR: %s - %s" % (item.flow_object.get().name(), e))
                continue
            else:
                item.status.set("DONE")
                item.message.set("Success")
            self.current_item.set(None)

            for path in outputs:
                if os.path.exists(path):
                    destination_path = os.path.join(destination, os.path.basename(path))
                    worker.message('Copy %s to %s' % (path, destination_path))
                    shutil.copyfile(path, destination_path)
            item.touch()
        worker.message("-- Batch ENDED --")
        if errors:
            for error in errors:
                worker.message("%s fail: %s" % (error[0].flow_object.get().oid(), error[1]))
            raise RuntimeError("%d items failed" % len(errors))
        worker.set_progress(NB_STEPS, NB_STEPS, 'All item have been executed without error')


class BatchJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return BatchJob


class AddBatchItem(flow.ConnectAction):

    _batch = flow.Parent(2)
    _items = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = []
        for o in objects:
            if isinstance(o, BatchItem) and o.flow_object.get():
                dropable_objects.append(o.flow_object.get())
            else:
                if self._batch.accept_object(o):
                    dropable_objects.append(o)
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._batch.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(o, BatchItem) and o.flow_object.get():
                o = o.flow_object.get()
            if self._batch.accept_object(o):
                self._items.add_batch_item(o)
        self._items.touch()


class RemoveFromBatch(flow.Action):

    _item = flow.Parent()
    _batch = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        batch = self._batch
        self._batch.remove(self._item.name())
        batch.touch()


class SetStatusAction(flow.action.ChoiceValueSetAction):

    _task = flow.Parent(2)

    def run(self, button):
        super(SetStatusAction, self).run(button)
        self._task.touch() # ensure card's Tasks map show the change

class SetTodoAction(SetStatusAction):
    ICON = ('icons.status', 'INV')
    VALUE_TO_SET = 'WAIT'


class SetInProgressAction(SetStatusAction):
    ICON = ('icons.status', 'WIP')
    VALUE_TO_SET = 'WIP'


class SetDoneAction(SetStatusAction):
    ICON = ('icons.status', 'DONE')
    VALUE_TO_SET = 'DONE'


class SetCancelledAction(SetStatusAction):
    ICON = ('icons.status', 'OOP')
    VALUE_TO_SET = 'OOP'


class BatchStatus(flow.values.ChoiceValue):

    CHOICES = ['WAIT', 'WIP', 'OOP', 'DONE', 'ERR']

    to_do = flow.Child(SetTodoAction)
    # in_progress = flow.Child(SetInProgressAction)
    # done = flow.Child(SetDoneAction)
    cancelled = flow.Child(SetCancelledAction)

    @classmethod
    def default(cls):
        return cls.CHOICES[0]


class BatchItem(SmksObject):

    batch = flow.Parent(2)

    flow_object = SmksConnection(SmksObject)
    status = flow.Param(BatchStatus.default(), BatchStatus)
    progress = flow.Param(0).ui(editor="percent", editable=False)
    message = flow.Param('').ui(editor="textarea")

    remove = flow.Child(RemoveFromBatch).ui(hidden=True)

    def get_icon_ref(self):
        status_to_icon = {
            'WAIT': 'INV',
            'WIP': 'WIP',
            'DONE': 'DONE',
            'OOP': 'OOP',
            'ERR': 'ERR'
        }
        icon = status_to_icon.get(self.status.get())
        if icon is None:
            return None
        return ('icons.status', icon)


class ItemsToBatch(SmksMap):

    _batch = flow.Parent()
    _add_item = flow.Child(AddBatchItem)
    _count = flow.IntParam(0)

    # clear = flow.Child()

    @classmethod
    def mapped_type(cls):
        return BatchItem

    def _filter_item(self, item_name, filters, extra_filters):
        item = self.get_mapped(item_name)
        oid = item.flow_object.get().oid().lower()
        if not filters or '*' in filters or all(filter in oid for filter in filters):
            return item
        return None

    def add_batch_item(self, item):
        self._count.incr()
        name = 'Batch%02i'% self._count.get()
        batch = self.add(name)
        batch.flow_object.set(item)
        return batch

    def columns(self):
        return ['Item', 'Status', 'Progress', 'Message']

    def _fill_row_cells(self, row, item):
        if item.flow_object.get():
            row["Item"] = item.flow_object.get().oid()
        else:
            super(ItemsToBatch, self)._fill_row_cells(row, item)
            row["Item"] = row["Name"] + "(Item undefined)"
        row['Status'] = item.status.get()
        row['Progress'] = str(item.progress.get())
        row['Message'] = item.message.get()

    def _fill_row_style(self, style, item, row):
        style['icon'] = item.get_icon_ref()


class RemoveBatchAction(SmksAction):

    _batch = flow.Parent()
    _map = flow.Parent(2)

    CANCEL, OK = 'Cancel', 'Remove !'
    DEFAULT_MESSAGE = "Remove this Batch ?"
    USER_RESTRICTION = UserType.TECH

    def run(self, button):
        if button is self.CANCEL:
            return
        batches = self._map
        batches.remove(self._batch.name())
        batches.touch()


class BatchType(SmksChoiceValue):
    PYTHON, MAYA, NUKE = "Python", "Maya", "Nuke"
    CHOICES = [PYTHON, MAYA, NUKE]


class Batch(SmksObject):

    ICON = 'job'

    _batches = flow.Parent()

    destination_folder = flow.Param('').ui(editor="path", mode='d')
    type = flow.Param(BatchType.PYTHON, BatchType)

    script = flow.Param("# item=current Batch Item (item.status.set('DONE'))\n"
                        "# flow_object=current Flow Object (print(flow_object.name()))\n"
                        "# outputs= list of generated output (outputs.append('C:\\tmp\\yolo.ma'))\n"
                        ).ui(editor="textarea")
    items = flow.Child(ItemsToBatch).ui(expanded=True, show_filter=True)
    execute = flow.Child(SubmitBatchJob)
    jobs = flow.Child(BatchJobs).ui(sort_by="Date", sort_order="desc", expanded=True)
    remove = flow.Child(RemoveBatchAction)

    def get_folder(self):
        return self.destination_folder.get()

    def accept_object(self, o):
        return self._batches.accept_object(o)


class AddNewBatchAction(flow.Action):

    _batches = flow.Parent()

    destination_folder_name = flow.Param('Delivery')

    CANCEL, OK = "Cancel", "Add"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add new Batch:")
        self.destination_folder_name.set(time.strftime('%y_%m_%d__%H_%M'))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            if not self.destination_folder_name.get():
                self.message.set("<font color='orange'>Please set a name :/</font>")
                return self.get_result(close=False)
            batch_name = 'Batch_%s' % self.destination_folder_name.get().replace('/','_').replace(' ', '__')
            if self._batches.has_mapped_name(batch_name):
                self.message.set("<font color='orange'>The batch %r already exists/</font>" % batch_name)
                return self.get_result(close=False)
            self._batches.add(batch_name)
            self._batches.touch()
            return self.get_result()


class Batches(SmksMap):
    ICON = 'job'
    USER_RESTRICTION = UserType.LEAD_ARTIST

    add_new_batch = flow.Child(AddNewBatchAction)

    @classmethod
    def mapped_type(cls):
        return Batch

    def add(self, name, object_type=None):
        batch = super(Batches, self).add(name, object_type)
        return batch

    def accept_object(self, o):
        return True


class DropFile(flow.ConnectAction):

    def accept_label(self, objects, urls):
        return ["Vas y gro"]

    def run(self, objects, urls):
        pass


class Deliveries(SmksObject, FolderMixin):

    _drop_file_action = flow.Child(DropFile)

    destination_folder = flow.Param('')
    batch_script = flow.Param('# output = list of files to package\n'
                              '# flow_object = kabaret object to process\n'
                              '# item = Batch item with status info').ui(editor='textarea')
    batches = flow.Child(Batches)

    def __init__(self, parent, name):
        super(Deliveries, self).__init__(parent, name)
        if not self.destination_folder.get():
            self.destination_folder.set_default_value(os.path.join(self.root().project().get_work_path(), "EXPORT"))

    def accept_object(self, o):
        return isinstance(o, SmksObject)

    def script(self):
        return self.batch_script.get()


class AddNewBatchesAction(flow.Action):

    _batches = flow.Parent()

    batches_name = flow.Param('Delivery')

    CANCEL, OK = "Cancel", "Add"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add new Batches:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            if not self.batches_name.get():
                self.message.set("<font color='orange'>Please set a name :/</font>")
                return self.get_result(close=False)
            batch_name = 'Batches_%s' % self.batches_name.get().replace('/','_').replace(' ', '__')
            if self._batches.has_mapped_name(batch_name):
                self.message.set("<font color='orange'>The batch %r already exists/</font>" % batch_name)
                return self.get_result(close=False)
            self._batches.add(batch_name)
            self._batches.touch()
            return self.get_result()


class BatchesMap(flow.Map):

    ICON = 'job'

    add_new_batches = flow.Child(AddNewBatchesAction)

    @classmethod
    def mapped_type(cls):
        return Deliveries

    def add(self, name, object_type=None):
        return super(BatchesMap, self).add(name, object_type)

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)

"""
Batch Module
A Batch can run a script for each item it contains
Each script is launched in an OrganLocalJob process

.. seealso:: smks_studio.flow.organ.jobs.local_job.OrganLocalJob
"""

import time
import os

from kabaret import flow

from smks_kabaret.flow import SmksObject

from smks_studio.flow.common.file.file import FolderMixin
from smks_studio.flow.common.jobs.local_job import OrganLocalJob, RunJobAction, Jobs


def load_source_as_module(source, module_name, import_it=True):
    import sys
    try:
        import importlib as imp
        py_3 = True
    except ImportError:
        import imp
        py_3 = False
    if py_3:
        spec = imp.util.spec_from_file_location(module_name, source)
        module = imp.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    else:
        module = imp.load_source(module_name, source)
    if import_it:
        path = os.path.dirname(source)
        if path not in sys.path:
            sys.path.append(path)
        sys.modules[module_name] = module
    return module


class SubmitBatchJob(RunJobAction):

    _batches = flow.Parent(3)
    _batch = flow.Parent()
    show_console = flow.Child(RunJobAction.show_console.related_type).ui(hidden=True)

    CANCEL, OK = "Cancel", "Run"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if not self._batches.destination_folder.get():
            self.message.set("<font color='orange'>Please set a destination folder.</font>")
            return [self.CANCEL]
        self.message.set("Execute script for destination %s" % (self._batches.destination_folder.get()))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            super(SubmitBatchJob, self).run(button)

    def _configure_job(self, job, button):
        job.script.set(self._batches.script())
        job.destination.set(self._batch.get_folder())


class BatchJob(OrganLocalJob):

    batch = flow.Parent(2)
    batches = flow.Parent(5)

    show_console = flow.Child(OrganLocalJob.show_console.related_type).ui(hidden=True)
    current_item = flow.Connection(flow.Object)

    script = flow.Param('').ui(editable=False)
    destination = flow.Param('').ui(editable=False)

    def get_log_filename(self):
        batch_path = self.get_batch_folder()
        log_path = os.path.normpath(
            batch_path + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        import shutil

        items = self.get_batch_items()

        NB_STEPS = len(items)+1

        worker.set_log_filename(self.get_log_filename())
        destination = self.destination.get()
        script = self.script.get()

        try:
            os.makedirs(destination)
        except OSError:
            pass

        errors = []
        for i, item in enumerate(items, start=1):
            worker.set_progress(i, NB_STEPS, 'Execute script for %s' % item.flow_object.get().name())
            output = []
            self.current_item.set(item)
            try:
                exec(script, globals(), {'item': item, 'flow_object': item.flow_object.get(), 'output': output})
            except Exception as e:
                import traceback
                item.status.set("ERR")
                item.message.set(traceback.format_exc())
                errors.append(e)
                continue
            else:
                item.status.set("DONE")
                item.message.set("Success")
            self.current_item.set(None)

            for path in output:
                if os.path.exists(path):
                    destination_path = os.path.join(destination, os.path.basename(path))
                    worker.message('Copy %s to %s' % (path, destination_path))
                    shutil.copyfile(path, destination_path)
            item.touch()
        if errors:
            raise RuntimeError("Error occured !")
        worker.set_progress(NB_STEPS, NB_STEPS, 'All item have been executed without error')

    def _build_script(self):
        return "worker.job.run_job(worker)"

    def get_batch_folder(self):
        return self.destination.get()

    def get_batch_script(self):
        return self.script.get()

    def get_batch_items(self):
        return self.batch.items.mapped_items()

    def get_maya_settings(self):
        return self.batches.get_settings().get_maya_settings_dict()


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

    flow_object = flow.Connection(SmksObject)
    status = flow.Param(BatchStatus.default(), BatchStatus)
    progress = flow.Param(0).ui(editor="percent", editable=False)
    message = flow.Param('')

    remove = flow.Child(RemoveFromBatch).ui(hidden=True)

    def get_icon_ref(self):
        status_to_icon = {
            'WAIT' : 'INV',
            'WIP' : 'WIP',
            'DONE' : 'DONE',
            'OOP' : 'OOP',
            'ERR': 'ERR'
        }
        icon = status_to_icon.get(self.status.get())
        if icon is None:
            return None
        return ('icons.status', icon)


class ItemsToBatch(flow.Map):

    _batch = flow.Parent()
    _add_item = flow.Child(AddBatchItem)
    _count = flow.IntParam(0)

    @classmethod
    def mapped_type(cls):
        return BatchItem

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


class RemoveBatchAction(flow.Action):

    _batch = flow.Parent()
    _map = flow.Parent(2)


    CANCEL, OK = 'Cancel', 'Remove !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        batches = self._map
        batches.remove(self._batch.name())
        batches.touch()


class Batch(SmksObject):

    ICON = 'job'

    _batches = flow.Parent(2)

    destination_name=flow.Param('')
    creation_date = flow.Param(0).ui(editor="datetime", editable=False)
    items = flow.Child(ItemsToBatch)
    execute = flow.Child(SubmitBatchJob)
    jobs = flow.Child(BatchJobs).ui(sort_by="Date", sort_order="desc")
    remove = flow.Child(RemoveBatchAction)

    def get_folder(self):
        return os.path.join(self._batches.destination_folder.get(), self.destination_name.get())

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
            batch = self._batches.add(batch_name)
            batch.destination_name.set(self.destination_folder_name.get())
            self._batches.touch()
            return self.get_result()


class Batches(flow.Map):
    ICON = 'job'

    add_new_batch = flow.Child(AddNewBatchAction)

    @classmethod
    def mapped_type(cls):
        return Batch

    def columns(self):
        return ['Destination Name']

    def _fill_row_cells(self, row, item):
        row['Destination Name'] = item.destination_name.get()

    def add(self, name, object_type=None):
        batch = super(Batches, self).add(name, object_type)
        batch.creation_date.set(time.time())
        return batch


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
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)

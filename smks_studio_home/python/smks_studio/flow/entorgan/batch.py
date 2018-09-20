import time
import os
import subprocess

from kabaret import flow

from smks_studio.flow.organ.action.maya import MayaEnv2015
from smks_studio.flow.organ.action.local_job import MayaLocalJob, RunJobAction, Jobs
from smks_studio.flow.organ.utils.python import get_call_script


def batch_items(worker, log_filename, maya_settings, script, destination_folder):
    import smks_studio.flow.organ.organ_procs.assets.maya as maya_module
    import importlib
    import sys, os

    def print_message(message):
        print(message)

    items = worker.job.get_batch_items()

    NB_STEPS = len(items)

    worker.set_log_filename(log_filename)

    module = os.path.dirname(script), os.path.basename(script).replace('.py', '')
    print("Import script: %r" % (module, ))

    sys.path.append(module[0])
    module = importlib.import_module(module[1])
    maya_module.apply_maya_settings(maya_settings, print_message)

    for i, item in enumerate(items, start=1):
        worker.set_progress(i, NB_STEPS, 'Initializing Shad Anim.')
        module.run(worker, item.item.get(), destination_folder)



class SubmitBatchJob(RunJobAction):

    _batches = flow.Parent(3)
    show_console = RunJobAction.show_console.ui(hidden=True)

    CANCEL, OK = "Cancel", "Run"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if not self._batches.destination_folder.get():
            self.message.set("<font color='orange'>Please set a destination folder.</font>")
            return [self.CANCEL]
        if not self._batches.export_script.get():
            self.message.set("<font color='orange'>Please set an export script.</font>")
            return [self.CANCEL]
        self.message.set("Execute script %r for destination %s" % (self._batches.export_script.get(),
                                                                   self._batches.destination_folder.get()))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            super(SubmitBatchJob, self).run(button)

    def _configure_job(self, job, button):
        job.script.set(self._batches.export_script.get())
        job.destination.set(self._batches.destination_folder.get())

class BatchJob(MayaLocalJob):

    batch = flow.Parent(2)
    batches = flow.Parent(5)

    show_console = MayaLocalJob.show_console.ui(hidden=True)

    script = flow.Param('').ui(editable=False)
    destination = flow.Param('').ui(editable=False)

    def get_log_filename(self):
        batch_path = self.get_batch_folder()
        log_path = os.path.normpath(
            batch_path + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def _build_script(self):
        project = self.root().project()
        maya_settings = project.settings.maya.get_maya_settings()
        script = self.get_batch_script()
        destination = self.get_batch_folder()

        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            batch_items,
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            script=script,
            destination_folder=destination
        )
        return def_script + '\n' + call_script

    def get_batch_folder(self):
        return self.destination.get()

    def get_batch_script(self):
        return self.script.get()

    def get_batch_items(self):
        return self.batch.items.mapped_items()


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
            if isinstance(o, BatchItem) and o.item.get():
                dropable_objects.append(o.item.get())
            else:
                if self._batch.accept_object(o):
                    dropable_objects.append(o)
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._batch.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(o, BatchItem) and o.item.get():
                o = o.item.get()
            if self._batch.accept_object(o):
                self._items.add_batch_item(o)
        self._items.touch()


class RemoveFromBatch(flow.Action):

    _item = flow.Parent()
    _batch = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._batch.remove(self._item.name())
        self._batch.touch()


class BatchItem(flow.Object):

    batch = flow.Parent(2)

    item = flow.Connection(flow.Object)
    remove = flow.Child(RemoveFromBatch).ui(hidden=True)

    def do_export(self, stdout=None, stderr=None):
        if not self.item.get():
            raise ValueError("No item set !")
        try:
            if os.path.isfile(self.item.get().path()):
                print "Run %r %r %r!" % (self.batch.export_script.get(), self.item.get().path(),
                                         self.batch.destination_folder.get())
                env = MayaEnv2015(os.environ.copy())

                command_args = [env.get_mayapy(), '-m', 'smks_studio.flow.entorgan.runner',
                                self.batch.export_script.get(), self.item.get().path(),
                                self.batch.destination_folder.get()]
                env_dict = env.get_env()
                try:
                    subprocess.check_call(command_args, env=env_dict, stdout=stdout, stderr=stderr)
                except subprocess.CalledProcessError:
                    raise RuntimeError("An error occurred when executing the script.\nPlease see the log.")
                return
        except AttributeError:
            pass
        raise ValueError("The item %r is not a file !" % self.item.get().name())


class ItemsToBatch(flow.Map):

    _batch = flow.Parent()
    _add_item = flow.Child(AddBatchItem)
    _count = flow.IntParam(0)

    @classmethod
    def mapped_type(cls):
        return BatchItem

    def add_batch_item(self, item):
        self._count.incr()
        name = 'Export%02i'% self._count.get()
        export = self.add(name)
        export.item.set(item)
        return export

    def _fill_row_cells(self, row, item):
        if item.item.get():
            row["Name"] = item.item.get().oid()
        else:
            super(ItemsToBatch, self)._fill_row_cells(row, item)
            row["Name"] = row["Name"] + "(Item undefined)"

class Batch(flow.Object):

    _batches = flow.Parent(2)

    creation_date = flow.Param(0).ui(editor="datetime", editable=False)
    items = flow.Child(ItemsToBatch)
    execute = flow.Child(SubmitBatchJob)
    jobs = flow.Child(BatchJobs).ui(sort_by="Date", sort_order="desc")

    def get_folder(self):
        return os.path.join(self._batches.destination_folder, self.name)

    def accept_object(self, o):
        return isinstance(o, flow.Object)


class AddNewBatchAction(flow.Action):

    _batches = flow.Parent()

    batch_name = flow.Param("Batch")

    CANCEL, OK = "Cancel", "Add"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add new Batch:")
        self.batch_name.set("Batch_%s" % time.strftime("%y_%m_%d__%H_%M"))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            if not self.batch_name.get():
                self.message.set("<font color='orange'>Please set a name :/</font>")
                return self.get_result(close=False)
            if self._batches.has_mapped_name(self.batch_name.get()):
                self.message.set("<font color='orange'>The batch %r already exists/</font>" % self.batch_name.get())
                return self.get_result(close=False)
            self._batches.add(self.batch_name.get())
            self._batches.touch()
            return self.get_result()


class BatchesMap(flow.Map):

    add_new_batch = flow.Child(AddNewBatchAction)

    @classmethod
    def mapped_type(cls):
        return Batch

    def add(self, name, object_type=None):
        batch = super(BatchesMap, self).add(name, object_type)
        batch.creation_date.set(time.time())


class DropFile(flow.ConnectAction):

    def accept_label(self, objects, urls):
        print urls
        return ["Vas y gro"]

    def run(self, objects, urls):
        print urls


class Batches(flow.Object):

    _drop_file_action = flow.Child(DropFile)

    destination_folder = flow.Param('')
    export_script = flow.Param('')
    batches = flow.Child(BatchesMap)

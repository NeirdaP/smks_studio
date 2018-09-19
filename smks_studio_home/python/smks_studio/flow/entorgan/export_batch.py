import time
import os
import getpass
import subprocess

from kabaret import flow

from smks_studio.flow.organ.action.maya import MayaEnv2015
from smks_studio.flow.organ.action.edit_action import TextEditorsAction


class LogEditAction(TextEditorsAction):

    _job = flow.Parent()

    def _get_edited_path(self, button):
        path = self._job.log_filename.get()
        if path is None:
            return
        return path.replace('/', '\\')

class Log(flow.Object):

    timestamp = flow.Param(0).ui(editor='datetime').ui(editable=False)
    user = flow.Param().ui(editable=False)
    status = flow.Param('Waiting').ui(editable=False)
    log_filename = flow.Param('').ui(editable=False)
    open_log = flow.Child(LogEditAction)


class Logs(flow.Map):

    @classmethod
    def mapped_type(cls):
        return Log

    def add_log(self, log_folder):
        current = time.time()
        name = "Log_%d" % current
        log = super(Logs, self).add(name)
        log.timestamp.set(current)
        log.user.set(getpass.getuser())
        log.log_filename.set(os.path.join(log_folder, name+'.log'))
        log.status.set("Initialized")
        return log

    def columns(self):
        return ['Date', 'User', 'Status']

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Date=time.strftime("%y/%m/%d %H:%M", time.localtime(item.timestamp.get())),
            User=item.user.get(),
            Status=item.status.get()
        ))


class ExportAction(flow.Action):

    export = flow.Parent()
    batch = flow.Parent(3)

    CANCEL, OK = "Cancel", "Export"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if not self.batch.destination_folder.get():
            self.message.set("<font color='orange'>Please set a destination folder.</font>")
            return [self.CANCEL]
        if not self.batch.export_script.get():
            self.message.set("<font color='orange'>Please set an export script.</font>")
            return [self.CANCEL]
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.OK:
            try:
                self.export.do_export()
            except Exception, e:
                self.message.set("<font color='red'>%s</font>" % e.message)
                return self.get_result(close=False)
            else:
                return self.get_result()

class Export(flow.Object):

    batch = flow.Parent(2)

    item_to_export = flow.Connection(flow.Object)
    export_action = flow.Child(ExportAction).ui(label="Export")

    def do_export(self, stdout=None, stderr=None):
        if not self.item_to_export.get():
            raise ValueError("No item set !")
        try:
            if os.path.isfile(self.item_to_export.get().path()):
                print "Run %r %r %r!" % (self.batch.export_script.get(), self.item_to_export.get().path(),
                                         self.batch.destination_folder.get())
                env = MayaEnv2015(os.environ.copy())

                command_args = [env.get_mayapy(), '-m', 'smks_studio.flow.entorgan.runner',
                                self.batch.export_script.get(), self.item_to_export.get().path(),
                                self.batch.destination_folder.get()]
                env_dict = env.get_env()
                try:
                    subprocess.check_call(command_args, env=env_dict, stdout=stdout, stderr=stderr)
                except subprocess.CalledProcessError:
                    raise RuntimeError("An error occurred when executing the script.\nPlease see the log.")
                return
        except AttributeError:
            pass
        raise ValueError("The item %r is not a file !" % self.item_to_export.get().name())


class AddItemToExport(flow.ConnectAction):

    _exports = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = []
        for o in objects:
            if isinstance(o, Export) and o.item_to_export.get():
                dropable_objects.append(o.item_to_export.get())
            else:
                try:
                    o.path()
                except AttributeError:
                    pass
                else:
                    if os.path.isfile(o.path()):
                        dropable_objects.append(o)
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._exports._batch.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(o, Export) and o.item_to_export.get():
                self._exports.add_item_to_export(o.item_to_export.get())
            else:
                try:
                    o.path()
                except AttributeError:
                    pass
                else:
                    self._exports.add_item_to_export(o)
        self._exports.touch()


class Exports(flow.Map):

    _batch = flow.Parent()
    _add_item = flow.Child(AddItemToExport)
    _count = flow.IntParam(0)

    @classmethod
    def mapped_type(cls):
        return Export

    def add_item_to_export(self, item):
        self._count.incr()
        name = 'Export%02i'% self._count.get()
        export = self.add(name)
        export.item_to_export.set(item)
        return export

    def _fill_row_cells(self, row, item):
        if item.item_to_export.get():
            row["Name"] = item.item_to_export.get().oid()
        else:
            row["Name"] = row["Name"] + "(Item undefined)"


class ExportAllAction(flow.Action):

    export_batch = flow.Parent()

    CANCEL, OK = 'Cancel', 'Ok'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if not self.export_batch.destination_folder.get():
            self.message.set("<font color='orange'>Please set a destination folder.</font>")
            return [self.CANCEL]
        if not self.export_batch.export_script.get():
            self.message.set("<font color='orange'>Please set an export script.</font>")
            return [self.CANCEL]
        self.message.set("Export batch into %s" % self.export_batch.destination_folder.get())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button != self.CANCEL:
            log_dir = os.path.join(self.export_batch.destination_folder.get(), 'logs')
            try:
                os.makedirs(log_dir)
            except OSError:
                pass
            log = self.export_batch.logs.add_log(log_dir)
            try:
                items = self.export_batch.batch.mapped_items()
                with open(log.log_filename.get(), 'w') as log_file:
                    for i, export in enumerate(items):
                        log.status.set("Running %d/%d" % (i, len(items)))
                        self.message.set("Running %d/%d" % (i, len(items)))
                        try:
                            export.do_export(stdout=log_file, stderr=log_file)
                        except (ValueError, AttributeError), e:
                            print "Export %r Aborted: %r" % (export.name(), e.message)
            except RuntimeError, e:
                self.message.set("<font color='red'>%s</font>" % e.message)
                log.status.set("Error")
                self.export_batch.logs.touch()
                return self.get_result(close=False)
            else:
                log.status.set("Done")
                self.export_batch.logs.touch()
            return self.get_result()


class ExportBatch(flow.Object):

    creation_date = flow.Param(0).ui(editor="datetime", editable=False)
    batch = flow.Child(Exports)
    destination_folder = flow.Param('')
    export_script = flow.Param('')
    export_all = flow.Child(ExportAllAction)
    logs = flow.Child(Logs).ui(sort_by="Date", sort_order="desc")


class AddNewBatchAction(flow.Action):

    _batches = flow.Parent()

    batch_name = flow.Param("NewBatch")

    CANCEL, OK = "Cancel", "Add"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add new Batch:")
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


class ExportBatches(flow.Map):

    add_new_batch = flow.Child(AddNewBatchAction)

    @classmethod
    def mapped_type(cls):
        return ExportBatch

    def add(self, name, object_type=None):
        batch = super(ExportBatches, self).add(name, object_type)
        batch.creation_date.set(time.time())

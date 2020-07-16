'''

    organ.objects.task

    Defines the Task Object.
    It is has a Planning that manage its start date and end date depending on an optional previous task,
    a lead User and a User affected to it, and a Status.

'''
import os
import datetime

# lib imports
import os
import shutil
import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksAction

# smks_studio.flow.organ imports
from smks_studio.flow.organ.action.maya_client_actions import MayaContext
from smks_studio.flow.organ.file.path import FolderMixin
from .utils.flow_utils import PublishAll


class Status(flow.values.ChoiceValue):
    CHOICES = {
        None: ('Okay', 'Not Okay'),
        'Okay': ('Not Okay',),
        'Not Okay': ('Okay',),
    }

    def choices(self):
        value = self.get()
        return self.__class__.CHOICES.get(value, [])


class TaskStatus(Status):

    CHOICES = {
        None: (None, 'WAIT', 'INV', 'WIP', 'OOP'),
        'WAIT': ('INV', 'WIP', 'OOP'),
        'INV': ('WIP', 'OOP'),
        'WIP': ('RVW',),
        'RVW': ('DONE', 'RTK', 'OOP'),
        'RTK': ('WIP',),
        'DONE': ('WIP',),
        'OOP': ('WAIT', 'INV',),
    }

    retake_count = flow.Param(0)

    def _notify_stats(self, old_value, new_value):
        '''
        Called by the parent class to update stats.
        Overriden to also increment the retake_count when appropriate.
        '''
        if new_value == 'RTK':
            self.inc_retake_count()
        super(TaskStatus, self)._notify_stats(old_value, new_value)

    def inc_retake_count(self):
        self.retake_count.incr()


class InitMayaSettings(flow.Action):
    _maya_edit = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        import logging
        from .organ_procs.assets.maya import apply_maya_settings

        logger = logging.getLogger('kabaret.organ')
        apply_maya_settings(self.root().project().get_default_maya_settings_dict(), logger.debug)


class EmptyMayaContext(MayaContext):
    supa_save = flow.Child(flow.Action).ui(hidden=True)
    init_settings = flow.Child(InitMayaSettings)


class TrashFolder(SmksAction):
    """
    Trash the folder containing the reversionned files (Please use it carefully).
    """

    ICON = 'delete'

    _folder = flow.Parent()
    confirm = flow.SessionParam(False).ui(editor="bool")

    CANCEL, OK = "No Thanks, I was wrong", "It's time to trash !"

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        if not os.path.isdir(self._folder.path()):
            return False
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return False
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This action will trash the folder allowing the creation of a clean Reversionned"
                         " folder.")
        return [self.CANCEL, self.OK]

    def run(self, button):
        from threading import Timer
        if button is self.CANCEL or not self.confirm.get():
            return
        trash_folder = os.path.join(os.path.dirname(self._folder.path()), ".trash")
        rvs_trash = os.path.join(os.path.dirname(self._folder.rvs_path()), ".trash")
        try:
            os.makedirs(rvs_trash)
        except OSError:
            pass
        finally:
            os.chmod(rvs_trash, 0o666)

        dst = os.path.join(trash_folder, os.path.basename(self._folder.path()))
        if os.path.isdir(dst):
            i = 2
            while os.path.isdir('%s_%d' % (dst, i)):
                i = i + 1
            dst = '%s_%d' % (dst, i)

        os.makedirs(dst)

        src = self._folder.path()

        for root, dirs, files in os.walk(src):
            if any(part.startswith('.') or '=' in part for part in root.split(os.sep)):
                continue
            dst_root = os.path.join(dst, os.path.relpath(root, src))
            try:
                os.makedirs(dst_root)
            except OSError:
                pass
            for element in files:
                if not element.startswith('.') and '=' not in element:
                    shutil.copyfile(os.path.join(root, element), os.path.join(dst_root, element))
        try:
            shutil.rmtree(src)
        except Exception:
            import traceback
            traceback.print_exc()
            i = 1
            src_dir = os.path.dirname(src)
            src_basename = os.path.basename(src)
            while os.path.exists(os.path.join(src_dir, '.%s.bck_%d' % (src_basename, i))):
                i = i + 1
            bck = os.path.join(src_dir, '.%s.bck_%d' % (src_basename, i))
            shutil.move(src, bck)
            shutil.rmtree(bck, ignore_errors=True)

        self._folder.touch()

        def zip_trash(to_zip=dst):
            shutil.make_archive(to_zip, 'zip', to_zip)  # too long
            shutil.rmtree(to_zip, ignore_errors=True)
        Timer(0.1, zip_trash).start()


class Task(SmksObject, FolderMixin):

    status = flow.Param(None, TaskStatus).ui(hidden=True)
    environment_namespace = flow.Computed().ui(hidden=True)
    maya_context = flow.Child(EmptyMayaContext).ui(hidden=True)
    publish = flow.Child(PublishAll).ui(hidden=True)

    with flow.group("Tech"):
        trash = flow.Child(TrashFolder).ui(hidden=True)

    @classmethod
    def departments(cls):
        return [cls.__name__.title()]

    def on_validate(self, rvs_file):
        '''
        Will be called by children reversion files when the VALID version changes.
        Default is to do nothing, subclasses can react by overriding.
        '''
        pass

    def compute_child_value(self, child_value):
        if child_value is self.environment_namespace:
            child_value.set(self.env_namespace())
        else:
            super(Task, self).compute_child_value(child_value)

    def env_namespace(self):
        return 'Default'

    def summary(self):
        return self.status.get()

    def get_maya_context(self):
        return self.maya_context

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            return
        ui['hidden'] = all(dpt not in current_user['departments'] for dpt in self.departments())

    def products_names(self):
        return []

    def products(self):
        """
        :return: dict of (layer_name, [layer_name, first_frame_path, start, end, oid])
        """
        return dict()

    def get_work_file(self):
        raise NotImplementedError()

    def get_report(self):
        from smks_studio.flow.organ.file import file_modification_date
        report = super(Task, self).get_report()
        file = self.get_work_file()
        if file:
            file = file.path()
            if os.path.isfile(file):
                modif_date = file_modification_date(file)
                date = datetime.datetime.fromtimestamp(modif_date).strftime('%d/%m %Hh%M')
                report = report + "<p>\t%s</p>" % date
        return report

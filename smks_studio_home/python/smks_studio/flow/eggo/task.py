"""

    eggo.objects.task

    Defines the Task Object.
    It is has a Planning that manage its start date and end date depending on an optional previous task,
    a lead User and a User affected to it, and a Status.

"""
import datetime

# lib imports
import os
import shutil
import kabaret.flow as flow

from smks_kabaret.flow import SmksAction

# smks_studio.flow.eggo imports
from smks_studio.flow.common.task import Planning
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.task import Task as _Task


class EmptyMayaContext(MayaContext):
    pass


class TrashFolder(SmksAction):
    """
    Trash the folder containing the reversionned files (Please use it carefully).
    """

    ICON = 'delete'

    _folder = flow.Parent()
    confirm = flow.SessionParam(False).ui(editor="bool")

    CANCEL, OK = "No Thanks, I was wrong", "It's time to trash !"
    DEFAULT_MESSAGE = "This action will trash the folder allowing the creation of a clean versionned folder."

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        if not os.path.isdir(self._folder.path()):
            return False
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return False
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD)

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


class Task(_Task):

    environment_namespace = flow.Computed().ui(hidden=True)
    maya_context = flow.Child(EmptyMayaContext).ui(hidden=True)
    publish = flow.Child(PublishAll)  # type: PublishAll

    with flow.group("Tech"):
        trash = flow.Child(TrashFolder).ui(hidden=True)

    with flow.group("production"):
        planning = flow.Child(Planning).ui(hidden=True)
        _prod_tracker_id = flow.Param(0).ui(hidden=True)

    @classmethod
    def departments(cls):
        return [cls.__name__.title()]

    def on_validate(self, rvs_file):
        """
        Will be called by children reversion files when the VALID version changes.
        Default is to do nothing, subclasses can react by overriding.
        """
        pass

    def compute_child_value(self, child_value):
        if child_value is self.environment_namespace:
            child_value.set(self.get_environment_namespace())
        else:
            super(Task, self).compute_child_value(child_value)

    def summary(self):
        return self.status.get()

    def get_context_node(self):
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
        from smks_studio.flow.common.file import file_modification_date
        report = super(Task, self).get_report()
        file = self.get_work_file()
        if file:
            file = file.path()
            if os.path.isfile(file):
                modif_date = file_modification_date(file)
                date = datetime.datetime.fromtimestamp(modif_date).strftime('%d/%m %Hh%M')
                report = report + "<p>\t%s</p>" % date
        return report

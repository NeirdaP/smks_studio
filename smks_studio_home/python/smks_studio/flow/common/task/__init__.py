"""
Tasks stuff
"""

import os
import logging
import random

from kabaret import flow

from smks_kabaret.flow import SmksObject
from smks_kabaret.flow.action import SmksAction
from smks_kabaret.values import SmksValue
from smks_kabaret.utils import find_attr_in_parents

from smks_studio.flow.common.user import UserType, AssignedUser
from smks_studio.flow.common.action.edit_action import ExploreEditAction
from smks_studio.flow.common.prod_trackers import ProdTrackerAction


from ..file.path import FolderMixin


STATUS_TODO, STATUS_WIP, STATUS_DONE, STATUS_CANCELLED = 'TODO', 'WIP', 'DONE', 'OMIT'


class SetTaskStatusAction(flow.action.ChoiceValueSetAction):

    _task = flow.Parent(2)
    PROD_TRACKER_STATUS = ''

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return False
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD)

    def run(self, button):
        super(SetTaskStatusAction, self).run(button)
        id = self._task._prod_tracker_id.get()
        if id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                prod_tracker.set_task_status(id, self.PROD_TRACKER_STATUS)
            except Exception:
                logging.getLogger('kabaret.smks_studio.task').debug("Cannot update production tracker status for %s" %
                                                                    self._task.name())
        self._task.head.touch()


class SetTodoAction(SetTaskStatusAction):
    ICON = ('icons.status', 'TODO')
    VALUE_TO_SET = STATUS_TODO
    PROD_TRACKER_STATUS = "todo"


class SetInProgressAction(SetTaskStatusAction):
    ICON = ('icons.status', 'WIP')
    VALUE_TO_SET = STATUS_WIP
    PROD_TRACKER_STATUS = "wip"


class SetDoneAction(SetTaskStatusAction):
    ICON = ('icons.status', 'DONE')
    VALUE_TO_SET = STATUS_DONE
    PROD_TRACKER_STATUS = "SUP REV"


class SetCancelledAction(SetTaskStatusAction):
    ICON = ('icons.status', 'OOP')
    VALUE_TO_SET = STATUS_CANCELLED
    PROD_TRACKER_STATUS = "OMIT"


class TaskStatusValue(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    _task = flow.Parent()

    TODO, WIP, DONE, CANCELLED = STATUS_TODO, STATUS_WIP, STATUS_DONE, STATUS_CANCELLED
    CHOICES = [TODO, WIP, DONE, CANCELLED]
    COLOR = {
        TODO: '#9CF',
        WIP: '#C5B',
        DONE: '#BF6',
        CANCELLED: '#888',
    }

    with flow.group("Set Status"):
        to_do = flow.Child(SetTodoAction)
        in_progress = flow.Child(SetInProgressAction)
        done = flow.Child(SetDoneAction)
        cancelled = flow.Child(SetCancelledAction)

    @classmethod
    def default(cls):
        return cls.CHOICES[0]

    def choices(self):
        return self.CHOICES + self._task.get_additional_status()

    def get_status_color(self):
        if not self.get():
            return '#888'
        try:
            return self.COLOR[self.get()]
        except KeyError:
            return self.COLOR.get(self.get().upper(), '#888')

    def update_from_prod_tracker(self):
        task_id = self._task._prod_tracker_id.get()
        if task_id:
            prod_tracker = self.root().project().production_tracker_client()
            try:
                value = prod_tracker.get_task_status(task_id)
            except Exception:
                raise RuntimeError("Cannot update status of %s, cannot find corresponding info in prod tracker !"
                                   % self.oid())
            else:
                if value != super(TaskStatusValue, self).get():
                    self.set(value)


class Planning(SmksObject):
    """
    Planning tools restricted to Prod users
    """
    USER_RESTRICTION = UserType.PROD

    start_date = flow.Param(0).ui(editor='date').watched()
    end_date = flow.Param(0).ui(editor='date').watched()
    duration = flow.SessionParam(0).watched()

    def __init__(self, parent, name):
        super(Planning, self).__init__(parent, name)
        self._updating = True
        self.duration.set(int((self.end_date.get() - self.start_date.get()) / 86400))
        self._updating = False

    def _fill_ui(self, ui):
        # Here we hide planning because it's not used anymore maybe later
        ui['hidden'] = True

    def child_value_changed(self, child_value):
        if self._updating:
            return
        self._updating = True
        if child_value is self.duration:
            self.end_date.set(self.start_date.get() + self.duration.get() * 86400)
        elif child_value is self.end_date:
            self.duration.set(int((self.end_date.get() - self.start_date.get()) / 86400))
        else:
            super(Planning, self).child_value_changed(child_value)
        self._updating = False


class TaskThumbnail(flow.ThumbnailInfo):

    _task = flow.Parent()

    def is_resource(self):
        return False

    def get_resource(self):
        return None

    def is_image(self):
        return os.path.isfile(self.get_path())

    def is_sequence(self):
        return False

    def get_path(self):
        return self._task.get_thumbnail_path()

    def get_first_last_fps(self):
        return 0, 0, 0


class OpenProdTracker(ProdTrackerAction):

    _task = flow.Parent()
    
    def allow_context(self, context):
        return bool(self._task._prod_tracker_id.get())

    def run(self, button):
        id = self._task._prod_tracker_id.get()
        if not id:
            return
        prod_tracker = self.root().project().production_tracker_client()

        os.startfile(prod_tracker.get_task_link(id))

    def _fill_ui(self, ui):
        super(OpenProdTracker, self)._fill_ui(ui)
        try:
            ui['icon'] = self.root().project().production_tracker_client().ICON
        except AttributeError:
            pass


class UpdateFromProdTracker(ProdTrackerAction):
    _task = flow.Parent()

    def allow_context(self, context):
        try:
            self.root().project().production_tracker_client().ICON
        except:
            return False
        return super(UpdateFromProdTracker, self).allow_context(context)

    def run(self, button):
        self._task.update_from_prod_tracker()
        self._task.touch()

    def _fill_ui(self, ui):
        super(UpdateFromProdTracker, self)._fill_ui(ui)
        try:
            ui['icon'] = self.root().project().production_tracker_client().ICON
        except AttributeError:
            pass


class RemoveTask(SmksAction):

    _group = flow.Parent(3)
    _tasks = flow.Parent(2)
    _task = flow.Parent()

    DEFAULT_MESSAGE = "Are you sure you want to remove this task ?"
    OK = "Don't ask ! Just remove !!"

    def allow_context(self, context):
        return isinstance(self._tasks, flow.Map)

    def needs_dialog(self):
        return False

    def run(self, button):
        if button is self.CANCEL:
            return
        group = self._group
        self._tasks.remove(self._task.name())
        return self.get_result(goto=group.oid())


class ExploreTaskAction(ExploreEditAction):

    _task = flow.Parent()

    def _get_edited_path(self, button):
        return self._task.path()


class AvailableProductTask(flow.values.ChoiceValue):

    _task = flow.Parent(2)
    _tasks = flow.Parent(3)

    def __init__(self, parent, value):
        super(AvailableProductTask, self).__init__(parent, value)
        self._types = dict()

    def choices(self):
        if not self._types:
            self._types = self._tasks.available_task_types()
        return ['-- Task Type --'] + list(self._types.keys())

    def get_type(self):
        try:
            return self._types[self.get()]
        except KeyError:
            return next(iter(self._types.values()))


class ChangeTaskTypeAction(SmksAction):

    _tasks = flow.Parent(2)
    _task = flow.Parent()

    type = flow.Param('', AvailableProductTask)

    USER_RESTRICTION = UserType.TECH
    DEFAULT_MESSAGE = "Change type to:"

    def run(self, button):
        tasks = self._tasks
        self._tasks.change_type(self._task.name(), self.type.get_type())
        return self.get_result(goto=tasks.oid())


class TagsValue(SmksValue):

    _task = flow.Parent()
    _tasks = flow.Parent(2)  # Tasks

    def _fill_ui(self, ui):
        super(TagsValue, self)._fill_ui(ui)
        ui["presets"] = self._tasks.available_tags()


class Task(SmksObject, FolderMixin):
    """
    Task base class. A task represent something to do by a user and has a status to
    notify the current state of the work.
    A task has also a tag which can be used by the parent to index it
    To do so, the parent should have these methods
     * register_task_tags(self, task, tags) callback when some tags has been added
     * unregister_task_tags(self, task, tags) callback when some tags has been removed
    """

    DEFAULT_ORDER = 100

    TYPENAME = "Standard"

    _parent = flow.Parent()

    _thumbnail = flow.Child(TaskThumbnail)

    status = flow.Param(TaskStatusValue.default(), TaskStatusValue).ui(hidden=True)
    explore = flow.Child(ExploreTaskAction).ui(hidden=True)
    head = flow.Computed().ui(editor='label', label="")
    assigned = flow.Child(AssignedUser).ui(hidden=True)

    _order = flow.Param(0)
    # _comment = flow.Param("").ui(editor="textarea")  # not used for now

    with flow.group("Prod Tracker"):
        open_prod_tracker = flow.Child(OpenProdTracker).ui(hidden=True)  # Hidden by default
        _sync_with_prod_tracker = flow.Child(UpdateFromProdTracker).ui(hidden=True)   # Hidden by default
        # planning = flow.Child(Planning)  # not used for now
        _prod_tracker_id = flow.Param(0)

    with flow.group("Admin"):
        change_type = flow.Child(ChangeTaskTypeAction)
        remove_task = flow.Child(RemoveTask).ui(hidden=True)

    with flow.group("Properties"):
        tags = flow.Param([], TagsValue).watched().ui(editor='tags')

    def update_from_prod_tracker(self):
        """
        Disable until we remade UX Kabaret
        :return:
        """
        # self.status.update_from_prod_tracker()
        # self.assigned.update_from_prod_tracker()
        pass

    def compute_child_value(self, child_value):
        if child_value is self.head:
            head = ["<table width=\"100%\">"]
            thumb = self.get_thumbnail_path()
            if os.path.isfile(thumb):
                head.append("<tr><td valign=middle>"
                            "<img src=\"%s\" height=100></img>"
                            "</td></tr>" % thumb)
            head.append(
                "<tr><td valign=middle><font style=\"font-size:16px\">%s</font></td>"
                "<td valign=middle align=right>%s</td></tr>" % (self.title(), self.path())
            )
            head.append("<tr><td>"
                        "<font style=\"font-size:14px; margin-left:50px\" color='%s'>%s</font>"
                        "</td></tr>" %
                        (self.status.get_status_color(), self.status.get() or "No Status"))

            # comment = self._comment.get()
            # if comment:
            #     head.append("<tr><td><font style=\"font-size:12px\">%s</font></td></tr>" % comment)
            head.append("</table>")
            self.head.set('\n'.join(head))
        else:
            return super(Task, self).compute_child_value(child_value)

    def child_value_changed(self, child_value, *args, **kwargs):
        """
        *args and **kwargs are here to be compatible with both original Kabaret Value
        and Smks version of Value. The new version give old and the new value set
        """
        if child_value is self.tags:
            old_value = set(kwargs.get("old_value") or args[0])
            new_value = set(kwargs.get("new_value") or args[1])
            obsolete_tags = old_value - new_value
            new_tags = new_value - old_value
            if hasattr(self._parent, "unregister_task_tags") and obsolete_tags:
                self._parent.unregister_task_tags(self, list(obsolete_tags))
            if hasattr(self._parent, "register_task_tags") and new_tags:
                self._parent.register_task_tags(self, list(new_tags))
        else:
            return super(Task, self).child_value_changed(child_value)

    def get_environment_namespace(self):
        return 'Default'

    def available_users(self):
        """
        :return: a dict of (name, user_object) for each assignable user
        """
        return self.root().project().team.users()

    def title(self):
        from smks_studio.utils.python.string import titlelized
        return titlelized(self.name())

    def files_prefix(self):
        return ''

    def get_context_node(self):
        return self

    def get_thumbnail_object(self):
        return self._thumbnail

    def get_thumbnail_path(self):
        return ""

    def get_task_duration(self):
        return self.planning.duration.get()

    def get_additional_status(self):
        return []

    def task_order(self):
        return self._order.get() or self.DEFAULT_ORDER

    def get_icon_ref(self):
        status_to_icon = {
            STATUS_TODO: self.ICON,
            STATUS_WIP: self.ICON,
            STATUS_DONE: ("icons.status", "DONE"),
            STATUS_CANCELLED: ("icons.status", "OOP"),
        }
        return status_to_icon.get(self.status.get())

    def is_ready(self):
        return self.status.get() == STATUS_TODO

    def is_alive(self):
        return self.status.get() in (STATUS_WIP,)

    def is_done(self):
        return self.status.get() == STATUS_DONE

    def is_cancelled(self):
        return self.status.get() == STATUS_CANCELLED

    def available_user_names(self):
        raise NotImplementedError()

    def get_user(self, name):
        raise NotImplementedError()

    def get_settings(self):
        get_settings = find_attr_in_parents(self, "get_settings")
        if get_settings:
            return get_settings()
        raise RuntimeError("Cannot find settings! no \"get_settings\" defined !")

    def get_settings_dict(self):
        get_settings_dict = find_attr_in_parents(self, "get_settings_dict")
        if get_settings_dict:
            return get_settings_dict()
        raise RuntimeError("Cannot find settings! no \"get_settings_dict\" defined !")

    def get_outputs(self):
        """
        :return: Returns list of smks_studio.flow.supa_nexus.dpa.file.product.BaseProduct or
        smks_studio.flow.common.file.versioning.Versionable
        """
        raise NotImplementedError()

    def add_comment(self, message, status=None):
        from smks_studio.flow.common.prod_trackers import InvalidIDError
        if self._prod_tracker_id.get():
            prod_tracker = self.root().project().production_tracker_client()
            try:
                prod_tracker.post_task_comment(self._prod_tracker_id.get(), message, status=status)
            except InvalidIDError:
                print("Cannot post comment !")

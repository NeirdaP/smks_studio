import os
import logging

from kabaret import flow

from smks_kabaret.flow import SmksObject
from smks_kabaret.utils import find_attr_in_parents

from smks_studio.flow.common.user import UserType

from ..file.path import FolderMixin


TODO, WIP, DONE, CANCELLED = 'To Do', 'In Progress', 'Done', 'Cancelled'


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


class SetTodoAction(SetTaskStatusAction):
    ICON = ('icons.status', 'TODO')
    VALUE_TO_SET = TODO
    PROD_TRACKER_STATUS = "TODO"


class SetInProgressAction(SetTaskStatusAction):
    ICON = ('icons.status', 'WIP')
    VALUE_TO_SET = WIP
    PROD_TRACKER_STATUS = "WIP"


class SetDoneAction(SetTaskStatusAction):
    ICON = ('icons.status', 'DONE')
    VALUE_TO_SET = DONE
    PROD_TRACKER_STATUS = "SUP REV"


class SetCancelledAction(SetTaskStatusAction):
    ICON = ('icons.status', 'OOP')
    VALUE_TO_SET = CANCELLED
    PROD_TRACKER_STATUS = "OOP"


class TaskStatusValue(flow.values.ChoiceValue):

    _task = flow.Parent()

    TODO, WIP, DONE, CANCELLED = TODO, WIP, DONE, CANCELLED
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
        return self.COLOR[self.get()]


class Planning(SmksObject):
    USER_RESTRICTION = UserType.PROD

    start_date = flow.Param(0).ui(editor='date').watched()
    end_date = flow.Param(0).ui(editor='date').watched()
    duration = flow.SessionParam(0).watched()

    def __init__(self, parent, name):
        super(Planning, self).__init__(parent, name)
        self._updating = True
        self.duration.set(int((self.end_date.get() - self.start_date.get()) / 86400))
        self._updating = False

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


class Task(SmksObject, FolderMixin):

    TYPE = "Standard"

    _thumbnail = flow.Child(TaskThumbnail)
    status = flow.Param(TaskStatusValue.default(), TaskStatusValue).ui(hidden=True)
    head = flow.Computed().ui(editor='label', label="")
    _comment = flow.Param("").ui(editor="textarea")

    with flow.group("production"):
        planning = flow.Child(Planning)
        _prod_tracker_id = flow.Param(0)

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

    def compute_child_value(self, child_value):
        if child_value is self.head:
            head = ["<table cellspacing=10><tr>"]
            thumb = self.get_thumbnail_path()
            if os.path.isfile(thumb):
                head.append("<td valign=middle><img src=\"%s\" height=100></img></td>" % thumb)
            head.append("<td valign=middle>"
                        "<font style=\"font-size:16px\">%s</font><br/>"
                        "<font style=\"font-size:14px; margin-left:50px\" color='%s'>%s</font>"
                        "</td>" %
                        (self.title(), self.status.get_status_color(), self.status.get()))
            if self._comment.get():
                head.append("<br/><font style=\"font-size:12px\">%s</font>" %
                            (self._comment.get()))
            head.append("<br/><font style=\"font-size:12px\">%s</font>" %
                        (self.path()))
            head.append("</tr></table>")
            self.head.set('\n'.join(head))
            return
        return super(Task, self).compute_child_value(child_value)

    def get_task_duration(self):
        return self.planning.duration.get()

    def get_additional_status(self):
        return []

    def get_icon_ref(self):
        status_to_icon = {
            TODO: 'INV',
            WIP: 'WIP',
            DONE: 'DONE',
            CANCELLED: 'OOP'
        }
        icon = status_to_icon.get(self.status.get())
        if icon is None:
            return None
        return 'icons.status', icon

    def is_ready(self):
        return self.status.get() == TODO

    def is_alive(self):
        return self.status.get() in (WIP, )

    def is_done(self):
        return self.status.get() == DONE

    def is_cancelled(self):
        return self.status.get() == CANCELLED

    def available_user_names(self):
        raise NotImplementedError()

    def get_user(self, name):
        raise NotImplementedError()

    def get_settings(self):
        get_settings = find_attr_in_parents(self, "get_settings")
        if get_settings:
            return get_settings()
        return dict()

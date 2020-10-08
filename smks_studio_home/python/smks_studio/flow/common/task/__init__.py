import os

from kabaret import flow

from smks_kabaret.flow import SmksObject
from smks_kabaret.utils import find_attr_in_parents

from smks_studio.flow.common.user import UserType

from ..file.path import FolderMixin


class SetTodoAction(flow.action.ChoiceValueSetAction):
    ICON = ('icons.status', 'TODO')

    def run(self, button):
        self._choice_value.set(TaskStatusValue.TODO)
        self._choice_value.touch()


class SetInProgressAction(flow.action.ChoiceValueSetAction):
    ICON = ('icons.status', 'WIP')

    def run(self, button):
        self._choice_value.set(TaskStatusValue.WIP)


class SetDoneAction(flow.action.ChoiceValueSetAction):
    ICON = ('icons.status', 'DONE')

    def run(self, button):
        self._choice_value.set(TaskStatusValue.DONE)


class SetCancelledAction(flow.action.ChoiceValueSetAction):
    ICON = ('icons.status', 'OOP')

    def run(self, button):
        self._choice_value.set(TaskStatusValue.CANCELLED)


class TaskStatusValue(flow.values.ChoiceValue):

    _task = flow.Parent()

    TODO, WIP, DONE, CANCELLED = 'To Do', 'In Progress', 'Done', 'Cancelled'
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


class Task(SmksObject, FolderMixin):

    TYPE = "Standard"

    _thumbnail = flow.Computed().ui(label='').ui(editor='thumbnail', editable=True, height=100)
    status = flow.Param(TaskStatusValue.default(), TaskStatusValue).ui(hidden=True)
    head = flow.Computed().ui(editor='label', label="")
    _comment = flow.Param("").ui(editor="textarea")
    thumbnail_path = flow.Param("P:\\DEV\\NewPipeTest").ui(hidden=True)
    planning = flow.Child(Planning)

    def title(self):
        from smks_studio.utils.python.string import titlelized
        return titlelized(self.name())

    def compute_child_value(self, child_value):
        if child_value is self.head:
            head = ["<div>"]
            thumb = self.thumbnail_path.get()
            if os.path.isfile(thumb):
                head.append("<img src=\"%s\" float='left'></img>" % thumb)
            head.append("<font style=\"font-size:16px\">%s</font>" % self.title())
            head.append("</div>")
            head.append("<div><font style=\"font-size:14px\">Status: <font color='%s'>%s</font></font></div>" %
                        (self.status.get_status_color(), self.status.get()))
            if self._comment.get():
                head.append("<p><font style=\"font-size:12px\">%s</font></p>" %
                            (self._comment.get()))
            head.append("<p><font style=\"font-size:12px\">%s</font></p>" %
                        (self.path()))
            self.head.set('\n'.join(head))
            return
        if child_value == self._thumbnail:
            self._thumbnail.set(self._get_thumbnail_path())
            return
        return super(Task, self).compute_child_value(child_value)

    def _get_thumbnail_path(self):
        import tempfile

        path = self.thumbnail_path.get()
        if path:
            if os.path.isfile(path) or path.endswith(".png"):
                return path
            if not os.path.isdir(path):
                os.makedirs(path)
        tmpfile = tempfile.NamedTemporaryFile(prefix=self.name(), suffix='_thumbnail.png', dir=path or None)
        self.thumbnail_path.set(tmpfile.name)
        return self.thumbnail_path.get()

    def get_task_duration(self):
        return self.planning.duration.get()

    def get_additional_status(self):
        return []

    def get_icon_ref(self):
        status_to_icon = {
            TaskStatusValue.TODO: 'INV',
            TaskStatusValue.WIP: 'WIP',
            TaskStatusValue.DONE: 'DONE',
            TaskStatusValue.CANCELLED: 'OOP'
        }
        icon = status_to_icon.get(self.status.get())
        if icon is None:
            return None
        return 'icons.status', icon

    def is_ready(self):
        return self.status.get() == TaskStatusValue.TODO

    def is_alive(self):
        return self.status.get() in (TaskStatusValue.WIP, )

    def is_done(self):
        return self.status.get() == TaskStatusValue.DONE

    def is_cancelled(self):
        return self.status.get() == TaskStatusValue.CANCELLED

    def available_user_names(self):
        raise NotImplementedError()

    def get_user(self, name):
        raise NotImplementedError()

    def get_settings(self):
        get_settings = find_attr_in_parents(self, "get_settings")
        if get_settings:
            return get_settings()
        return dict()

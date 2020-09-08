import os

from kabaret import flow

from smks_kabaret.flow import SmksObject

from ..file.path import FolderMixin


class SetTodoAction(flow.action.ChoiceValueSetAction):
    ICON = ('icons.status', 'TODO')

    def run(self, button):
        self._choice_value.set(TaskStatusValue.TODO)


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


class Task(SmksObject, FolderMixin):

    TYPE = "Standard"

    _thumbnail = flow.Computed().ui(label='').ui(editor='thumbnail', editable=True, height=100)
    status = flow.Param(TaskStatusValue.default(), TaskStatusValue).ui(hidden=True)
    head = flow.Computed().ui(editor='label', label="")
    _comment = flow.Param("").ui(editor="textarea")
    thumbnail_path = flow.Param("P:\\DEV\\NewPipeTest").ui(hidden=True)

    with flow.group("Planning"):
        start = flow.Param(0, flow.values.IntValue).ui(editor='date', hidden=True)
        duration = flow.Computed().ui(label="Duration (in days)", hidden=True)

    def __init__(self, parent, name):
        super(Task, self).__init__(parent, name)

    def title(self):
        from smks_studio.utils.python.string import titlelized
        return titlelized(self.name())

    def compute_child_value(self, child_value):
        if child_value is self.head:
            head = ["<div>"]
            thumb = self.thumbnail_path.get()
            if os.path.isfile(thumb):
                head.append("<img src=\"%s\" float='left'></img>" % thumb)
            head.append("<font style=\"font-size:20px\">%s</font>" % self.title())
            head.append("</div>")
            head.append("<div><font style=\"font-size:16px\">Status: <font color='%s'>%s</font></font></div>" %
                        (self.status.get_status_color(), self.status.get()))
            head.append("<p><font style=\"font-size:14px\">%s</font></p>" %
                        (self._comment.get()))
            self.head.set('\n'.join(head))
            return
        if child_value == self.duration:
            self.duration.set(self.get_duration())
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

    def get_duration(self):
        raise NotImplementedError()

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

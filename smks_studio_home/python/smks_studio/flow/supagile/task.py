

from kabaret import flow
from . import activity

class _CreateTaskSetTitlePresetAction(flow.Action):

    TITLE = None  # subclass must specify...

    _title = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._title.set(self.TITLE)


class TitlePreset_Proto(_CreateTaskSetTitlePresetAction):

    TITLE = 'Prototyping'


class TitlePreset_Imp(_CreateTaskSetTitlePresetAction):

    TITLE = 'Implementation'

class TitlePreset_Testing(_CreateTaskSetTitlePresetAction):

    TITLE = 'Testing'

class TitlePreset_Correct(_CreateTaskSetTitlePresetAction):

    TITLE = 'Corrections'

class TitlePreset_Release(_CreateTaskSetTitlePresetAction):

    TITLE = 'Release'


class CreateTaskTitleValue(flow.values.Value):

    prototyping = flow.Child(TitlePreset_Proto)
    implementation = flow.Child(TitlePreset_Imp)
    testing = flow.Child(TitlePreset_Testing)
    corrections = flow.Child(TitlePreset_Correct)
    release = flow.Child(TitlePreset_Release)


class CreateTaskAction(flow.Action):

    _tasks = flow.Parent()

    title = flow.Param('', CreateTaskTitleValue)
    you_are_the_dev = flow.BoolParam(False)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Add and Edit', 'Add and Add more...']

    def run(self, button):
        title = self.title.get().strip()
        task = self._tasks.create_task(title, self.you_are_the_dev.get())
        task.card.touch() # update the card in cards map (#Tasks columns)

        if button.endswith('more...'):
            self.title.set('')
            return self.get_result(close=False)
        else:
            return self.get_result(goto=task.oid())


class SetStatusAction(flow.action.ChoiceValueSetAction):

    _task = flow.Parent(2)

    def run(self, button):
        super(SetStatusAction, self).run(button)
        self._task.touch() # ensure card's Tasks map show the change

class SetTodoAction(SetStatusAction):
    ICON = ('icons.status', 'INV')
    VALUE_TO_SET = 'To do'


class SetInProgressAction(SetStatusAction):
    ICON = ('icons.status', 'WIP')
    VALUE_TO_SET = 'In Progress'


class SetDoneAction(SetStatusAction):
    ICON = ('icons.status', 'DONE')
    VALUE_TO_SET = 'Done'


class SetCancelledAction(SetStatusAction):
    ICON = ('icons.status', 'OOP')
    VALUE_TO_SET = 'Cancelled'


class TaskStatusValue(flow.values.ChoiceValue):

    CHOICES = ['To do', 'In Progress', 'Done', 'Cancelled']

    to_do = flow.Child(SetTodoAction)
    in_progress = flow.Child(SetInProgressAction)
    done = flow.Child(SetDoneAction)
    cancelled = flow.Child(SetCancelledAction)

    @classmethod
    def default(cls):
        return cls.CHOICES[0]

class TakeTaskAction(flow.Action):

    _task = flow.Parent()

    def needs_dialog(self):
        return self._task.dev.get() and True or False

    def get_buttons(self):
        self.message.set('Take task from %s ?'%(self._task.dev.get()))
        return ['Yes, I\'m better !']

    def run(self, button):
        login = self.root().project().admin.team.get_current_user_login()
        self._task.dev.set(login)
        self._task.touch()

class Task(flow.Object):

    card = flow.Parent(2)

    title = flow.Param().watched()
    status = flow.Param(TaskStatusValue.default(), TaskStatusValue).watched()
    creator = flow.Param().ui(editable=False).watched()
    dev = flow.Param().ui(editable=False).watched()
    comments = flow.Param().ui(editor='textarea').watched()

    take_task = flow.Child(TakeTaskAction).ui(group='Manage')

    activity = flow.Child(activity.ActivityLog).ui(hidden=True)

    def to_dict(self):
        return dict(
            title=self.title.get(),
            status=self.status.get(),
            creator=self.creator.get(),
            dev=self.dev.get(),
            comments = self.comments.get(),
            activity=self.activity.to_list(),
        )

    def get_activity_followers(self):
        logins = [self.dev.get()]+self.card.get_activity_followers()
        return [ l for l in logins if l ]

    def log_activity(self, event_type, description):
        users_to_mail = self.get_activity_followers()
        self.activity.log_event(self, event_type, description, users_to_mail)

    def child_value_changed(self, child_value):
        event_type = 'Edit'
        current_login = self.root().project().admin.team.get_current_user_login()
        description = 'The %s of the task %r was changed to %r by %s'%(
            child_value.name(),
            self.oid()+' (%s)'%self.title.get(),
            child_value.get(),
            current_login,
        )
        self.log_activity(event_type, description)

    def is_done(self):
        return self.status.get() in ('Done', 'Cancelled')

    def get_icon_ref(self):
        status_to_icon = {
            'To do' : 'INV',
            'In Progress' : 'WIP',
            'Done' : 'DONE',
            'Cancelled' : 'OOP'
        }
        icon = status_to_icon.get(self.status.get())
        if icon is None:
            return None
        return ('icons.status', icon)

class Tasks(flow.Map):

    _last_task_id = flow.IntParam()
    _card = flow.Parent()

    add_task = flow.Child(CreateTaskAction)

    @classmethod
    def mapped_type(cls):
        return Task

    def columns(self):
        return ['Title', 'Status', 'Dev']

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Title=item.title.get(),
            Status=item.status.get(),
            Dev=item.dev.get() or '',
        ))

    def _fill_row_style(self, style, item, row):
        style['icon'] = item.get_icon_ref()

    def make_unique_task_id(self):
        last_id = self._last_task_id.get()
        self._last_task_id.incr()
        next_id = self._last_task_id.get()
        if next_id-1 > last_id:
            return self.make_unique_task_id()
        return next_id

    def create_task(self, title, current_user_is_dev):
        task_id = self.make_unique_task_id()
        task = self.add('T%i'%(task_id,))

        task.title.set(title)
        creator = self.root().project().admin.team.get_current_user_login()
        task.creator.set(creator)

        if current_user_is_dev:
            task.dev.set(creator)

        return task

    def get_done_count(self):
        return len([ t for t in self.mapped_items() if t.is_done() ])

    def summary(self):
        count = len(self)
        if not count:
            return 'No task yet...'
        return 'Done %i/%i' % (self.get_done_count(), count)

    def to_list(self):
        l = []
        for task in self.mapped_items():
            l.append(task.to_dict())
        return l

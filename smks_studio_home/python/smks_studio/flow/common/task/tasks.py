from kabaret import flow

from . import Task


class TaskTypes(flow.values.ChoiceValue):

    _add_action = flow.Parent(2)

    def __init__(self, parent, name):
        super(TaskTypes, self).__init__(parent, name)
        self.types = {}

    def choices(self):
        if not self.types:
            self.types = self._add_action.get_tasks().available_task_types()
        choices = list(self.types.keys())
        try:
            self.set(choices[0])
        except IndexError:
            pass
        return choices

    def get_task_type(self):
        return self.types[self.get()]


class AddTask(flow.Action):

    _parent = flow.Parent()

    CANCEL, OK = "Cancel", "Add"

    task_type = flow.Param("", TaskTypes)
    task_name = flow.Param("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Add a task:")
        return [self.CANCEL, self.OK]

    def get_tasks(self):
        return self._parent.get_tasks()

    def run(self, button):
        if button == self.OK:
            tasks = self.get_tasks()
            if self.task_name.get():
                if tasks.has_mapped_name(self.task_name.get()):
                    self.message.set("<font color='orange'>%r already exists</font>" % self.task_name.get())
                    return self.get_result(close=False)
                tasks.add(self.task_name.get(), self.task_type.get_task_type())
                tasks.touch()
            else:
                self.message.set("<font color='red'>Please set a name</font>")
                return self.get_result(close=False)
        return self.get_result()


class Tasks(flow.Map):

    _parent = flow.Parent()
    _tasks_group = flow.Parent(2)

    @classmethod
    def mapped_type(cls):
        return Task

    def _get_mapped_item_type(self, mapped_name):
        '''
        Returns the type of the given mapped item.
        NB: The GUI assumes that the returned type is a subclass
        of mapped_type().

        '''
        object_qualified_type_name = self._mapped_types.get_key(mapped_name)
        try:
            object_type = self._mng.qualified_type_name_to_type(
                object_qualified_type_name
            )
        except ImportError:
            try:
                mapped_type = self._tasks_group.tasks_type()
            except AttributeError:
                mapped_type = self.mapped_type()
            object_type = mapped_type
        return object_type

    def columns(self):
        return ['Title', 'Type', 'Status']

    def _fill_row_cells(self, row, task):
        row.update(dict(
            Title=task.name(),
            Type=task.TYPE,
            Status=task.status.get(),
        ))

    def _fill_row_style(self, style, task, row):
        style['icon'] = task.get_icon_ref()

    def available_task_types(self):
        return self._parent.available_task_types()

    def add(self, name, object_type=None):
        task = super(Tasks, self).add(name.replace(' ', '_'), object_type)
        task.title.set(name)
        return task


class TasksGroup(flow.Object):

    tasks = flow.Child(Tasks).ui(columns_width=(20, 10, 10, 20), auto_fit=False)
    add_task = flow.Child(AddTask)

    def get_tasks(self):
        return self.tasks

    def available_task_types(self):
        from smks_studio.flow.common.task.user_task import UserTask

        return {
            "Standard Task": UserTask,
            "Standard Tasks Group": TasksGroupTask,
        }

    def tasks_type(self):
        return list(self.available_task_types().values())[0]

    def available_user_names(self):
        raise NotImplementedError()

    def get_user(self, name):
        raise NotImplementedError()


class TasksGroupTask(Task):

    TYPE = "Group"

    tasks = flow.Child(Tasks).ui(columns_width=(20, 10, 10, 20), auto_fit=False)
    add_task = flow.Child(AddTask)

    def get_tasks(self):
        return self.tasks

    def get_duration(self):
        _max = 0
        for task in self.tasks.mapped_items():
            _max = max(_max, task.start.get() + task.get_duration())
        return _max

    def available_task_types(self):
        from smks_studio.flow.common.task.user_task import UserTask

        return {
            "Standard Task": UserTask,
            "Standard Tasks Group": TasksGroupTask,
        }

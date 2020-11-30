from kabaret import flow

from smks_kabaret.values.map import MapOfRefs

from . import Task


class ToggleHideDoneAction(flow.Action):

    _todo = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._todo.done_are_hidden.set(not self._todo.done_are_hidden.get())
        self._todo.done_are_hidden.touch()
        self._todo.touch()


class TodoList(MapOfRefs):
    _parent = flow.Parent()

    done_are_hidden = flow.Param(True).ui(editor="bool", hidden=True)
    toggle_hide_done = flow.Child(ToggleHideDoneAction)

    @classmethod
    def ref_target_type(cls):
        return flow.Object

    def __init__(self, parent, name):
        super(TodoList, self).__init__(parent, name)
        self.tasks = {}

    def columns(self):
        return ['Title', 'Type', 'Status']

    def _fill_row_cells(self, row, item):
        object = item.get()
        if isinstance(object, Task):
            row.update(dict(
                Title=object.title.get(),
                Type=object.TYPENAME,
                Status=object.status.get(),
            ))
        else:
            row.update(dict(
                Title=object.name().title(),
                Type=object.__class__.__name__
            ))
            try:
                row["Status"] = object.status.get()
            except AttributeError:
                pass

    def _fill_row_style(self, style, item, row):
        style['icon'] = item.get().get_icon_ref()

    def add_task(self, task):
        self.add_ref(task)

    def remove_task(self, task):
        self.remove_ref(task)

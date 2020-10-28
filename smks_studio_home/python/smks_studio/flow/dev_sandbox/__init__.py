import getpass

from kabaret import flow


class AnAction(flow.Action):

    _parent = flow.Parent()

    def allow_context(self, context):
        return getpass.getuser() in ("admin", "firegreen", )

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("This is an action:")
        return ["Cancel", "Ok"]

    def run(self, button):
        if button == "Cancel":
            return
        self.message.set("Hello %r" % self._parent.your_name.get())
        return self.get_result(close=False)


class SubObject(flow.Object):
    a_label = flow.Label("Sub page")
    your_name = flow.Computed()
    new_param = flow.Param()
    an_action = flow.Child(AnAction)

    def compute_child_value(self, child_value):
        if child_value is self.your_name:
            self.your_name.set(getpass.getuser())


class AddChildAction(flow.Action):

    _parent = flow.Parent()
    child_name = flow.Param("child01")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ["Add"]

    def run(self, button):
        new_child = self._parent.add(self.child_name.get())
        self._parent.touch()
        return self.get_result(goto=new_child.oid())


class ChildrenMap(flow.Map):

    add_child = flow.Child(AddChildAction)

    @classmethod
    def mapped_type(cls):
        return SubObject


class SandboxProject(flow.Object):

    a_label = flow.Label("Welcome")
    a_param = flow.Param("Yolo").ui(editor="textarea")

    a_child = flow.Child(SubObject)

    children_map = flow.Child(ChildrenMap)

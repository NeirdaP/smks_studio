import getpass

from kabaret import flow
#
#
# class AnAction(flow.Action):
#
#     _parent = flow.Parent()
#
#     def allow_context(self, context):
#         return getpass.getuser() in ("admin", "firegreen", )
#
#     def needs_dialog(self):
#         return True
#
#     def get_buttons(self):
#         self.message.set("This is an action:")
#         return ["Cancel", "Ok"]
#
#     def run(self, button):
#         if button == "Cancel":
#             return
#         self.message.set("Hello %r" % self._parent.your_name.get())
#         return self.get_result(close=False)
#
#
# class SubObject(flow.Object):
#     a_label = flow.Label("Sub page")
#     your_name = flow.Computed()
#     new_param = flow.Param()
#     an_action = flow.Child(AnAction)
#
#     def compute_child_value(self, child_value):
#         if child_value is self.your_name:
#             self.your_name.set(getpass.getuser())
#
#
# class AddChildAction(flow.Action):
#
#     _parent = flow.Parent()
#     child_name = flow.Param("child01")
#
#     def needs_dialog(self):
#         return True
#
#     def get_buttons(self):
#         return ["Add"]
#
#     def run(self, button):
#         new_child = self._parent.add(self.child_name.get())
#         self._parent.touch()
#         return self.get_result(goto=new_child.oid())
#
#
# class ChildrenMap(flow.Map):
#
#     add_child = flow.Child(AddChildAction)
#
#     @classmethod
#     def mapped_type(cls):
#         return SubObject
#

class CreateFileAction(flow.Action):

    file_name = flow.Param("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Create a new file:")
        return ["CANCEL", "OK"]

    def run(self, button):
        import os
        if button == "CANCEL":
            return

        with open(os.path.join(r"E:\system\profiles\firegreen\Desktop", self.file_name.get()), 'w'):
            pass


class FirstChild(flow.Object):

    yolo2 = flow.Computed()
    create_file = flow.Child(CreateFileAction)
    _project = flow.Parent()

    def compute_child_value(self, child_value):
        if child_value is self.yolo2:
            self.yolo2.set(self._project.yolo.get() + " for child")


class ChildrenMap(flow.DynamicMap):

    @classmethod
    def mapped_type(cls):
        return FirstChild

    def mapped_names(self, page_num=0, page_size=None):
        return ["Child1", "Child2"]


class SandboxProject(flow.Object):

    yolo = flow.Param("").ui(editor="textarea")
    first_child = flow.Child(FirstChild)
    children = flow.Child(ChildrenMap)

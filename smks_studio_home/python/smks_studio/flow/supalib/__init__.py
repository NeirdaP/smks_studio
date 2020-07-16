"""
Supalib flow
List of Assets divided by categories (MODEL, ACTOR, IMAGE, SHADER...)
"""

import os
import getpass

import kabaret.flow as flow

# icons
from smks_studio.resources import status as _, flow as __, gui as ___
from .browser import Libraries


class ChangeLibraryPath(flow.Action):
    _lib = flow.Parent()

    new_path = flow.Param("")

    CANCEL, OK = 'Cancel', 'Let me change this library !'

    def allow_context(self, context):
        return getpass.getuser() in ('firegreen', 'dee', 'max', 'zwib')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("You are about to change the path of this library. Are you sure to do this ?")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not os.path.isdir(self.new_path.get()):
            self.message.set("<font color=orange style='font-weight:bold'>%r is not a valid direcotry !</font>")
            return self.get_result(close=False)
        self._lib.path.set(self.new_path.get())
        self._lib.update_libraries_path()


class SupalibProject(flow.Object):
    """
    Supalib Project
    .. seealso:: :py:class:`smks_studio.flow.supalib.browser.Libraries`
    """

    path = flow.Param('UNDEFINED').ui(editable=False).ui(watched=True)
    change_library_path = flow.Child(ChangeLibraryPath)

    libraries = flow.Child(Libraries)

    def __init__(self, *args, **kwargs):
        from kabaret.app.ui.gui.widgets.editors import editor_factory
        from .browser.completion_editor import CompletionEditor

        super(SupalibProject, self).__init__(*args, **kwargs)
        editor_factory().register_editor_type(CompletionEditor)

    def child_value_changed(self, child_value):
        if child_value is self.path:
            self.update_libraries_path()

    def update_libraries_path(self):
        for library in self.libraries.mapped_items():
            library.path.set(self.path.get())

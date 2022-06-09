# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
import os
import re

import six

from kabaret import flow

CAP_MATCHER = re.compile('[A-Z][^A-Z]*')


def indexed_relation(relation, index):
    relation.index = index
    return relation


class HelpAction(flow.Action):
    ICON = 'help'

    _parent = flow.Parent()

    def allow_context(self, context):
        if context and 'sub' in context.rsplit('.', 1)[-1]:
            return False
        try:
            if self._parent.HELP_LINK is not None:
                return True
        except AttributeError:
            return False
        else:
            return False  # bool(self._parent.__doc__)

    def doc_link(self):
        class_ = self._parent.__class__
        return "https://smks.gitlab.io/smks_studio/%s/.%s.html" % \
                                (class_.__module__.replace('.', '/'), class_.__name__)

    def _fill_ui(self, ui):
        super(HelpAction, self)._fill_ui(ui)
        if ui.get("tooltip") is None:
            if self._parent.HELP_LINK is not None:
                ui["tooltip"] = self._parent.HELP_LINK
            elif self._parent.__doc__:
                ui["tooltip"] = self.doc_link()

    def needs_dialog(self):
        return False

    def run(self, button):
        if self._parent.HELP_LINK is not None:
            os.startfile(self._parent.HELP_LINK)
        elif self._parent.__doc__:
            os.startfile(self.doc_link())


class EditMonkeyPatch(flow.Action):
    """
    Modify Workflow/Dataflow by adding code to Kabaret
    """

    ICON = 'monkey_patch'
    SEPARATOR = '\n\n\n# Code Start\n'
    HELP_LINK = "https://smks.gitlab.io/smks_studio/smks_studio/flow/organ/project/monkey_patch.html"

    _object = flow.Parent()

    help__ = indexed_relation(flow.Child(HelpAction), 1).ui(label="Help")

    code = flow.Param("").ui(editor="textarea")

    CANCEL, EDIT, OK = "Cancel", "Edit", "Patch !"

    def __init__(self, parent, name):
        super(EditMonkeyPatch, self).__init__(parent, name)
        self._temp_script = ''
        self._process = None
        self._watch_thread = None

    def _fill_ui(self, ui):
        ui["tooltip"] = self.__doc__

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return False
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.TD)

    def needs_dialog(self):
        return True

    def run_script_editor(self):
        import subprocess
        import threading

        from smks_studio.flow.common.action.edit_action import SublimeTextEditor
        editor = SublimeTextEditor.get_default_executable()

        if self._process and self._process.poll() is None:
            subprocess.Popen([editor, self._temp_script])
            return

        if self._watch_thread:
            self._watch_thread.join()
        _process = subprocess.Popen([editor, "-w", self._temp_script])
        self._process = _process
        self._watch_thread = threading.Thread(target=self.watch_process)
        self._watch_thread.start()

    def stop_process(self):
        import subprocess

        from smks_studio.flow.common.action.edit_action import SublimeTextEditor
        editor = SublimeTextEditor.get_default_executable()

        if self._process and self._process.poll() is None:
            subprocess.Popen([editor, "--command", "openInCurrentTab %s" % self._temp_script]).wait()
            subprocess.Popen([editor, "--command", "close"]).wait()
            self._process = None
            self._watch_thread.join()

    def watch_process(self):
        import time
        from smks_studio.flow.common.file import file_modification_date
        last_update = file_modification_date(self._temp_script)

        while self._process and self._process.poll() is None:
            update = file_modification_date(self._temp_script)
            if update > last_update + 0.5:
                last_update = update
                self.update_code_from_editor()
            time.sleep(1)

        if file_modification_date(self._temp_script) > last_update + 0.5:
            self.update_code_from_editor()
        self._process = None

    def update_code_from_editor(self):
        with open(self._temp_script) as fd:
            code = fd.read().split(self.SEPARATOR, 1)[-1]
        self.code.set(code)
        return code

    def get_buttons(self):
        import tempfile

        patch = self.root().project().get_object_monkey_patch(self._object)
        self.code.set(patch)

        if not self._process:
            if not patch:
                patch = 'print ("%s say \\"Yolo World\\"" % self.oid())'
            script_file = tempfile.NamedTemporaryFile('w', suffix='.py', delete=False)
            with open(os.path.join(os.path.dirname(__file__), "monkey_patch_example.py")) as example:
                script_file.write('"""\n\tExample:\n%s\n"""\n%s%s' % (example.read(), self.SEPARATOR, patch))
            script_file.close()
            self._temp_script = script_file.name
            self.run_script_editor()

        return [self.CANCEL, self.EDIT, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return

        if button is self.EDIT:
            self.run_script_editor()
            return self.get_result(close=False)

        if self._process:
            code = self.update_code_from_editor()
        else:
            code = self.code.get()

        try:
            _locals = locals()
            _locals["self"] = self._object
            six.exec_(code, globals(), _locals)
        except Exception as e:
            import traceback
            logging.getLogger("kabaret.smks_kabaret").error(traceback.format_exc())
            return self.get_result(close=False)
        else:
            self.root().project().set_object_monkey_patch(self._object, code)
            if self._watch_thread:
                self.stop_process()
            os.remove(self._temp_script)
            self._temp_script = ''
# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os

import kabaret.flow as flow

from .file import PushAction, PullAction, File

from smks_studio.flow.common.action.after_effects import AfterEffectsEdit


class AfterEffectsScript(File):
    ICON = 'after_effects'

    task = flow.Parent()

    with flow.group('Local Mode'):
        pull_action = flow.Child(PullAction).ui(label="Pull to Local")
        push_action = flow.Child(PushAction).ui(label="Push to Server")

    edit = flow.Child(AfterEffectsEdit).ui(hidden=True)

    SEQ_MATCHER = None

    def get_edit_action(self):
        return self.edit

    def path_extension(self):
        return 'aep'

    def main_comp_name(self):
        name = self.path_basename().replace(self.path_extension(), '')
        return name

    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        dirname = os.path.dirname(dirname)
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

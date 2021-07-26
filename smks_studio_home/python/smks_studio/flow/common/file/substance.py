# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import
# lib imports

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.substance import SubstanceEdit
from smks_studio.flow.common.file.file import File


class InitializeCommonResourceAction(flow.Action):

    ICON = 'build'

    _common_resource_scene = flow.Parent()
    _common_resource = flow.Parent(2)

    DEFAULT_MESSAGE = 'Initialize:'
    CANCEL, OK = 'Cancel', 'Initialize'

    def get_buttons(self):
        scene = self._common_resource_scene
        path = scene.path()
        self.message.set("Initialize %r" % path)
        return [self.CANCEL, self.OK]

    def run(self, button):
        import shutil
        import os

        if button is self.CANCEL:
            return

        scene = self._common_resource_scene
        path = scene.path()
        file_name = path.split('\\')[-1]

        shutil.copy2(
            r"P:\COMMON_RESOURCES\{0}".format(file_name),
            r"{0}\{1}".format(os.path.dirname(path), file_name)
        )


class SubstanceProject(File):
    ICON = 'substance'

    open = flow.Child(SubstanceEdit).ui(hidden=True)

    def path_extension(self):
        return 'spp'


class SubstanceCommonProject(SubstanceProject):
    ICON = 'substance'

    init_lookdev = flow.Child(InitializeCommonResourceAction).ui(label='Initialize from base')

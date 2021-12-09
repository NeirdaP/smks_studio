# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from __future__ import absolute_import
# lib imports

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.common_resources_file import InitializeCommonResourceAction
from smks_studio.flow.common.action.substance import SubstanceEdit
from smks_studio.flow.common.file.file import File


class SubstanceProject(File):
    ICON = 'substance'

    open = flow.Child(SubstanceEdit).ui(hidden=True)

    def path_extension(self):
        return 'spp'


class SubstanceCommonProject(SubstanceProject):
    """
    Common resources for Substance type files
    """
    ICON = 'substance'

    init_resource = flow.Child(InitializeCommonResourceAction).ui(label='Initialize from base')

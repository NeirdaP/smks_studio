# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.file.substance import SubstanceProject

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


class SubstanceWork(Work):

    def _injection_provider(self, slot_name, default_type):
        return SubstanceProject


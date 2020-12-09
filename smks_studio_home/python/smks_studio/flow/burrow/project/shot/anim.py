# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.supa_nexus.dpa.file.input import VersionableInput, Inputs
from smks_studio.flow.supa_nexus.dpa.file.product import Product

from smks_studio.flow.common.file.maya import MayaBinaryScene
from smks_studio.flow.common.file.file import File

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct

from smks_studio.flow.burrow.work_files.maya import BuildMayaWorkJob

from .shot_task import ShotProductTask
from ...work_files.maya.anim import MayaAnimWork


class MayaAnimBaked(MayaAlembicBaked):
    FAMILY = 'AnimBaked'


class AnimTask(ShotProductTask):
    TYPENAME = 'Setup'
    ICON = 'setup'

    _shot = flow.Parent()

    def __init__(self, parent, name):
        super(AnimTask, self).__init__(parent, name)
        for item in self._shot.casting.mapped_items():
            asset = item.asset.get()
            # TODO:
            # self.inputs.add_actor()

    def available_work_types(self):
        return [MayaAnimWork]

    def get_default_work_type(self, for_basename=''):
        return MayaAnimWork

    def available_product_types(self):
        return [MayaAnimBaked, AttributesJsonProduct]

    def get_default_product_type(self):
        return MayaAnimBaked

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from kabaret import flow

from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct

from .shot_task import ShotProductTask
from ..asset.actors import SceneDescriptionActor, MayaAnimActor, MayaAssemblyActor, MayaGPUActor, MayaLayoutActor
from ...work_files.maya import MayaWork


class MayaAnimWork(MayaWork):
    pass


class MayaAnimBaked(MayaAlembicBaked):
    FAMILY = 'AnimBaked'


class AnimTask(ShotProductTask):
    TYPENAME = 'Setup'
    ICON = 'setup'

    _shot = flow.Parent()

    @classmethod
    def enabled_casting_actor_types(cls):
        return [SceneDescriptionActor, MayaAnimActor, MayaAssemblyActor, MayaGPUActor, MayaLayoutActor]

    def available_work_types(self):
        return [MayaAnimWork]

    def get_default_work_type(self, for_basename=''):
        return MayaAnimWork

    def available_product_types(self):
        return [MayaAnimBaked, AttributesJsonProduct]

    def get_default_product_type(self):
        return MayaAnimBaked


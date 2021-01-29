# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksObject
from smks_kabaret.values.choices import SmksMultiChoice

from .shot_task import ShotProductTask
from ..asset.actors import (
    SceneDescriptionActor, BlenderActorRenderHI, BlenderActorRenderUHI, BlenderActorRenderLO, BlenderActorRenderMD
)
from ...work_files.blender import BlenderWork
from ...products.blender import BlenderProduct


class BlenderLightingWork(BlenderWork):

    _shot = flow.Parent(4)


class LightingTask(ShotProductTask):
    TYPENAME = 'Setup'
    ICON = 'setup'

    @classmethod
    def enabled_casting_actor_types(cls):
        return [SceneDescriptionActor, BlenderActorRenderHI, BlenderActorRenderUHI,
                BlenderActorRenderLO, BlenderActorRenderMD]

    def available_work_types(self):
        return [BlenderLightingWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLightingWork

    def available_product_types(self):
        return []

    def get_default_product_type(self):
        return BlenderProduct

    def allow_bab(self):
        return True

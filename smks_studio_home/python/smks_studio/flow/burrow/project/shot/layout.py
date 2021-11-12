import os
import re
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksObject
from smks_kabaret.values.choices import SmksMultiChoice

from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, ShowPlayBlastManager, CreateAdditionalBksnClientAction
)

# smks_studio.flow.organ imports
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.burrow.products.maya import MayaProduct, local_to_server_refpath
from smks_studio.flow.burrow.products.maya.blast import MayaBlastProduct
from smks_studio.flow.burrow.products.maya.baked import (
    MayaActorLayoutBaked, MayaActorAnimBaked, MayaAnimBaked
)
from smks_studio.flow.burrow.products.maya.attributes_json import (
    AttributesJsonProduct, ActorsAttributesJsonProduct,
    CameraAttributesJsonProduct, CameraDistanceJsonProduct
)
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription

from .anim import BaseAnimTask, AnimTask
from .split import SplitMirror, SplitGroup, ShowKabaretEditShotAction
from .shot_task import ShotProductTask
from ..asset.actors import SceneDescriptionActor, MayaAnimActor, MayaAssemblyActor, MayaGPUActor, MayaLayoutActor
from ...work_files.maya import MayaWork

from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import controller
from smks_studio.utils.flow_utils import ActionMirror

from ..casting.asset_actor_input import AssetActorInput
from .anim_ingest import AnimaBlastProduct
from .anim_export import (
    ExportAnimData, AnimBakeMusterGroup, BakeAssetAnimGroup, ExportAnimDataJobs,
    MayaAnimProduct, MayaPreBakeProduct
)



class LayoutTask(BaseAnimTask):
    TYPENAME = 'Layout'

    edit_shot = flow.Child(ShowKabaretEditShotAction)
    split = flow.Child(SplitMirror)

    with flow.group("Pipe Stuff"):
        split_group = flow.Child(SplitGroup)

    def available_product_types(self):
        return [MayaLayoutProduct, MayaAnimBaked, MayaBlastProduct,
                MayaSceneDescription, AttributesJsonProduct]

    def get_default_product_type(self):
        return MayaLayoutProduct

    def get_sequence_shots(self, sorted=True):
        return self._shot.get_sequence_shots(sorted)

    def on_validate(self, product):
        super(LayoutTask, self).on_validate(product)
        if isinstance(product, MayaWork):
            new_product = self.get_product_of_type(MayaLayoutProduct, create=True)
            if not new_product.main_source.get() or not os.path.isfile(new_product.file_path()):
                new_product.main_source.set(product)
                new_product.generate(force=True, do_publish=True, do_validate=True)
        if not self._shot.is_sequence() and isinstance(product, MayaLayoutProduct):
            anim_task = self.get_shot().get_task_of_type(AnimTask, create=True)
            input = anim_task.inputs.add_input_from_product(product)
            work = anim_task.get_default_work(create=True)
            work.main_source.set(input)
            if not os.path.isfile(work.file_path())\
                    or anim_task.status.get() in ("TODO", "WTS"):
                work.initialize(force=True, do_publish=True, do_validate=False)


class MayaLayoutProduct(MayaProduct):
    FAMILY = "LayoutProduct"

    def _process_scene(self, job, worker):
        super(MayaLayoutProduct, self)._process_scene(job, worker)
        self.fix_actors_paths(job, worker)
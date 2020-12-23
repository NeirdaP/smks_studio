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

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput, VersionableInput
        from smks_studio.flow.supa_nexus.dpa.file.product import Product
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        input_path = input.get_direct_read_path()
        worker.message("Input %r:%s" % (input, input_path))

        ext = os.path.splitext(input_path)[1]
        namespace = input.namespace.get()

        if isinstance(input, AssetActorInput):
            input = input.actor.get_actor()
        elif isinstance(input, ProductRefInput):
            input = input.product.get()

        if isinstance(input, Product) or isinstance(input, VersionableInput):
            if ext in ('.ma', '.mb', '.abc'):
                if os.path.abspath(input_path) != os.path.abspath(main_source_path):
                    parent = maya_utils.make_transforms('|'.join(("ASSETS", input._asset.ASSET_SHORT_TYPE, input._asset.name())))
                    maya_utils.add_reference(input_path, parent=parent, namespace=namespace)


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


# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from kabaret import flow
# smks_studio.flow.organ imports
from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.attributes_json import (
    AttributesJsonProduct
)
from smks_studio.flow.burrow.products.maya.baked import (
    MayaAnimBaked
)
from smks_studio.flow.burrow.products.maya.blast import MayaBlastProduct
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
from smks_studio.flow.burrow.project.shot.anim import BaseAnimTask, AnimTask, BaseMayaContextTools
from smks_studio.flow.burrow.project.shot.anim.split import SplitMirror, SplitGroup
from smks_studio.flow.burrow.work_files.maya import MayaWork


class ShowKabaretEditShotAction(SmksAction):

    ICON = 'edit_shot'

    _task = flow.Parent()

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.gui.edit_shot_gui import create_panel
        editor = create_panel(self._task)
        editor.show()


class ShowMayaEditShotAction(SmksAction):
    ICON = 'edit_shot'

    _work = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.gui.edit_shot_gui import create_panel
        editor = create_panel(self._work)
        editor.show()


class LayoutMayaContextTool(BaseMayaContextTools):
    ICON = 'maya_tools'

    edit_shot = flow.Child(ShowMayaEditShotAction)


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
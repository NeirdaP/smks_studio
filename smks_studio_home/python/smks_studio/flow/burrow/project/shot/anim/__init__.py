# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import logging
import os
import re

from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.product import Products

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction
from smks_kabaret.flow import SmksRelative
from smks_kabaret.flow import indexed_relation
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.burrow.products.maya import local_to_server_refpath
from smks_studio.flow.burrow.products.maya.attributes_json import (
    AttributesJsonProduct
)
from smks_studio.flow.burrow.products.maya.baked import CameraBaked, AdditionalAnimOutput, MayaActorSetBaked
from smks_studio.flow.burrow.products.maya.baked import (
    MayaActorLayoutBaked, MayaActorAnimBaked, MayaAnimBaked, MayaActorGPUBaked
)
from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
from smks_studio.flow.burrow.project.admin import SendToProdTrackerValue
from smks_studio.flow.burrow.project.asset.actors import SceneDescriptionActor
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.work_files.maya.anim import MayaAnimWork, BaseMayaAnimWork
from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, ShowPlayBlastManager
)
from smks_studio.flow.common.action.maya_client_actions import MayaSupaSaveClientAction
from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import controller
from smks_studio.flow.common.task.status import PublishTrackedTask, TaskTracker
from .anim_export import (
    AnimBakeDispatcherGroup, MayaAnimProduct, ForAfterEffectsProduct
)
from .anim_ingest import AnimaAnimBlastProduct
from ...asset import MayaLayoutActor, MayaAnimActor, MayaGPUActor
from ...set.set_dress import MayaSetActor
from ...shared.data_export import ExportData, BakeGroup, ExportDataJobs


class AnimPublishTrackedTask(PublishTrackedTask):

    def is_connected(self):
        return self._parent.task.is_connected()


class SendBlastToProdTrackerValue(SendToProdTrackerValue):
    _parent = flow.Parent()

    def _fill_ui(self, ui):
        super(SendBlastToProdTrackerValue, self)._fill_ui(ui)
        if not self._parent.status.is_connected():
            ui["hidden"] = True


class BaseAnimTask(ShotProductTask):
    TYPENAME = 'Animation'
    TASK_SHORT_TYPE = "ANM"
    DEFAULT_ENV = "Anim"
    ICON = 'anim'

    @classmethod
    def enabled_casting_actor_types(cls):
        return [MayaAnimActor, MayaLayoutActor, MayaGPUActor, MayaSetActor]

    def available_work_types(self):
        return [MayaAnimWork]

    def get_default_work_type(self, for_basename=''):
        return MayaAnimWork

    def available_product_types(self):
        return [MayaAnimBaked, MayaAnimBlastProduct, MayaSceneDescription, AttributesJsonProduct]

    def get_default_product_type(self):
        return MayaAnimBaked

    def allow_bab(self):
        return True

    def on_validate(self, product):
        super().on_validate(product)
        if isinstance(product, MayaWork):
            self.get_default_work().actors_json.build()


class AnimTaskTracker(TaskTracker):

    def tracked_task_names(self):
        prod_tracker = self.root().project().admin.production_tracker
        blocking = prod_tracker.anim_blocking_task_name.get()
        spline = prod_tracker.anim_spline_task_name.get()
        polish = prod_tracker.anim_polish_task_name.get()
        clean = prod_tracker.anim_clean_task_name.get()
        cam = prod_tracker.anim_cam_task_name.get()

        return [blocking, spline, polish, clean, cam]


class AnimProducts(Products):

    def _fill_row_cells(self, row, item):
        """
        Reimplement the default function _fill_row_cells to simplify the naming of available outputs for the user.
        Check for the presence of a naming prefix, otherwise returns the default value.
        """
        super()._fill_row_cells(row, item)

        # no file_extension for Blast
        file_extension = "." + item.file.path_extension() if item.file.path_extension() else ""

        product_name = self._task.get_default_product_name()  # ex: ProjectName_SEQ001_P001

        if not item.name().startswith(product_name):
            return

        substring = item.name()[len(product_name) + 1:]
        substring = substring[:len(substring) - len(self._task.TASK_SHORT_TYPE) - 1] # ex: _task.TASK_SHORT_TYPE = ANIM

        split_string = substring.replace("_", "-").split("-")

        if len(split_string) == 1:
            row["Name"] = split_string[0] + file_extension
            return

        row["Name"] = " ".join(split_string[0:-1]) + file_extension


class AnimTask(BaseAnimTask):
    TYPENAME = 'Animation'

    task_tracker = indexed_relation(flow.Child(AnimTaskTracker), 1)
    outputs = copy_child(BaseAnimTask.outputs, override_type = AnimProducts)  # type: SmksMap

    with flow.group("Export Stuff"):
        export_anim_data = flow.Child(ExportData)
        # muster_bake_anim_data = flow.Child(AnimBakeDispatcherGroup) # TODO: Deadline bake?
        actors_to_bake = flow.Child(BakeGroup)
        export_anim_data_jobs = flow.Child(ExportDataJobs)

    def __init__(self, parent, name):
        super(AnimTask, self).__init__(parent, name)

        anim_baked = self.products.get_product_of_type(MayaAnimBaked, strict=True)
        if anim_baked:
            self.products.remove(anim_baked.name())

    def get_default_product_type(self):
        return MayaActorAnimBaked

    def available_product_types(self):
        return [MayaActorAnimBaked, MayaAnimBlastProduct,
                CameraBaked, MayaActorGPUBaked, MayaActorSetBaked, AdditionalAnimOutput]

    def default_images_product(self):
        product = self.get_product_of_type(MayaAnimBlastProduct, strict=True)
        if product:
            read_path = product.get_direct_read_path()
            if not read_path or not os.listdir(read_path):
                return self.get_product_of_type(MayaAnimBlastProduct)
            return product
        return super(AnimTask, self).default_images_product()

    def ensure_camera_product(self, product):
        from .camera import CameraTask, MayaAnimCamWork

        camera_task = self.get_shot().get_task_of_type(CameraTask, create=True)
        file_name = "%s-CameraAnim" % self._shot.name()
        cam_work = [work for work in camera_task.works.mapped_items() if work.basename.get().startswith(file_name)]
        if not cam_work:
            cam_work = camera_task.add_work_file(file_name, MayaAnimCamWork)
        else:
            cam_work = cam_work[0]

        anim_input = camera_task.inputs.add_input_from_product(product)
        if cam_work.main_source.get() != anim_input:
            cam_work.main_source.set(anim_input)
            cam_work.initialize(force=True, do_publish=True, do_validate=True, is_anim=True).wait()

    def on_validate(self, product):
        """
        Process run when task is validate
        :param  product: object on which you process validation (work or product)
        """
        from smks_studio.flow.burrow.project.shot.shot_task import BABGroup
        if isinstance(product, BABGroup):
            return

        if isinstance(product, BaseMayaAnimWork):
            self.ensure_product_from_work(product, AdditionalAnimOutput)

        super(AnimTask, self).on_validate(product)

        self.touch()

    def send_product_to_task(self, product, task_types=None):
        for task_type in task_types:
            task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
            task.inputs.update_from_casting()

            # Add as inputs
            input = task.inputs.add_input_from_product(product)

            # write inputs attribute from product
            if isinstance(product, MayaActorAnimBaked):
                input.namespace.set(product.namespace.get())
            elif isinstance(product, MayaActorLayoutBaked):
                input.namespace.set(product.assets_linked.get())

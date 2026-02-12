# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging
import glob
import json
import tempfile
import shutil
import datetime

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksMap
from smks_kabaret.utils import copy_child
from smks_studio.flow.common.task.input import CastingInputs

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, BaseInput
from smks_studio.flow.common.action.video import ConvertVideo, ConversionPreset
from smks_studio.flow.common.file.video import Video
from smks_studio.flow.common.file.path import FileMixin, FolderMixin

from smks_studio.flow.common.task.product_task import ProductTask

from ..casting.asset_actor_input import AssetActorInput
from ..dispatcher import DispatcherTaskMixin


class ShotProductTask(ProductTask):

    _shot = flow.Parent(2)
    inputs = copy_child(ProductTask.inputs, CastingInputs).ui(show_filter=True)
    outputs = copy_child(ProductTask.outputs).ui(show_filter=True)  # type: SmksMap

    def __init__(self, parent, name):
        super(ShotProductTask, self).__init__(parent, name)
        if not self.works.mapped_names():
            work_type = self.get_default_work_type()
            if work_type:
                self.works.add('', work_type)

    def get_maya_settings(self):
        settings = self.get_settings().maya.as_dict()
        first, last = self._shot.get_montage().get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    @classmethod
    def enabled_casting_actor_types(cls):
        return []

    def copy_actor_inputs_from_task(self, other_task):
        """
        copy compatible actor inputs from an other task to self.inputs
        :param ShotProductTask other_task:
        """
        enabled_actors = self.enabled_casting_actor_types()

        for input in other_task.inputs.mapped_items():
            if isinstance(input, AssetActorInput) \
                    and input.actor.get_actor_type() in enabled_actors:
                new_input = self.inputs.add_input_from_asset(input.asset.get(), input.cast_id.get())
                new_input.actor.set(input.actor.get())
                new_input.version.set(input.version.get())

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(ShotProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self.get_shot().name().title(), self.name().title())

    def get_shot(self):
        """
        :return: Get the parent shot
        :rtype: smks_studio.flow.burrow.project.shot.Shot
        """
        return self._shot

    def get_settings(self):
        return self.get_shot().get_settings()

    def get_casting_info(self, base_casting=None):
        return self.get_shot().get_casting_info()

    def get_shots_info(self, base_casting=None):
        return self.get_shot().get_shots_info(base_casting)

    def set_shots_info(self, info):
        return self.get_shot().set_shots_info(info)

    def get_montage(self):
        return self.get_shot().get_montage()

    def get_casting(self):
        return self.get_shot().get_casting()

    def send_product_to_task(self, product, task_types=None):
        from smks_studio.flow.burrow.products.maya.baked import MayaActorAnimBaked
        from smks_studio.flow.burrow.products.maya.baked import MayaActorLayoutBaked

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


class ShotDispatcherTask(ShotProductTask, DispatcherTaskMixin):

    """
    Subclass this on shot tasks designed to be rendered on dispatcher
    This provides methods that will be triggered by dispatcher,
    for example sending infos to prod tracker of the rendered images
    """

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

    def get_render_folder(self, basename, create=True):
        """
        For Dispatcher, get the folder object which correspond to the given
        basename, if it does not exist, it will be created if create is True
        :param basename:
        :param create: if True creates the render folder
        :rtype: smks_studio.flow.burrow.products.images.render.RenderFolder
        """
        from smks_studio.flow.burrow.products.images.render import RenderProduct

        name = self.make_folder_key(basename)
        try:
            render = self.products.get_mapped(name)
        except flow.MappedNameError:
            type_finder = (
                product_type for product_type in self.available_product_types()
                if issubclass(product_type, RenderProduct)
            )
            try:
                render_product_type = next(type_finder)
            except StopIteration:
                render_product_type = RenderProduct
            if create:
                render = self.products.direct_add_product(name, render_product_type)
            else:
                raise KeyError("There is no folder with name %r" % basename)
        return render.folder

    def get_folder_from_scene_name_and_render_name(self, scene_basename, render_name, create=False):
        """
        For Dispatcher, get the render folder for the scene name and render name
        :param scene_basename:
        :param render_name:
        :param create: if True creates the render folder
        """
        basename = self.make_folder_name(scene_basename, render_name)
        return self.get_render_folder(basename, create)

    def make_folder_name(self, scene_basename, render_name):
        """
        For Dispatcher, format the render folder name according to the the scene name and
        write node name
        :param scene_basename:
        :param render_name:
        """
        if not render_name or render_name == "All" or "default" in render_name:
            return "{}-Rendered".format(scene_basename)
        return "{}-Rendered_{}".format(scene_basename, render_name)

    def render_name_from_folder_name(self, folder_name):
        if folder_name == "{}-Rendered".format(self._shot.name()):
            return "All"
        return folder_name.split("{}-Rendered_".format(self._shot.name()), 1)[-1]

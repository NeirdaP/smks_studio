# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.project.asset.turn.turn import AssetTurns
from smks_studio.flow.burrow.project.dispatcher import DispatcherTaskMixin
from smks_studio.flow.common.task.input import CastingInputs
from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.supa_nexus.dpa.file.input import AddProductConnectAction, ProductRefInput
from smks_studio.flow.common.task.input import CastingInputs

from smks_studio.flow.supa_nexus.dpa.file.product import BaseProduct


class AddAssetAsInputConnectAction(flow.ConnectAction):
    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        from . import Asset
        from ..casting import CastingItem

        files = []
        for o in objects:
            if isinstance(o, Asset) or isinstance(o, CastingItem):
                files.append(o)
        if files:
            return "Add %i assets" % len(files)
        return None

    def run(self, objects, urls):
        from . import Asset
        from ..casting import CastingItem

        from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
        from smks_studio.flow.burrow.project.asset.rig import MayaModAlembic
        from smks_studio.flow.burrow.products.cross_dcc.modelling import ModAlembic

        for asset in objects:
            cast_id = None
            if isinstance(asset, CastingItem):
                cast_id = asset.cast_id.get()
                asset = asset.asset.get()
            if isinstance(asset, (MayaModAlembic, ModAlembic, BlenderModellingFBX)):
                self._inputs.add_mesh_export_input(asset)
            if not isinstance(asset, Asset):
                continue
            self._inputs.add_input_from_asset(asset, cast_id)
        self._inputs.touch()


class TaskChoice(flow.values.ChoiceValue):
    _tasks = flow.Parent(4)
    _task = flow.Parent(3)
    _inputs = flow.Parent(2)

    def __init__(self, parent, name):
        super(TaskChoice, self).__init__(parent, name)
        self._tasks_dict = {}

    def choices(self):
        if not self._tasks_dict:
            self._compute_tasks()
        return self._tasks_dict.keys()

    def _compute_tasks(self):
        for task in self._tasks.mapped_items():
            self._tasks_dict[task.name()] = task
        return self._tasks_dict

    def get_task(self):
        try:
            return self._tasks_dict[self.get()]
        except KeyError:
            return next(iter(self._tasks_dict.values()))


class GeometryOutputChoice(flow.values.ChoiceValue):
    """
    Choice Value of all Geometry Outputs of type MayaModAlembic, ModAlembic, BlenderModellingFBX
    of the selected source task in ``AddGeometryInput``
    """
    CHOICES = []
    add_geometry_input = flow.Parent()  # type: AddGeometryInput

    def __init__(self, parent, name):
        super(GeometryOutputChoice, self).__init__(parent, name)
        self._outputs_dict = dict()

    def source_task(self):
        return self.add_geometry_input.source_task.get_task()

    def _compute_ouputs(self):
        from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
        from smks_studio.flow.burrow.project.asset.rig import MayaModAlembic
        from smks_studio.flow.burrow.products.cross_dcc.modelling import ModAlembic

        self._outputs_dict = dict()
        task = self.source_task()
        for output in task.outputs.mapped_items():
            if isinstance(output, (MayaModAlembic, ModAlembic, BlenderModellingFBX)):
                self._outputs_dict[output.name()] = output

    def choices(self):
        self._compute_ouputs()
        if self._outputs_dict.keys():
            return self._outputs_dict.keys()
        else:
            return []

    def get_output(self):
        try:
            return self._outputs_dict[self.get()]
        except KeyError:
            return next(iter(self._outputs_dict.values()))


class AddGeometryInput(SmksAction):
    ICON = "model"

    _inputs = flow.Parent()
    _tasks = flow.Parent(3)

    source_task = flow.Param('', TaskChoice).watched()  # type: TaskChoice
    geometry = flow.Param('', GeometryOutputChoice)  # type: GeometryOutputChoice
    namespace = flow.Param('')
    replace_current_input = flow.BoolParam(True).watched("If checked, the "
                                                         "current geometry input"
                                                         "will be replaced by this new one")

    DEFAULT_MESSAGE = "Add Geometry Input from the choosen task :"
    OK = "Add"

    def child_value_changed(self, child_value):
        if child_value is self.source_task:
            self.geometry.touch()

            # Auto namespace increment proposition : Very weak because it only search the name of the task in namespaces
            id_number = 1
            task_name = self.source_task.get_task().name().lower()
            for input_object in self._inputs.mapped_items():
                if task_name in input_object.namespace.get():
                    id_number += 1
            self.namespace.set("{}{:03d}".format(task_name, id_number))

    def run(self, button):
        from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
        from smks_studio.flow.burrow.project.asset.rig import MayaModAlembic
        from smks_studio.flow.burrow.products.cross_dcc.modelling import ModAlembic

        if button is self.CANCEL:
            return

        replace = self.replace_current_input.get()
        mod_types = (MayaModAlembic, ModAlembic, BlenderModellingFBX)

        # Check if the input already exists
        for object_input in self._inputs.mapped_items():
            if isinstance(object_input, ProductRefInput):
                product = object_input.product.get()
                if replace and isinstance(product, mod_types):
                    self._inputs.remove(object_input.name())
                elif product == self.geometry.get_output():
                    self.message.set("{} <br/> <font color='orange'>  "
                                     "<b> Output {} already exists in your"
                                     "task inputs</b></font>".format(self.DEFAULT_MESSAGE,
                                                                     self.geometry.get()))
                    return self.get_result(close=False)

        input = self._inputs.add_input_from_product(self.geometry.get_output())
        input.namespace.set(self.namespace.get())

        self._inputs.touch()


class AddAssetProductConnectAction(AddProductConnectAction):
    """
    Override of the Inputs connection action for MayaModAlembic, ModAlembic, BlenderModellingFBX.
    """

    def run(self, drag_n_drop_objects, urls):
        from smks_studio.flow.burrow.project.asset.rig import MayaModAlembic
        from smks_studio.flow.burrow.products.cross_dcc.modelling import ModAlembic
        from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX

        for product in drag_n_drop_objects:
            if isinstance(product, (MayaModAlembic, ModAlembic, BlenderModellingFBX)):

                # Auto namespace increment : Very weak because it only search the name of the task in namespaces
                id_number = 1
                task_name = product._task.name().lower()
                already_exists = False
                for input_object in self._inputs.mapped_items():
                    if isinstance(input_object, ProductRefInput):
                        if input_object.product.get() == product:
                            logging.getLogger("kabaret.smks_studio") \
                                .info("{} has not been added because "
                                      "it already exists in inputs".format(product.name()))
                            already_exists = True
                            break
                        if task_name in input_object.namespace.get():
                            id_number += 1
                if already_exists:
                    continue

                input = self._inputs.add_input_from_product(product)
                input.namespace.set("{}{:03d}".format(task_name, id_number))
                continue

            if isinstance(product, BaseProduct.ref_type()):
                product = product.get()
            if not isinstance(product, BaseProduct):
                continue
            self._inputs.add_input_from_product(product)
        self._inputs.touch()


class AssetInputs(CastingInputs):
    _task = flow.Parent()
    _asset = flow.Parent(3)

    _add_input_from_asset_connection = flow.Child(AddAssetAsInputConnectAction)

    _add_product_connect_action = flow.Child(AddAssetProductConnectAction)
    add_geometry_input = flow.Child(AddGeometryInput)


class AssetProductTask(ProductTask):
    _tasks = flow.Parent()
    _asset = flow.Parent(2)
    inputs = copy_child(ProductTask.inputs, AssetInputs)
    turns = flow.Child(AssetTurns).ui(expanded=True)

    def __init__(self, parent, name):
        super(AssetProductTask, self).__init__(parent, name)
        self.asset = self._asset  # compatibility with setup tools
        if not self.works.mapped_names():
            work_type = self.get_default_work_type()
            if work_type:
                self.works.add('', work_type)

    @classmethod
    def enabled_casting_actor_types(cls):
        return []

    def get_prod_tracker_render_id(self):
        self.get_asset().update_from_prod_tracker()
        self.update_from_prod_tracker()
        return self.get_prod_tracker_id()

    def get_asset(self):
        """
        :rtype: Asset
        """
        return self._asset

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
            render_product_type = next(
                product_type for product_type in self.available_product_types()
                if issubclass(product_type, RenderProduct)
            )
            if create:
                render = self.products.direct_add_product(name, render_product_type)
            else:
                raise KeyError("There is no folder with name %r" % basename)
        return render.folder

    def get_folder_from_scene_name_and_render_name(self, scene_basename, render_name, create=False):
        """
        For Dispatcher, get the render folder for the scene name and the render name
        :param scene_basename:
        :param render_name: could be the layer name or the node used to render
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
            # default layer for blender, to get retro compatibility, we
            # get the original render folder name
            return "{}-Rendered".format(self._asset.name())
        return "{}-Rendered_{}".format(self._asset.name(), render_name)

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(AssetProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self._asset.name().title(), self.name().title())

    def full_name(self):
        return "{}_{}".format(self.get_asset().name(), self.name())


class AssetDispatcherTask(AssetProductTask, DispatcherTaskMixin):
    pass

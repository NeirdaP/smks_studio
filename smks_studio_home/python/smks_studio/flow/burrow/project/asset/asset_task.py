# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_kabaret.utils import copy_child
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, AddProductConnectAction, ProductRefInput

from smks_studio.flow.common.task.product_task import ProductTask
from smks_studio.flow.supa_nexus.dpa.file.product import BaseProduct
from smks_studio.flow.burrow.project.dispatcher import DispatcherTaskMixin


class AddAssetAsInputConnectAction(flow.ConnectAction):

    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        from . import Asset
        from ..casting import CastingItem
        from smks_studio.flow.burrow.products.blender.modelling import BlenderModellingFBX
        from smks_studio.flow.burrow.project.asset.setup import MayaModAlembic
        from smks_studio.flow.burrow.products.cross_dcc.modelling import ModAlembic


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
        from smks_studio.flow.burrow.project.asset.setup import MayaModAlembic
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


class UpdateInputsFromCastingAction(SmksAction):

    _inputs = flow.Parent()
    _task = flow.Parent(2)
    _asset = flow.Parent(4)

    def allow_context(self, context):
        return self._task.enabled_casting_actor_types() and self._asset.casting.mapped_names()

    def run(self, button):
        if self._task.enabled_casting_actor_types():
            for item in self._asset.casting.mapped_items():
                if not self._inputs.has_asset(item.asset.get(), item.cast_id.get()):
                    self._inputs.add_input_from_asset(item.asset.get(), item.cast_id.get())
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
            if task.name() == "Lookdev":
                self.set_default_value(task.name())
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
        from smks_studio.flow.burrow.project.asset.setup import MayaModAlembic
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
        from smks_studio.flow.burrow.project.asset.setup import MayaModAlembic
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
        from smks_studio.flow.burrow.project.asset.setup import MayaModAlembic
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
                            logging.getLogger("kabaret.smks_studio")\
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


class AssetInputs(Inputs):
    _task = flow.Parent()
    _asset = flow.Parent(3)

    _add_input_from_asset_connection = flow.Child(AddAssetAsInputConnectAction)

    _add_product_connect_action = flow.Child(AddAssetProductConnectAction)
    add_geometry_input = flow.Child(AddGeometryInput)
    update_from_casting_action = flow.Child(UpdateInputsFromCastingAction).ui(label="Update From Casting...")

    def __init__(self, parent, name):
        super(AssetInputs, self).__init__(parent, name)

    def make_name(self, asset, id):
        return "%s_id%s" % (asset.name(), id)

    def update_from_casting(self):
        existing = set(self.mapped_names())
        if self._task.enabled_casting_actor_types():
            for item in self._asset.casting.mapped_items():
                asset = item.asset.get()
                if asset:
                    if self.make_name(asset, item.cast_id.get()) in existing:
                        input = self.get_mapped(self.make_name(asset, item.cast_id.get()))
                        input.enabled.set(item.enabled.get())
                        existing.remove(input.name())
                    else:
                        try:
                            existing.remove(self.add_input_from_asset(asset, item.cast_id.get()).name())
                        except (ValueError, KeyError):
                            pass
        for name in existing:
            if isinstance(self.get_mapped(name), AssetActorInput):
                self.remove(name)

    def has_asset(self, asset, cast_id):
        return self.has_mapped_name(self.make_name(asset, cast_id))

    def get_next_id(self, asset):
        names = self.mapped_names()
        max_index = 0
        for name in names:
            item = self.get_mapped(name)
            if not isinstance(item, AssetActorInput):
                continue
            if not item.asset.get() or item.asset.get() != asset:
                continue
            index = item.cast_id.get() or 0
            max_index = max(max_index, index)
        return max_index + 1

    def add_input_from_asset(self, asset, cast_id=None):
        cast_id = str(cast_id) if cast_id else ''
        for existing_name in self.mapped_names():
            if cast_id:
                if cast_id not in existing_name or cast_id != self.get_mapped(existing_name).cast_id.get():
                    continue
            if asset.name() in existing_name:
                input = self.get_mapped(existing_name)
                if isinstance(input, AssetActorInput) and input.asset.get() == asset:
                    return input
        input_name = asset.name()
        if cast_id:
            input_name = "%s_id%s" % (input_name, cast_id)
        else:
            cast_id = self.get_next_id(asset)
        input = self.add(input_name, AssetActorInput)
        input.namespace.set(input_name)
        input.cast_id.set(cast_id)
        input.asset.set(asset)
        return input

    def add_input_from_casting_items(self, casting_items):
        """
        :param casting_items: list of dict (asset, cast_id)
        :return:
        """
        inputs = []
        for item in casting_items:
            cast_id = str(item['cast_id'])
            asset = item['asset']
            for existing_name in self.mapped_names():
                if cast_id not in existing_name or cast_id != self.get_mapped(existing_name).cast_id.get():
                    continue
                if asset.name() in existing_name:
                    input = self.get_mapped(existing_name)
                    if isinstance(input, AssetActorInput) and input.asset.get() == asset:
                        inputs.append(input)
                        continue
                inputs.append(self._add_input_from_asset(asset, cast_id))
        return inputs

    def _add_input_from_asset(self, asset, cast_id=None):
        input_name = asset.name()
        if cast_id:
            input_name = "%s_id%s" % (input_name, cast_id)
        else:
            cast_id = self.get_next_id(asset)
        input = self.add(input_name, AssetActorInput)
        input.namespace.set(input_name)
        input.cast_id.set(cast_id)
        input.asset.set(asset)
        return input


class AssetProductTask(ProductTask):

    _asset = flow.Parent(2)
    inputs = copy_child(ProductTask.inputs, AssetInputs)

    def __init__(self, parent, name):
        super(AssetProductTask, self).__init__(parent, name)
        self.asset = self._asset  # compatibility with setup tools
        if not self.works.mapped_names():
            work_type = self.get_default_work_type()
            if work_type:
                self.works.add('', work_type)
        if not self.outputs.mapped_names():
            product_type = self.get_default_product_type()
            if product_type:
                self.outputs.add('', product_type)

    @classmethod
    def enabled_casting_actor_types(cls):
        return []

    def get_asset(self):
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
        if render_name == "All":
            return "{}-Rendered".format(self.get_default_product_name())
        return "{}-Rendered_{}".format(self.get_default_product_name(), render_name)

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(AssetProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self._asset.name().title(), self.name().title())

    def get_prod_tracker_task(self):

        from smks_studio.flow.common.prod_trackers import InvalidIDError

        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")

        prod_tracker = self.root().project().production_tracker_client()
        asset = self.get_asset()
        try:
            task_dict = prod_tracker.get_asset_task_by_name(
                task_name=self.name(),
                asset_name=asset.name(),
                name_comparator=self.conform_name_for_prod_tracker
            )
            return task_dict
        except InvalidIDError as e:
            logger.debug(e)
            return dict()

    def full_name(self):
        return "{}_{}".format(self.get_asset().name(), self.name())


class AssetDispatcherTask(AssetProductTask, DispatcherTaskMixin):

    def on_render_start(self, job_id):
        return self.status.publish_status(self.root().project().admin.task_statuses.rendering.get().upper())

    def get_prod_tracker_task_id(self):
        project = self.root().project()
        prod_tracker = project.production_tracker_client()
        task_name = self.name()
        asset = self.get_asset()
        prod_tracker_task_id = prod_tracker.get_asset_task_by_name(task_name,
                                                                   asset.name(),
                                                                   name_comparator=self.conform_name_for_prod_tracker)
        return prod_tracker_task_id

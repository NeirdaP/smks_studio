# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
from collections import OrderedDict
from kabaret import flow

from smks_kabaret.utils import copy_child
from smks_kabaret.flow import SmksAction

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, BaseInput
from smks_studio.flow.supa_nexus.dpa.file.product import Products
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.maya import MayaProduct

from .asset_task import AssetProductTask


class BlenderActor(BlenderProduct):

    MATERIALS_OUTPUT_NAMES = ['hi']
    TEXTURES_MAP_QUALITY = 'hi'

    def _update_main_source(self):
        pass

    def pre_make_product(self):
        product = self._asset.get_task("Lookdev").default_product()
        if product:
            input = self._task.inputs.add_input_from_product(product)
            if not self.main_source.get():
                self.main_source.set(input)

    def switch_material_quality(self):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import shading

        for material in bpy.data.materials:
            for output_name in self.MATERIALS_OUTPUT_NAMES:
                try:
                    shading.set_active_output_node(material, output_name)
                except RuntimeError:
                    pass
                else:
                    break

        for image in bpy.data.images:
            new_path = image.filepath.replace('\\', '/')\
                .replace("/hi/", "/%s/" % self.TEXTURES_MAP_QUALITY) \
                .replace("/lo/", "/%s/" % self.TEXTURES_MAP_QUALITY)
            if not os.path.exists(new_path):
                dir_path = os.path.dirname(new_path)
                if os.path.isdir(dir_path):
                    basename = os.path.splitext(os.path.basename(new_path))[0]
                    for element in os.listdir(dir_path):
                        if os.path.splitext(element)[0] == basename:
                            image.filepath = os.path.join(dir_path, element)
                            continue
            else:
                image.filepath = new_path

    def configure_actor(self):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        vs_system = self.root().project().versioning_system()
        version = vs_system.get_next_version(self.file)
        for object in bpy.data.objects:
            utils.set_maya_name_attribute([object])
            if ("%s:ROOT" % self._asset.name()) in object.name:
                object["Actor_Version"] = version

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")
        utils.remove_all()

        if main_source:
            utils.append_blender_objects(main_source.get_direct_read_path(),
                                         collection_pattern="*%s*:MODEL*" % self._asset.name())

        self.switch_material_quality()
        self.configure_actor()

        utils.save_scene(self.file.path())
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


class BlenderActorRenderUHI(BlenderActor):
    FAMILY = 'ActorRenderUHI'

    @classmethod
    def type_name(cls):
        return "Actor Render UHI"


class BlenderActorRenderHI(BlenderActor):
    FAMILY = 'ActorRenderHI'

    @classmethod
    def type_name(cls):
        return "Actor Render HI"


class BlenderActorRenderMD(BlenderActor):
    FAMILY = 'ActorRenderMD'
    MATERIALS_OUTPUT_NAMES = ['md', 'lo']

    @classmethod
    def type_name(cls):
        return "Actor Render MD"


class BlenderActorRenderLO(BlenderActor):
    FAMILY = 'ActorRenderLO'
    MATERIALS_OUTPUT_NAMES = ['lo', 'md']
    TEXTURES_MAP_QUALITY = 'lo'

    @classmethod
    def type_name(cls):
        return "Actor Render LO"


class BlenderActorRenderProxy(BlenderActor):
    FAMILY = 'ActorRenderProxy'
    MATERIALS_OUTPUT_NAMES = ['lo', 'md']
    TEXTURES_MAP_QUALITY = 'lo'

    @classmethod
    def type_name(cls):
        return "Actor Render Proxy"

    def configure_actor(self):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderActorRenderProxy, self).configure_actor()

        for object in bpy.data.objects:
            if object.type == "MESH":
                for modifier in object.modifiers:
                    print(modifier, modifier.type)
                    if "SMOOTH" in modifier.type or modifier.type == "SUBSURF":
                        modifier.show_viewport = False
                        modifier.show_render = False
                modifier = object.modifiers.new("Decimate", "DECIMATE")
                modifier.ratio = 0.15
                utils.set_object_as_current(object)
                bpy.ops.object.modifier_apply(modifier=modifier.name)


class MayaActor(MayaProduct):

    def pre_make_product(self):
        from .setup import SetupTask
        product = self._asset.get_task_of_type(SetupTask).default_product()
        if product:
            input = self._task.inputs.add_input_from_product(product)
            self.main_source.set(input)
        else:
            self.main_source.set(None)

    def configure_scene(self, job, worker):
        pass

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")
        if main_source:
            utils.import_file(main_source.get_direct_read_path())
        else:
            raise RuntimeError("No setup source found")

        utils.reap_references(worker.message)
        self.configure_scene(job, worker)
        utils.save_scene(self.file.path())
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


class MayaLayoutActor(MayaActor):
    FAMILY = 'ActorLayout'

    def configure_scene(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import unlockChildrenOf, unlock_assets_from_list

        meshes = utils.list_set_content(get_bksn_name(self._asset.name()))
        unlock_assets_from_list(meshes)
        unlockChildrenOf("ALL", ["msh_specu"])

        world_ctrl = cmds.ls("WORLD", l=True) + cmds.ls("c_WALK", l=True)
        to_keep = set()

        if world_ctrl:
            parents = utils.get_shapes_transforms(meshes)
            to_keep.update(cmds.parent(list(parents), world_ctrl[-1]))
        to_keep.update(world_ctrl)

        for o in list(to_keep):
            to_keep.update(utils.get_relatives(o))

        cmds.delete([root for root in cmds.ls("|All|*") if "WORLD" not in root.upper()])
        utils.delete_all_leaves(to_keep=to_keep)


class MayaAnimActor(MayaActor):
    FAMILY = 'ActorAnim'


class MayaGPUActor(MayaActor):
    FAMILY = 'ActorGPU'

    @classmethod
    def type_name(cls):
        return "Maya GPU Actor"

    def pre_make_product(self):
        from .setup import SetupTask
        from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
        product = self._asset.get_task_of_type(SetupTask).get_product_of_type(MayaAlembicBaked)
        if product:
            input = self._task.inputs.add_input_from_product(product)
            self.main_source.set(input)
        else:
            self.main_source.set(None)


class MayaAssemblyActor(MayaActor):
    FAMILY = 'ActorAssembly_AD'

    @classmethod
    def type_name(cls):
        return "Maya Assembly"

    def pre_make_product(self):
        from .setup import SetupTask, MayaAlembicBaked
        product = self._asset.get_task_of_type(SetupTask).get_product_of_type(MayaAlembicBaked)
        if product:
            self._task.inputs.add_input_from_product(product)

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from .setup import MayaAlembicBaked

        super(MayaProduct, self).build(job, worker)
        job.set_progress(0, 100, "Initialize")
        self.configure_scene(job, worker)

        cmds.loadPlugin('sceneAssembly.mll')
        assembly = cmds.assembly(type="assemblyDefinition", name="%s_Assembly" % self._asset.name())
        cmds.assembly(assembly, edit=True, createRepresentation='Locator', repName="Locator")
        products = self._products.mapped_items()
        products += [input.product.get() for input in self._task.inputs.mapped_items()
                     if isinstance(input, ProductRefInput)]

        for product in products:
            print(product, product.name())
            if isinstance(product, MayaGPUActor):
                cmds.assembly(assembly, edit=True, createRepresentation='Scene',
                              repName='Layout', label='Layout',
                              input=product.get_direct_read_path())
            elif isinstance(product, MayaAlembicBaked):
                cmds.assembly(assembly, edit=True, createRepresentation='Cache',
                              repName=product.name(), label=product.name(),
                              input=product.get_direct_read_path())

        utils.save_scene(self.file.path())
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()


class AssetInput(BaseInput):

    ICON = "asset"

    asset = flow.Connection(flow.Object)
    version = flow.Param("VALID")

    def path(self):
        if not self.asset.get():
            return ""
        return self.asset.get().oid()

    def _fill_ui(self, ui):
        asset = self.asset.get()
        if asset:
            ui["icon"] = asset.ICON
            asset._fill_ui(ui)


class AddAssetAsInputConnectAction(flow.ConnectAction):

    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        from . import Asset
        files = []
        for o in objects:
            if isinstance(o, Asset):
                files.append(o)
        if files:
            return "Add %i assets" % len(files)
        return None

    def run(self, objects, urls):
        from . import Asset

        for asset in objects:
            if not isinstance(asset, Asset):
                continue
            self._inputs.add_input_from_asset(asset)
        self._inputs.touch()


class ActorInputs(Inputs):
    _add_asset_as_input = flow.Child(AddAssetAsInputConnectAction)

    def add_input_from_asset(self, asset):
        for input in self.mapped_items():
            if isinstance(input, AssetInput) and input.asset.get() == asset:
                return input
        input_name = asset.name()
        input = self.add(input_name, AssetInput)
        input.asset.set(asset)
        return input


class ActorsChoices(flow.values.MultiChoiceValue):

    CHOICES = OrderedDict({
        BlenderActorRenderUHI.type_name(): BlenderActorRenderUHI,
        BlenderActorRenderHI.type_name(): BlenderActorRenderHI,
        BlenderActorRenderMD.type_name(): BlenderActorRenderMD,
        BlenderActorRenderLO.type_name(): BlenderActorRenderLO,
        BlenderActorRenderProxy.type_name(): BlenderActorRenderProxy,
        MayaAnimActor.type_name(): MayaAnimActor,
        MayaLayoutActor.type_name(): MayaLayoutActor,
        MayaAssemblyActor.type_name(): MayaAssemblyActor,
        MayaGPUActor.type_name(): MayaGPUActor,
    })

    @classmethod
    def default(cls):
        return cls.CHOICES.keys()

    def get_actors_type(self):
        return [self.CHOICES[key] for key in self.get()]


class AddActorsAction(SmksAction):
    ICON = "actor"

    _products = flow.Parent()

    actors = flow.Param(ActorsChoices.default(), ActorsChoices)

    DEFAULT_MESSAGE = "Add Actors:"
    OK = "Add"

    def run(self, button):
        if button is self.CANCEL:
            return
        for type in self.actors.get_actors_type():
            if not self._products.get_product_of_type(type):
                self._products.add("", type)
        self._products.touch()


class ExistingActorsChoices(flow.values.MultiChoiceValue):

    _products = flow.Parent(2)

    def __init__(self, parent, name):
        super(ExistingActorsChoices, self).__init__(parent, name)

    def choices(self):
        choices = self._products.mapped_names()
        self.set_default_value(choices)
        if not self.get():
            self.set(choices)
        return choices

    def get_actors(self):
        return [self._products.get_mapped(name) for name in self.get()]


class BuildActorsAction(SmksAction):
    ICON = "actor"

    _products = flow.Parent()

    actors = flow.Param([], ExistingActorsChoices)

    DEFAULT_MESSAGE = "Add Actors:"
    OK = "Add"

    def __init__(self, parent, name):
        super(BuildActorsAction, self).__init__(parent, name)
        self._thread = None

    def process(self, actors):
        import time
        for actor in actors:
            time.sleep(1)
            if not self._thread:
                break
            actor.generate(do_publish=True, do_validate=True).wait()

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        if self._thread:
            thread = self._thread
            self._thread = None
            thread.join()
        self._thread = threading.Thread(target=self.process, args=[self.actors.get_actors()])
        self._thread.start()


class ActorOutputs(Products):
    add_actors = flow.Child(AddActorsAction)
    build_actors = flow.Child(BuildActorsAction)


class ActorizationTask(AssetProductTask):
    TYPENAME = 'Actorize'
    ICON = "actor"

    inputs = copy_child(AssetProductTask.inputs, ActorInputs).ui(expanded=True)
    works = copy_child(AssetProductTask.works).ui(expanded=False, hidden=True)
    outputs = copy_child(AssetProductTask.outputs, ActorOutputs).ui(expanded=True)

    def available_work_types(self):
        return []

    def get_default_work_type(self, for_basename=''):
        return None

    def available_product_types(self):
        return [BlenderActorRenderUHI, BlenderActorRenderHI, BlenderActorRenderMD, BlenderActorRenderLO,
                BlenderActorRenderProxy, MayaAnimActor, MayaAssemblyActor]

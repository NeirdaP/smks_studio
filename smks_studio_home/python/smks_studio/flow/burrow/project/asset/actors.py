# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_kabaret.utils import copy_child

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, BaseInput
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.maya import MayaProduct

from .asset_task import AssetProductTask


class BlenderActor(BlenderProduct):

    MATERIALS_OUTPUT_NAMES = ['hi']
    TEXTURES_MAP_QUALITY = 'hi'

    def _update_main_source(self):
        pass

    def pre_make_product(self):
        if not self._task.inputs.mapped_names():
            product = self._asset.get_task("Lookdev").default_product()
            if product:
                self._task.inputs.add_input_from_product(product)

    def build(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from smks_studio.flow.common.dcc_scripts.blender import shading

        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")
        utils.remove_all()

        if main_source:
            utils.append_blender_objects(main_source.get_direct_read_path(),
                                         collection_pattern="*%s*:MODEL*" % self._asset.name())
        for material in bpy.data.materials:
            for output_name in self.MATERIALS_OUTPUT_NAMES:
                try:
                    shading.set_active_output_node(material, output_name)
                except RuntimeError:
                    pass
                else:
                    break

        for texture in bpy.data.textures:
            if isinstance(texture, bpy.types.ImageTexture):
                texture.image.filepath = texture.image.filepath.replace('\\', '/')\
                    .replace("/hi/", "/%s/" % self.TEXTURES_MAP_QUALITY) \
                    .replace("/lo/", "/%s/" % self.TEXTURES_MAP_QUALITY)

        vs_system = self.root().project().versioning_system()
        version = vs_system.get_next_version(self.file)
        for object in bpy.data.objects:
            if ("%s:ROOT" % self._asset.name()) in object.name:
                object.name["Actor_Version"] = version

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


class MayaAnimActor(MayaProduct):
    pass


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


class ActorizationTask(AssetProductTask):
    TYPENAME = 'Actorize'
    ICON = "actor"

    inputs = copy_child(AssetProductTask.inputs, ActorInputs).ui(expanded=True)
    works = copy_child(AssetProductTask.works).ui(expanded=False)
    outputs = copy_child(AssetProductTask.outputs).ui(expanded=True)

    def available_work_types(self):
        return []

    def get_default_work_type(self, for_basename=''):
        return None

    def available_product_types(self):
        return [BlenderActorRenderUHI, BlenderActorRenderHI, BlenderActorRenderMD, BlenderActorRenderLO,
                BlenderActorRenderProxy, MayaAnimActor]

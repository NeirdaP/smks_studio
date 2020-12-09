# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow
from smks_kabaret.utils import copy_child

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, BaseInput

from smks_studio.flow.common.task.product_task import ProductTask


class ActorProductChoice(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    _input = flow.Parent()

    def choices(self):
        from .actors import ActorizationTask
        asset = self._input.asset.get()
        task = asset.get_task_of_type(ActorizationTask)
        choices = list(task.products.mapped_names())
        value = self.get()
        if not value or value not in choices:
            self.set_default_value(choices[0])
            self.set(choices[0])
        return choices

    def get_actor(self):
        from .actors import ActorizationTask
        value = self.get()
        if not value:
            return None
        asset = self._input.asset.get()
        task = asset.get_task_of_type(ActorizationTask)
        return task.product.get_mapped(value)


class AssetActorInput(BaseInput):

    ICON = "asset"

    asset = flow.Connection(flow.Object)
    actor = flow.Param("", ActorProductChoice)
    version = flow.Param("VALID")

    def get_direct_read_path(self):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        if actor:
            return actor.get_direct_read_path()
        return self.asset.get().oid()

    def path(self):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        if actor:
            return actor.path()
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


class AssetInputs(Inputs):
    _asset = flow.Parent()

    _add_asset_as_input = flow.Child(AddAssetAsInputConnectAction)

    def add_input_from_asset(self, asset, namespace=None):
        for input in self.mapped_items():
            if isinstance(input, AssetActorInput):
                if namespace:
                    if namespace == input.namespace.get():
                        return input
                elif input.asset.get() == asset:
                    return input
        input_name = asset.name()
        input = self.add(input_name, AssetActorInput)
        input.asset.set(asset)
        return input

    def mapped_names(self, page_num=0, page_size=None):
        if self._asset.USE_ASSET_CASTING:
            casted = self._asset.casting.mapped_items()
        return super(AssetInputs, self).mapped_names(page_num, page_size)


class AssetProductTask(ProductTask):

    USE_ASSET_CASTING = False

    _asset = flow.Parent(2)
    inputs = copy_child(ProductTask.inputs, AssetInputs)

    def __init__(self, parent, name):
        super(AssetProductTask, self).__init__(parent, name)
        if not self.works.mapped_names():
            work_type = self.get_default_work_type()
            if work_type:
                self.works.add('', work_type)
        if not self.outputs.mapped_names():
            product_type = self.get_default_product_type()
            if product_type:
                self.outputs.add('', product_type)

    def env_namespace(self):
        return 'Default'

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(AssetProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self._asset.name().title(), self.name().title())

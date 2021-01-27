# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_kabaret.utils import copy_child

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, BaseInput

from smks_studio.flow.common.task.product_task import ProductTask

from ..casting.asset_actor_input import AssetActorInput


class AddAssetAsInputConnectAction(flow.ConnectAction):

    _inputs = flow.Parent()

    def accept_label(self, objects, urls):
        from ..asset import Asset
        from ..casting import CastingItem

        files = []
        for o in objects:
            if isinstance(o, Asset) or isinstance(o, CastingItem):
                files.append(o)
        if files:
            return "Add %i assets" % len(files)
        return None

    def run(self, objects, urls):
        from ..asset import Asset
        from ..casting import CastingItem

        for asset in objects:
            cast_id = None
            if isinstance(asset, CastingItem):
                cast_id = asset.cast_id.get()
                asset = asset.asset.get()
            if not isinstance(asset, Asset):
                continue
            self._inputs.add_input_from_asset(asset, cast_id)
        self._inputs.touch()


class UpdateInputsFromCastingAction(SmksAction):

    _inputs = flow.Parent()
    _task = flow.Parent(2)
    _shot = flow.Parent(4)

    def allow_context(self, context):
        return self._task.enabled_casting_actor_types() and self._shot.casting.mapped_names()

    def run(self, button):
        self._inputs.update_from_casting()


class ShotInputs(Inputs):
    _task = flow.Parent()
    _shot = flow.Parent(3)

    _add_input_from_asset_connection = flow.Child(AddAssetAsInputConnectAction)
    update_from_casting_action = flow.Child(UpdateInputsFromCastingAction).ui(label="Update From Casting")

    def __init__(self, parent, name):
        super(ShotInputs, self).__init__(parent, name)
        if len(self) < len(self._shot.casting):
            self.update_from_casting()

    def update_from_casting(self):
        for input in list(self.mapped_items()):
            if isinstance(input, AssetActorInput):
                self.remove(input.name())
        if self._task.enabled_casting_actor_types():
            for item in self._shot.casting.mapped_items():
                asset = item.asset.get()
                if asset:
                    self.add_input_from_asset(item.asset.get(), item.cast_id.get())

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
            if cast_id and cast_id in existing_name:
                if cast_id != self.get_mapped(existing_name).cast_id.get():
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


class ShotProductTask(ProductTask):

    _shot = flow.Parent(2)
    inputs = copy_child(ProductTask.inputs, ShotInputs)
    
    def __init__(self, parent, name):
        super(ShotProductTask, self).__init__(parent, name)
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

    def env_namespace(self):
        return 'Default'

    def get_default_work_type(self, for_basename=''):
        from smks_studio.flow.burrow.work_files.maya import MayaWork, MayaBinaryWork
        if for_basename.endswith('ma'):
            return MayaWork
        if for_basename.endswith('mb'):
            return MayaBinaryWork
        return super(ShotProductTask, self).get_default_work_type(for_basename)

    def title(self):
        return "%s %s" % (self._shot.name().title(), self.name().title())

    def get_shot(self):
        return self._shot

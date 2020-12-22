# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_kabaret.utils import copy_child

from smks_studio.flow.supa_nexus.dpa.file.input import Inputs, BaseInput

from smks_studio.flow.common.task.product_task import ProductTask


class ActorProductChoice(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    _task = flow.Parent(3)
    _input = flow.Parent()

    def __init__(self, parent, name):
        super(ActorProductChoice, self).__init__(parent, name)
        self._choices = dict()

    def get(self):
        if not self._choices:
            self.compute_choices()
        return super(ActorProductChoice, self).get()

    def compute_choices(self):
        from ..asset.actors import ActorizationTask
        asset = self._input.asset.get()
        task = asset.get_task_of_type(ActorizationTask)
        available = set(output.type_name() for output in task.outputs.mapped_items())
        choices = [(type.type_name(), type) for type in self._task.enabled_casting_actor_types()]
        choices = [type for type in choices if type[0] in available]

        self._choices = dict(choices)
        if choices:
            value = super(ActorProductChoice, self).get()
            if not value or value not in self._choices:
                self.set_default_value(choices[0][0])
                self.set(choices[0][0])
        return self._choices

    def choices(self):
        self.compute_choices()
        return list(self._choices.keys())

    def get_actor(self):
        from ..asset.actors import ActorizationTask
        value = self.get()
        if not value or value not in self._choices:
            return None
        asset = self._input.asset.get()
        task = asset.get_task_of_type(ActorizationTask)
        return task.get_product_of_type(self._choices[value])


class AssetActorInput(BaseInput):

    ICON = "asset"

    asset = flow.Connection(flow.Object)
    cast_id = flow.Param(1)
    actor = flow.Param("", ActorProductChoice)
    version = flow.Param("VALID")
    overridable = flow.BoolParam(False)

    def get_priority(self):
        if not self.asset.get():
            return super(AssetActorInput, self).get_priority()
        actor = self.actor.get_actor()
        if actor:
            return actor.INGEST_PRIORITY, self.priority.get()
        return super(AssetActorInput, self).get_priority()

    def get_direct_read_path(self):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        if actor:
            return actor.file.get_direct_read_path()
        return ""

    def path(self):
        if not self.asset.get():
            return ""
        actor = self.actor.get_actor()
        if actor:
            return actor.file.path()
        return ""

    def summary(self):
        if not self.asset.get():
            return "UNKNOWN"
        else:
            name = self.namespace.get() or self.asset.name()
            return "%s:%s" % (name, self.actor.get())

    def _fill_ui(self, ui):
        asset = self.asset.get()
        if asset:
            ui["icon"] = asset.ICON
            asset._fill_ui(ui)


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
        if self._task.enabled_casting_actor_types():
            for item in self._shot.casting.mapped_items():
                self._inputs.add_input_from_asset(item.asset.get(), item.cast_id.get())
            self._inputs.touch()


class ShotInputs(Inputs):
    _task = flow.Parent()
    _shot = flow.Parent(3)

    _add_input_from_asset_connection = flow.Child(AddAssetAsInputConnectAction)
    update_from_casting = flow.Child(UpdateInputsFromCastingAction)

    def __init__(self, parent, name):
        super(ShotInputs, self).__init__(parent, name)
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
        for input in self.mapped_items():
            if isinstance(input, AssetActorInput):
                if cast_id:
                    if cast_id != input.cast_id.get():
                        continue
                if input.asset.get() == asset:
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

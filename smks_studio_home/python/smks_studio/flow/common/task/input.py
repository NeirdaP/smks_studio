from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.supa_nexus.dpa.file.input import Inputs
from kabaret import flow


class UpdateInputsFromCastingAction(SmksAction):
    _inputs = flow.Parent()
    _task = flow.Parent(2)
    _shot = flow.Parent(4)

    def allow_context(self, context):
        return (
            self._task.enabled_casting_actor_types()
            and self._shot.casting.mapped_names()
        )

    def run(self, button):
        self._inputs.update_from_casting()
        self._inputs.touch()


class WithCastingInputs(Inputs):
    _task = flow.Parent()
    _shot = flow.Parent(3)

    # _add_input_from_asset_connection = flow.Child(AddAssetAsInputConnectAction)
    update_from_casting_action = flow.Child(UpdateInputsFromCastingAction).ui(
        label="Update From Casting"
    )

    def __init__(self, parent, name):
        super(WithCastingInputs, self).__init__(parent, name)
        # if len(self) < len(self._shot.casting):
        #     self.update_from_casting()

    def make_name(self, asset, id):
        return "%s_id%s" % (asset.name(), id)

    def get_input_from_asset(self, asset, id=None):
        if id is not None:
            try:
                return self.get_mapped(self.make_name(asset, id))
            except flow.MappedNameError:
                return None
        else:
            asset_name = asset.name()
            for name in self.mapped_names():
                if name.startswith(asset_name):
                    input = self.get_mapped(name)
                    if input.asset.get() == asset:
                        return input
        return None

    def update_from_casting(self):
        existing = set(self.mapped_names())
        if self._task.enabled_casting_actor_types():
            for name in self._shot.casting.mapped_names():
                if name in existing:
                    input = self.get_mapped(name)
                    item = self._shot.casting.get_mapped(name)
                    input.enabled.set(item.enabled.get())
                    existing.remove(input.name())
                else:
                    item = self._shot.casting.get_mapped(name)
                    try:
                        existing.remove(
                            self._add_input_from_asset(
                                item.casted.get(), item.cast_id.get()
                            ).name()
                        )
                    except (ValueError, KeyError):
                        pass
        for name in existing:
            if isinstance(self.get_mapped(name), AssetActorInput):
                self.remove(name)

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

    def has_asset(self, asset, cast_id):
        input_name = "%s_id%s" % (asset.name(), cast_id)
        return self.has_mapped_name(input_name)

    def remove_asset(self, asset, cast_id):
        cast_id = str(cast_id)
        asset_name = asset.name() if isinstance(asset, flow.Object) else asset
        for existing_name in self.mapped_names():
            if cast_id not in existing_name:
                continue
            if asset_name in existing_name:
                input = self.get_mapped(existing_name)
                if (
                    isinstance(input, AssetActorInput)
                    and input.asset.get().name() == asset_name
                    and (
                        not cast_id
                        or cast_id == self.get_mapped(existing_name).cast_id.get()
                    )
                ):
                    self.remove(existing_name)
                    return

    def add_input_from_asset(self, asset, cast_id=None):
        """
        :rtype: AssetActorInput
        """
        cast_id = str(cast_id) if cast_id else ""
        for existing_name in self.mapped_names():
            if cast_id:
                if cast_id not in existing_name:
                    continue
            if asset.name() in existing_name:
                input = self.get_mapped(existing_name)
                if (
                    isinstance(input, AssetActorInput)
                    and input.asset.get() == asset
                    and (
                        not cast_id
                        or cast_id == self.get_mapped(existing_name).cast_id.get()
                    )
                ):
                    return input
        return self._add_input_from_asset(asset, cast_id)

    def add_input_from_casting_items(self, casting_items):
        """
        :param casting_items: list of dict (asset, cast_id)
        :return:
        """
        inputs = []
        for item in casting_items:
            cast_id = str(item["cast_id"])
            asset = item["asset"]
            for existing_name in self.mapped_names():
                if (
                    cast_id not in existing_name
                    or cast_id != self.get_mapped(existing_name).cast_id.get()
                ):
                    continue
                if asset.name() in existing_name:
                    input = self.get_mapped(existing_name)
                    if (
                        isinstance(input, AssetActorInput)
                        and input.asset.get() == asset
                    ):
                        inputs.append(input)
                        continue
            inputs.append(self._add_input_from_asset(asset, cast_id))
        return inputs

    def _add_input_from_asset(self, asset, cast_id=None):
        """
        :rtype: AssetActorInput
        """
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

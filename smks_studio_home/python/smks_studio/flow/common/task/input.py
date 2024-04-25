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


class CastingInputs(Inputs):
    _task = flow.Parent()  # type: ProductTask

    update_from_casting_action = flow.Child(UpdateInputsFromCastingAction).ui(
        label="Update From Casting"
    )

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

    def _add_inputs_from_casting(self):
        """
        Use parent casting to add inputs
        """
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput
        casting_inputs = set()
        existing = set(self.mapped_names())

        for item in self._entity.get_casting().mapped_items():
            name = item.name()
            if name in existing:
                input = self.get_mapped(name)
                casting_inputs.add(input.name())

                input.enabled.set(item.enabled.get())
                if isinstance(input, SetActorInput):
                    input.update_actors_casting()
            else:

                if item.is_variation():
                    self._add_variation_input_from_casting_item(item)
                else:
                    try:
                        casting_inputs.add(
                            self._add_input_from_asset(item.casted.get(), item.cast_id.get()).name()
                        )
                    except (ValueError, KeyError):
                        pass
        return casting_inputs

    def update_from_casting(self):
        """
        Update inputs from casting (add new cast entities and remove old one)
        :return:
        """
        existing = set(self.mapped_names())
        existing -= self._add_inputs_from_casting()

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
            existing = None
            for existing_name in self.mapped_names():
                if cast_id not in existing_name:
                    continue
                if asset.name() not in existing_name:
                    continue
                input = self.get_mapped(existing_name)
                if not isinstance(input, AssetActorInput) or cast_id != input.cast_id.get():
                    continue
                if input.asset.get() == asset:
                    existing = input
                    inputs.append(input)
                    break
            if not existing:
                inputs.append(self._add_input_from_asset(asset, cast_id))
        return inputs

    def _add_variation_input_from_casting_item(self, casting_item):
        from smks_studio.flow.burrow.project.casting.variation_input import VariationInput
        input_name = casting_item.namespace.get()
        casted = casting_item.casted.get()
        cast_id = casting_item.cast_id.get()

        variation_input = self.add(input_name, VariationInput)
        variation_input.namespace.set(input_name)
        variation_input.cast_id.set(cast_id)
        variation_input.asset.set(casted)

        for item in casting_item.casting.mapped_items():
            variation_input.casting.add(item.casted.get(), item.cast_id.get())

    def _add_input_from_asset(self, asset, cast_id=None):
        """
        :rtype: AssetActorInput or SetActorInput
        """
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput, SetDressTask, MayaSetActor
        from smks_studio.flow.burrow.project.asset.rig import MayaGPUActor
        from smks_studio.flow.burrow.project.asset import CharTask
        from smks_studio.flow.burrow.project.set import Set
        input_type = AssetActorInput
        if isinstance(asset, Set):
            input_type = SetActorInput
        input_name = asset.name()
        if cast_id:
            input_name = "%s_id%s" % (input_name, cast_id)
        else:
            cast_id = self.get_next_id(asset)
        input = self.add(input_name, input_type)
        input.namespace.set(input_name)
        input.cast_id.set(cast_id)
        input.asset.set(asset)

        if input_type is SetActorInput:
            set_actor = asset.get_task_of_type(SetDressTask, create=True).get_product_of_type(MayaSetActor)
            if not set_actor:
                raise RuntimeError("No MayaSetActor found for set '{}'".format(asset.name()))
            for actor in set_actor.actors.mapped_items():
                actor_ref_input = input.actors.add(actor.name(), AssetActorInput)
                actor_ref_input.namespace.set(actor.namespace.get())
                actor_ref_input.cast_id.set(actor.cast_id.get())
                actor_ref_input.asset.set(actor.asset.get())
                actor_ref_input.actor.set(actor.actor.get())
        else:
            if not isinstance(asset, CharTask):
                input.actor.set_actor_type(MayaGPUActor)

        return input

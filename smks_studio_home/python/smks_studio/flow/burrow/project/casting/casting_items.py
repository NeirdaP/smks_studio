from kabaret import flow

from smks_kabaret.flow import SmksObject, SmksConnection, SmksRelative
from smks_studio.flow.burrow.project.casting import ItemCasting, ToggleCastingItemAction, DuplicateCastingItemAction, \
    RemoveCastingItemAction, ImportSubCastingAction, CleanSubCastingAction


class CastingItem(SmksObject):
    ICON = 'asset'

    _parent_casting = flow.Parent()

    casted = SmksConnection(flow.Object).ui(editable=False)
    enabled = flow.BoolParam(True)

    cast_id = flow.Param(1).ui(editable=False, hidden=True)
    reference_id = flow.Param('').ui(editable=False)
    comment = flow.Param('').ui(hidden=True)

    origin = flow.Param('')
    parent = SmksConnection(flow.Object)
    child_id = flow.Param()

    toggle_this_asset = flow.Child(ToggleCastingItemAction).ui(hidden=True)
    # duplicate_this_asset = flow.Child(DuplicateCastingItemAction).ui(hidden=True)
    remove_this_asset = flow.Child(RemoveCastingItemAction).ui(hidden=True)
    pending_update = flow.Param(dict())

    variation = flow.BoolParam(False)
    casting = flow.Child(ItemCasting)

    def __init__(self, parent, name):
        super(CastingItem, self).__init__(parent, name)
        self.asset = self.casted  # compatibility
        self.namespace = self.reference_id
        if self.casted.get() and not self.reference_id.get():
            self.reference_id.set("%s_id%s" % (self.casted.get().name(), self.cast_id.get()))

    def get_casting_info(self, base_casting=None):
        ref_namespace = self.namespace.get()
        ref_id = self.cast_id.get()

        asset = self.casted.get()
        return dict(
            asset_oid=asset.oid(), ref_id=ref_id, namespace=ref_namespace
        )

    def get_namespace(self, suffix=''):
        return self.namespace.get() + suffix

    def update_existing_items(self, asset_name, sub_id, enabled, existing=None, matching_items=None):
        if not existing:
            existing = dict((name, None) for name in self._parent_casting.mapped_names())

        if not matching_items:
            matching_items = [existing_item for existing_item in existing.keys() if asset_name in existing_item]

        added = False
        for existing_name in matching_items:
            existing_item = existing[existing_name]
            if not existing_item:
                existing_item = self._parent_casting.get_mapped(existing_name)
                existing[existing_name] = existing[existing_name]
            elif existing_item == 'TMP':
                continue

            origin = existing_item.origin.get()
            if not origin:
                existing_item.enabled.set(enabled)
                existing_item.origin.set("%s Casting" % self.name())
                existing_item.parent.set(self)
                existing_item.child_id.set(sub_id)
                added = True
                break
            if existing_item.parent.get() is self:
                child_id = existing_item.child_id.get()
                if child_id is None:
                    existing_item.child_id.set(sub_id)
                elif child_id != sub_id:
                    continue
                added = True
                break
        return added

    def sub_casting_modified(self, items, type):
        if type == 'add':
            casted = self.casted.get()
            enabled = False
            existing = dict((name, None) for name in self._parent_casting.mapped_names())

            to_cast = []
            for sub_item in items:
                asset_name, cast_id = casted.casting.split_namespace(sub_item.name())
                sub_id = int(cast_id)
                matching_items = [existing_item for existing_item in existing.keys() if asset_name in existing_item]

                if not self.update_existing_items(asset_name, sub_id, enabled, existing, matching_items):
                    asset = sub_item.casted.get()
                    if not asset:
                        continue
                    cast_id = len(matching_items) + 1
                    to_cast.append(dict(asset=asset, cast_id=cast_id, child_id=sub_id,
                                        enabled=enabled and sub_item.enabled.get()))
                    existing[self._parent_casting.make_namespace(asset.name(), cast_id)] = 'TMP'

            if to_cast:
                if self._parent_casting.enable_auto_casting_update():
                    self._parent_casting.add_assets(to_cast,
                                             origin="%s Casting" % self.name(),
                                             parent=self, enabled=enabled)
                else:
                    pending_update = self.pending_update.get() or dict()
                    for sub_item in to_cast:
                        pending_update[sub_item[0].name()] = [type, sub_item[0].name(), sub_item[1]]
                    self.pending_update.set(pending_update)
            self._parent_casting.touch()
        elif type == 'remove':
            to_remove = []
            for sub_item in items:
                if self._parent_casting.has_mapped_name(sub_item):
                    to_remove.append(sub_item)

            if to_remove:
                if self._parent_casting.enable_auto_casting_update():
                    self._parent_casting.remove_assets(to_remove)
                else:
                    pending_update = self.pending_update.get() or dict()
                    for sub_item in to_remove:
                        pending_update[sub_item] = [type, sub_item, 0]
                    self.pending_update.set(pending_update)
            self._parent_casting.touch()

    def import_pending_update(self):
        pending_update = self.pending_update.get()
        self.pending_update.set(dict())

        assets = self.root().project().assets

        added = []
        removed = []

        for update_type, asset_name, cast_id in pending_update.values():
            if update_type == 'add':
                casted = self.casted.get()
                enabled = False
                asset = assets.get_mapped(asset_name)
                new_item = self._parent_casting.add_asset(asset, cast_id,
                                                 origin="%s Casting" % self.name(),
                                                 parent=self, enabled=enabled, notify=False)
                added.append(dict(asset=asset, cast_id=cast_id))
            elif update_type == 'remove':
                self._parent_casting.remove(asset_name)
        if added:
            self._parent_casting.notify_modification(added, 'add')
        if removed:
            self._parent_casting.notify_modification(removed, 'remove')

    def clean_sub_casting(self):
        for item in self._parent_casting.mapped_items():
            if self.name() in item.origin.get():
                self._parent_casting.remove(item.name())
        self.import_sub_casting()

    def import_sub_casting(self, only_missing=True):
        casted = self.casted.get()

        enabled = False

        sub_casting = casted.casting.mapped_names()

        if only_missing:
            existing = dict((name, None) for name in self._parent_casting.mapped_names())
        else:
            existing = dict()

        to_cast = []
        for sub_item_name in sub_casting:
            asset_name, cast_id = casted.casting.split_namespace(sub_item_name)

            if asset_name == casted.name():
                continue

            sub_id = int(cast_id)
            matching_items = [existing_item for existing_item in existing.keys() if asset_name in existing_item]

            if not self.update_existing_items(asset_name, sub_id, enabled, existing, matching_items):
                sub_item = casted.casting.get_mapped(sub_item_name)
                asset = sub_item.casted.get()
                if not asset:
                    continue
                cast_id = len(matching_items)+1
                to_cast.append(dict(asset=asset, cast_id=cast_id, child_id=sub_id,
                                    enabled=enabled and sub_item.enabled.get()))
                existing[self._parent_casting.make_namespace(asset.name(), cast_id)] = 'TMP'

        if to_cast:
            self._parent_casting.add_assets(to_cast, origin="%s Casting" % self.name(), parent=self)
        self._parent_casting.touch()

    def get_entity(self):
        return self._parent_casting

    def get_recursive_parents_items(self, parents=None):
        if not parents:
            parents = []
        entity = self.get_entity()
        if isinstance(entity, ItemCasting):
            parent_item = entity.get_entity()
            parents.append(parent_item)
            return parent_item.get_recursive_parents_items(parents)

        return parents

    def is_variation(self):
        return bool(self.variation.get() and self.casting.mapped_names())

    def is_compound(self):
        return bool(not self.is_variation() and self.casting.mapped_names())


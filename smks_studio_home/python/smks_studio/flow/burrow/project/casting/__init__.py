# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import getpass
import logging

from kabaret import flow
from six import string_types as basestring
from smks_kabaret.flow import SmksObject, SmksAction, SmksConnection
from smks_kabaret.flow import SmksMap
from smks_kabaret.flow.user import UserType


class DuplicateCastingItemAction(SmksAction):

    ICON = 'add'

    _casting_item = flow.Parent()
    count = flow.Param(1)

    OK = 'Duplicate'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Duplicate %r:" % self._casting_item.name())
        return super(DuplicateCastingItemAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return

        try:
            count = int(self.count.get())
        except:
            self.message.set("Please set a number")
            return self.get_result(close=False)

        casting = self._casting_item._casting
        casting.add_assets_duplicates(self._casting_item.asset.get(), count)
        casting.touch()


class RemoveCastingItemAction(SmksAction):

    ICON = 'delete'

    _casting_item = flow.Parent()

    DEFAULT_MESSAGE = 'Remove it from casting ?'

    def __init__(self, parent, name):
        super(RemoveCastingItemAction, self).__init__(parent, name)

    def run(self, button):
        if button is self.CANCEL:
            return

        casting = self._casting_item._casting
        name = self._casting_item.name()
        casting.remove(name)
        casting.notify_modification([name], 'remove')

        casting.touch()


class ImportSubCastingAction(SmksAction):

    ICON = 'actors'

    _casting = flow.Parent(2)
    _casting_item = flow.Parent()

    OK_PENDING, OK_MISSING, OK_ALL = 'Import Last Update', 'Import Missing', 'Import All'
    OK = OK_MISSING

    def allow_context(self, context):
        if not super(ImportSubCastingAction, self).allow_context(context):
            return False
        casted = self._casting_item.casted.get()
        try:
            return bool(casted.casting.mapped_names())
        except AttributeError:
            return False

    def needs_dialog(self):
        return True

    def get_buttons(self):
        buttons = super(ImportSubCastingAction, self).get_buttons()
        casted = self._casting_item.casted.get()
        sub_casting = casted.casting.mapped_names()
        message = "Import casting of %s (%d items)" % (casted.name(), len(sub_casting))
        pending = self._casting_item.pending_update.get()
        if pending:
            message += '\n%s Casting has new update:\n - %s' % \
                       (casted.name(), '\n - '.join(' '.join(str(u) for u in update) for update in pending.values()))
            buttons.append(self.OK_PENDING)
        self.message.set(message)
        return buttons + [self.OK_ALL]

    def run(self, button):
        if button is self.CANCEL:
            return
        if button is self.OK_PENDING:
            self._casting_item.import_pending_update()
        else:
            self._casting_item.import_sub_casting(button is self.OK_MISSING)


class CleanSubCastingAction(SmksAction):

    ICON = 'actors'

    _casting = flow.Parent(2)
    _casting_item = flow.Parent()

    OK = 'Clean'
    DEFAULT_MESSAGE = 'Clear and Reimport sub casting'

    def allow_context(self, context):
        if not super(CleanSubCastingAction, self).allow_context(context):
            return False
        casted = self._casting_item.casted.get()
        try:
            return bool(casted.casting.mapped_names())
        except AttributeError:
            return False

    def run(self, button):
        if button is self.CANCEL:
            return
        self._casting_item.clean_sub_casting()


class ToggleCastingItemAction(SmksAction):
    _casting = flow.Parent(2)
    _casted = flow.Parent()

    def _fill_ui(self, ui):
        if self._casted.enabled.get():
            ui["label"] = "Disable %s" % self._casted.name()
            ui["icon"] = "hidden"
        else:
            ui["label"] = "Enable %s" % self._casted.name()
            ui["icon"] = "visible"

    def run(self, button):
        self._casted.enabled.set(not self._casted.enabled.get())
        self._casting.touch()


class CastingItem(SmksObject):
    ICON = 'asset'

    _casting = flow.Parent()

    casted = SmksConnection(flow.Object).ui(editable=False)
    enabled = flow.BoolParam(True)

    cast_id = flow.Param(1).ui(editable=False, hidden=True)
    reference_id = flow.Param('').ui(editable=False)
    comment = flow.Param('').ui(hidden=True)

    origin = flow.Param('')
    parent = SmksConnection(flow.Object)
    child_id = flow.Param()

    toggle_this_asset = flow.Child(ToggleCastingItemAction).ui(hidden=True)
    duplicate_this_asset = flow.Child(DuplicateCastingItemAction).ui(hidden=True)
    remove_this_asset = flow.Child(RemoveCastingItemAction).ui(hidden=True)

    import_sub_casting_action = flow.Child(ImportSubCastingAction).ui(label="Import Sub Casting")
    clean_sub_casting_action = flow.Child(CleanSubCastingAction).ui(label="Clean Sub Casting")
    pending_update = flow.Param(dict())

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
            existing = dict((name, None) for name in self._casting.mapped_names())

        if not matching_items:
            matching_items = [existing_item for existing_item in existing.keys() if asset_name in existing_item]

        added = False
        for existing_name in matching_items:
            existing_item = existing[existing_name]
            if not existing_item:
                existing_item = self._casting.get_mapped(existing_name)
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
            existing = dict((name, None) for name in self._casting.mapped_names())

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
                    existing[self._casting.make_namespace(asset.name(), cast_id)] = 'TMP'

            if to_cast:
                if self._casting.enable_auto_casting_update():
                    self._casting.add_assets(to_cast,
                                             origin="%s Casting" % self.name(),
                                             parent=self, enabled=enabled)
                else:
                    pending_update = self.pending_update.get() or dict()
                    for sub_item in to_cast:
                        pending_update[sub_item[0].name()] = [type, sub_item[0].name(), sub_item[1]]
                    self.pending_update.set(pending_update)
            self._casting.touch()
        elif type == 'remove':
            to_remove = []
            for sub_item in items:
                if self._casting.has_mapped_name(sub_item):
                    to_remove.append(sub_item)

            if to_remove:
                if self._casting.enable_auto_casting_update():
                    self._casting.remove_assets(to_remove)
                else:
                    pending_update = self.pending_update.get() or dict()
                    for sub_item in to_remove:
                        pending_update[sub_item] = [type, sub_item, 0]
                    self.pending_update.set(pending_update)
            self._casting.touch()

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
                new_item = self._casting.add_asset(asset, cast_id,
                                                 origin="%s Casting" % self.name(),
                                                 parent=self, enabled=enabled, notify=False)
                added.append(dict(asset=asset, cast_id=cast_id))
            elif update_type == 'remove':
                self._casting.remove(asset_name)
        if added:
            self._casting.notify_modification(added, 'add')
        if removed:
            self._casting.notify_modification(removed, 'remove')

    def clean_sub_casting(self):
        for item in self._casting.mapped_items():
            if self.name() in item.origin.get():
                self._casting.remove(item.name())
        self.import_sub_casting()

    def import_sub_casting(self, only_missing=True):
        casted = self.casted.get()

        enabled = False

        sub_casting = casted.casting.mapped_names()

        if only_missing:
            existing = dict((name, None) for name in self._casting.mapped_names())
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
                existing[self._casting.make_namespace(asset.name(), cast_id)] = 'TMP'

        if to_cast:
            self._casting.add_assets(to_cast, origin="%s Casting" % self.name(), parent=self)
        self._casting.touch()


class UpdateSetContentInCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def get_existing_sets(self, objects):
        dropable_objects = []
        return dropable_objects

    def accept_label(self, objects, urls):
        dropable_objects = self.get_existing_sets(objects)
        if not dropable_objects:
            return None
        labels = [
            o.name().rsplit('_', 1)[0] if isinstance(o, CastingItem) else o.name()
            for o in dropable_objects
        ]
        return 'Update {} content(s)'.format(', '.join(labels))

    def run(self, objects, urls):
        dropable_objects = self.get_existing_sets(objects)
        mapped_names = self._casting.mapped_names()

        for o in dropable_objects:
            for item in mapped_names:
                if item.startswith(o.name()):
                    self._casting.get_mapped(item).import_sub_casting()
        self._casting.touch()


class AddAssetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        from ..asset import Asset
        super().accept_label(objects, urls)
        dropable_objects = [o for o in objects
                            if isinstance(o, (Asset, CastingItem)) and not o.oid().startswith(self._casting.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._casting._mng.parent.name())

    def run(self, objects, urls):
        from ..asset import Asset

        for o in objects:
            asset = None
            cast_id = None
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, CastingItem):
                    asset = o.asset.get()
                    cast_id = o.cast_id.get()
                elif isinstance(o, Asset):
                    asset = o
                if asset:
                    self._casting.add_asset(asset, cast_id=cast_id, origin="User DnD")
                    # Add parent entity to the corresponding map of the added asset
                    cast_in = self._casting.get_corresponding_cast_in_map_for_entity(o)
                    entity = self._casting.get_entity()
                    cast_in.add_to_cast_in(entity)

        self._casting.touch()


class AddSetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        from smks_studio.flow.burrow.project.set import Set

        droppable_objects = [o for o in objects
                            if isinstance(o, (Set, CastingItem)) and not o.oid().startswith(self._casting.oid())]
        if not droppable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in droppable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._casting._mng.parent.name())

    def run(self, objects, urls):
        from smks_studio.flow.burrow.project.set import Set
        for o in objects:
            set = None
            cast_id = None
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, CastingItem):
                    set = o.asset.get()
                    cast_id = o.cast_id.get()
                elif isinstance(o, Set):
                    set = o
                if set:
                    self._casting.add_asset(set, cast_id=cast_id, origin="User DnD")
                    # Add parent entity to the corresponding map of the added set
                    cast_in = self._casting.get_corresponding_cast_in_map_for_entity(o)
                    entity = self._casting.get_entity()
                    cast_in.add_to_cast_in(entity)

        self._casting.touch()


class AddMissingAssetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        from ..asset import Asset

        dropable_objects = []
        existing_assets = {item.asset.get().name() for item in self._casting.mapped_items() if item.asset.get()}
        for o in objects:
            if not o.oid().startswith(self._casting.oid()):
                asset = None
                if isinstance(o, CastingItem):
                    asset = o.asset.get()
                elif isinstance(o, Asset):
                    asset = o
                if asset and not asset.name() in existing_assets:
                    dropable_objects.append(o)

        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add missing (%s) to %s' % (', '.join(labels), self._casting._mng.parent.name())

    def run(self, objects, urls):
        from ..asset import Asset

        existing_assets = {item.asset.get().name() for item in self._casting.mapped_items() if item.asset.get()}
        for o in objects:
            asset = None
            cast_id = None
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, CastingItem):
                    asset = o.asset.get()
                    cast_id = o.cast_id.get()
                elif isinstance(o, Asset):
                    asset = o
                if asset and not asset.name() in existing_assets:
                    self._casting.add_asset(asset, cast_id=cast_id, origin="User DnD")
        self._casting.touch()


class RemoveAssetFromCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        from ..asset import Asset

        removable_objects = [o for o in objects if isinstance(o, Asset) and self._casting.has_asset(o)]
        if not removable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in removable_objects]
        return 'Remove %s from %s' % (', '.join(labels), self._casting._mng.parent.name())

    def run(self, objects, urls):
        from ..asset import Asset

        for o in objects:
            if isinstance(o, Asset) and self._casting.has_asset(o):
                self._casting.remove_asset(o)
        self._casting.touch()


class CastingChoice(flow.values.MultiChoiceValue):

    _casting = flow.Parent(2)

    STRICT_CHOICES = True

    def __init__(self, parent, name):
        super(CastingChoice, self).__init__(parent, name)
        self._choices = {}

    def choices(self):
        return self._casting.mapped_names()


class RemoveAssetsAction(flow.Action):

    ICON = 'delete'

    _casting = flow.Parent()

    assets_to_delete = flow.Param([], CastingChoice)

    confirm_label = flow.Label("Are you sure ?")
    confirm_param = flow.SessionParam(False).ui(editor='bool', label="I know what i'm doing !")

    CANCEL, OK = 'Cancel', 'Remove Them Moda Fucka !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.assets_to_delete.set([])
        self.confirm_param.set(False)
        self.message.set("Select the assets to remove from casting:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button != self.CANCEL:
            if not self.confirm_param.get():
                self.message.set("<font color='orange'>Please confirm the removing.</font>")
                return self.get_result(close=False)
            self._casting.remove_assets(self.assets_to_delete.get())
            return self.get_result()


class ClearCastingAction(SmksAction):

    _casting = flow.Parent()
    DEFAULT_MESSAGE = "Make the casting empty"
    OK = "Clear it !"

    def get_buttons(self):
        if self._casting.mapped_names():
            self.set_warning_message("BEWARE: NO UNDO !")
            return [self.CANCEL, self.OK]
        else:
            self.message.set('The Casting is already empty...')
            return [self.CANCEL]

    def run(self, button):
        if button != self.OK:
            return
        self._casting.clear()
        self._casting.touch()


class CleanCastingAction(SmksAction):

    _casting = flow.Parent()

    USER_RESTRICTION = UserType.TECH
    DEFAULT_MESSAGE = "Clean broken casted or omit assets"
    OK = "Clean"

    def run(self, button):
        from smks_studio.flow.common.task import STATUS_CANCELLED
        if button is self.CANCEL:
            return
        assets = dict()
        for item in self._casting.mapped_items():
            if not item.casted.get():
                self._casting.remove(item.name())
                continue
            asset = item.casted.get()
            if asset.name() in assets:
                status = assets[asset.name()]
            else:
                # asset.update_from_prod_tracker()
                assets[asset.name()] = asset.status.get()
                status = asset.status.get()
            if status == STATUS_CANCELLED:
                self._casting.remove(item.name())
        self._casting.touch()


class UpdateCastIn(SmksAction):
    """
    Checks all assets, shots, and sets castings,
    and adds them to the map if the current entity is contained in their casting
    """
    ICON = "update"
    _cast_in_map = flow.Parent()  # type: CastIn

    def run(self, button):
        if button == self.CANCEL:
            return

        # First clear the map
        self._cast_in_map.clear()

        current_entity = self._cast_in_map.get_entity()
        # Retrieve all entities from the _cast_in_map
        # to check if current entity is cast in them
        for entity in self._cast_in_map.get_entities_to_check_for_casting():
            for casting_item in entity.casting.mapped_items():
                casted_entity = casting_item.casted.get()
                if casted_entity is current_entity:
                    self._cast_in_map.add_to_cast_in(entity)

        self._cast_in_map.touch()


class CastInItem(SmksObject):
    cast = SmksConnection().ui(editable=False)

    def _fill_ui(self, ui):
        cast = self.cast.get()
        if cast:
            ui["icon"] = cast.ICON


class CastInAssetsItem(CastInItem):
    ICON = "actor"


class CastInSetsItem(CastInItem):
    ICON = "set"


class CastInSequencesItem(CastInItem):
    ICON = "sequence"


class CastInShotsItem(CastInItem):
    ICON = "shot"


class CastIn(SmksMap):
    """
    Used to track in what asset/set/sequence/shot assets or sets are cast
    Use add_to_cast_in function to add an entity to the cast in map
    """
    ICON = "casting"
    _entity = flow.Parent()
    update = flow.Child(UpdateCastIn)

    def mapped_type(cls):
        return CastInItem

    def get_entity(self):
        return self._entity

    def add_to_cast_in(self, entity):
        # For the name of the cast in item, we take the oid and replace "\" bt "_",
        # and remove the first character as it starts with "\"
        # We also remove all intermediary object names (like "assets", "shots etc")
        name = (entity.oid().
                replace("/", "_").
                replace("_films_", "_").
                replace("_sequences_", "_",).
                replace("_assets_", "_").
                replace("_shots_", "_"))[1:]

        cast_in_item = None
        if not self.has_mapped_name(name):
            cast_in_item = self.add(name)
            cast_in_item.cast.set(entity)

        return cast_in_item

    def get_entities_to_check_for_casting(self):
        """
        Override this method by returning the list of entities
        you want to check if the current entity is cast in
        Returns:
            (list[smks_studio.flow.common.entity.EntityWithCastingAndMontage]): list of entities

        """
        raise NotImplementedError

    def _fill_row_cells(self, row, item):
        cast_entity = item.cast.get()
        if not cast_entity:
            name = "None"
        else:
            name = cast_entity.name()

        row["Name"] = name


class CastInAssets(CastIn):
    ICON = "actor"

    def mapped_type(cls):
        return CastInAssetsItem

    def get_entities_to_check_for_casting(self):
        return self.root().project().assets.mapped_items()


class CastInSets(CastIn):
    ICON = "set"

    def mapped_type(cls):
        return CastInSetsItem

    def get_entities_to_check_for_casting(self):
        return self.root().project().sets.mapped_items()


class CastInSequences(CastIn):
    ICON = "sequence"

    def mapped_type(cls):
        return CastInSequencesItem

    def get_entities_to_check_for_casting(self):
        sequences = list()
        for film in self.root().project().films.mapped_items():
            sequences.extend(film.sequences.mapped_items())
        return sequences

    def columns(self):
        return ["Name", "Film"]

    def _fill_row_cells(self, row, item):
        super()._fill_row_cells(row, item)
        sequence = item.cast.get()
        if not sequence:
            film_name = "None"
        else:
            film_name = sequence.get_film().name()
        row["Film"] = film_name


class CastInShots(CastIn):
    ICON = "shot"

    def mapped_type(cls):
        return CastInShotsItem

    def get_entities_to_check_for_casting(self):
        shots = list()
        for film in self.root().project().films.mapped_items():
            for sequence in film.sequences.mapped_items():
                shots.extend(sequence.shots.mapped_items())
        return shots

    def columns(self):
        return ["Name", "Sequence", "Film"]

    def _fill_row_cells(self, row, item):
        super()._fill_row_cells(row, item)
        shot = item.cast.get()
        if not shot:
            sequence_name = "None"
            film_name = "None"
        else:
            sequence_name = shot.get_sequence().name()
            film_name = shot.get_sequence().get_film().name()

        row["Sequence"] = sequence_name
        row["Film"] = film_name


class Casting(SmksMap):

    # Todo: set the proper link
    ICON = 'casting'

    _group = flow.Parent()

    _update_set_content = flow.Child(UpdateSetContentInCasting)
    _add_asset = flow.Child(AddAssetToCasting)
    _add_set = flow.Child(AddSetToCasting)

    clean_casting = flow.Child(CleanCastingAction)
    remove_assets_action = flow.Child(RemoveAssetsAction).ui(hidden=True, label='Remove many assets')
    clear_casting = flow.Child(ClearCastingAction).ui(hidden=True)
    force_usable = flow.Param(False).ui(editor='bool')

    @classmethod
    def mapped_type(cls):
        return CastingItem

    def __init__(self, *args, **kwargs):
        super(Casting, self).__init__(*args, **kwargs)
        self._extended_infos = False

    def get_casting_info(self, base_casting=None):
        '''
        Returns a dict of:
            casted_id -> (bank_name, asset_type, asset_name, ref_id, ref_namespace, for_anim)
        per casted asset.
        '''

        ret = dict()
        for name in self.mapped_names():
            if base_casting is not None:
                if name in base_casting:
                    ret[name] = base_casting[name]
                continue
            item = self.get_mapped(name)
            if not item.casted.get():
                print("%s asset is broken" % item.name())
                continue
            if not item.enabled.get():
                continue
            info = item.get_casting_info()
            ret[name] = info
        return ret

    def make_namespace(self, asset_name, cast_id):
        return '%s_id%s' % (asset_name, cast_id)

    def split_namespace(self, namespace):
        asset_name, cast_id = namespace.rsplit('_id', 1)
        return asset_name, int(cast_id)

    def enable_auto_casting_update(self):
        return True

    def notify_modification(self, items, type):
        """
        notify modifications to parent
        :param items: list of dict (asset, casted_id, enabled <optional>)
        :param type:
        :return:
        """
        try:
            self._group.casting_modified(items, type)
        except AttributeError:
            pass

    def do_toggle_more_infos(self):
        self._extended_infos = not self._extended_infos

    def _filter_item(self, item_name, filters, extra_filters):
        """
        Override to check if cast items are still available
        :param item_name:
        :param filters:
        :param extra_filters:
        :rtype: CastingItem
        """
        item = self.get_mapped(item_name)
        casted = item.casted.get()
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD):
            if not casted:
                self.remove(item_name)
                self.logger.warning(
                    "The item {} has been removed from casting,\n"
                    "the asset used for it does not exist anymore\n"
                    "<small>{}</small>".format(item_name, self.oid())
                )
                return None
        return super(Casting, self)._filter_item(item_name, filters, extra_filters)

    def mapped_items(self, page_num=0, page_size=None):
        """
        Override to make clean missing asset
        """
        names = self.mapped_names(page_num, page_size)
        ret = []
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return

        for name in names:
            try:
                ret.append(self._mng.get_existing_child(name))
            except flow.MissingChildError:
                pass  # not yet instanced
            else:
                continue
            object_type = self._get_mapped_item_type(name)
            item = self._create_child(name, object_type)
            casted = item.casted.get()

            if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD):
                if not casted:
                    self.remove(name)
                    self.logger.warning(
                        "The item {} has been removed from casting,\n"
                        "the asset used for it does not exist anymore\n"
                        "<small>{}</small>".format(name, self.oid())
                    )
                    continue
            ret.append(item)
        return ret

    def columns(self):
        return ["Namespace", "Origin", "Type"]

    def _fill_row_cells(self, row, item):
        typename = None
        casted = item.casted.get()
        if casted:
            typename = casted.TYPENAME
        row.update(dict(
            Namespace=item.namespace.get() if casted else '/!\\ GHOST /!\\',
            Origin=item.origin.get(),
            Type=typename
        ))

    def _fill_row_style(self, style, item, row):
        casted = item.casted.get()
        if casted:
            style["Namespace_icon"] = ("icons.flow", casted.ICON)
        if not item.enabled.get():
            style['foreground-color'] = (80, 80, 80)
            style['Origin_foreground-color'] = (80, 80, 80)
            style['Type_foreground-color'] = (80, 80, 80)

    def get_next_id(self, asset_name):
        names = self.mapped_names()
        max_index = 0
        for name in names:
            item = self.get_mapped(name)
            if not item.asset.get() or item.asset.get().name() != asset_name:
                continue
            index = 0
            if item.cast_id.get():
                index = item.cast_id.get()
            elif name.startswith(asset_name + '_id'):
                name, index = name.split('_id')
                index = int(index)
            max_index = max(max_index, index)
        return max_index + 1

    def is_casted(self, asset_name, cast_id=None):
        if isinstance(asset_name, flow.Object):
            asset_name = asset_name.name()
        if cast_id:
            namespace = self.make_namespace(asset_name, cast_id)
            return self.has_mapped_name(namespace)
        for name in self.mapped_names():
            if asset_name in name:
                return True
        return False

    def find(self, asset_name, cast_id=None):
        if cast_id:
            try:
                namespace = self.make_namespace(asset_name, cast_id)
                return self.get_mapped(namespace)
            except:
                return None
        for name in self.mapped_names():
            if asset_name in name:
                return self.get_mapped(name)
        return None

    def add(self, asset, cast_id=None, origin='', parent=None, enabled=True):
        if isinstance(asset, flow.Object):
            asset_name = asset.name()
        else:
            asset_name = asset
            asset = None
        if cast_id is None:
            cast_id = self.get_next_id(asset_name)
        namespace = self.make_namespace(asset_name, cast_id)
        casting_item = super(Casting, self).add(namespace)

        casting_item.cast_id.set(cast_id)
        casting_item.namespace.set(namespace)
        casting_item.asset.set(asset)
        casting_item.origin.set(origin)
        casting_item.parent.set(parent)
        casting_item.enabled.set(enabled)

        return casting_item

    def multi_add(self, asset, count, origin='', parent=None, notify=True):
        cast_id = self.get_next_id(asset.name())
        added = []
        casting_items = []
        for i in range(count):
            casting_items.append(self.add(asset, cast_id + i, origin=origin, parent=parent))
            added.append(dict(asset=asset, cast_id=cast_id + i, origin=origin, parent=parent))
        if notify:
            self.notify_modification(added, 'add')
        return casting_items

    def accepts_asset(self, asset):
        return True

    def add_asset(self, asset, cast_id=None, origin='', parent=None, enabled=True, notify=True):
        casting_item = self.add(asset, cast_id, origin=origin, parent=parent, enabled=enabled)
        if notify:
            self.notify_modification([dict(asset=asset, cast_id=cast_id, enabled=enabled)], 'add')
        return casting_item

    def add_assets(self, assets, origin='', parent=None):
        """
        :param assets: list of dict (asset, cast_id, child_id (optional))
        """
        added = []
        for new_casted in assets:
            casting_item = self.add(new_casted['asset'], new_casted['cast_id'],
                                    origin=origin, parent=parent, enabled=new_casted.get('enabled', True))
            if 'child_id' in new_casted:
                casting_item.child_id.set(new_casted['child_id'])
            added.append(casting_item)
        self.notify_modification(assets, 'add')
        return added

    def add_assets_duplicates(self, asset, count, origin='', parent=None, notify=True):
        return self.multi_add(asset, count, origin=origin, parent=parent, notify=notify)

    def remove_asset(self, asset, cast_id=None, notify=True):
        if not isinstance(asset, basestring):
            asset = asset.name()
        if cast_id is None:
            next_id = self.get_next_id(asset)
            cast_id = next_id - 1
        namespace = self.make_namespace(asset, cast_id)
        try:
            casting_item = self.get_mapped(namespace)
        except flow.MappedNameError:
            return
        casting_item.asset.set(None)
        self.remove(namespace)
        if notify:
            self.notify_modification([namespace], 'remove')

    def remove_assets(self, assets, notify=True):
        removed = []
        for asset in assets:
            if isinstance(asset, basestring):
                self.remove(asset)
                removed.append(asset)
            else:
                namespace = self.make_namespace(asset[0], asset[1])
                self.remove(namespace)
                removed.append(namespace)
        if notify:
            self.notify_modification(removed, 'remove')
            self.touch()

    def add_casting(self, casting):
        errors = []
        casting_parent = casting._mng.parent
        added = []
        for casted in casting.mapped_items():
            asset, cast_id = casted.asset.get(), casted.cast_id.get()
            child_id = casted.child_id.get()
            try:
                new = self.add_asset(asset, cast_id,
                                     origin="%s Casting" % casting_parent.name(),
                                     parent=casting_parent, notify=False)
                new.child_id.set(child_id)
            except Exception as e:
                errors.append("%s: %s" % (casted.cast_id.get(), e))
            else:
                added.append(dict(asset=asset, cast_id=cast_id, child_id=child_id))
        if errors:
            raise RuntimeError('\n'.join(errors))
        self.notify_modification(added, 'add')

    def clear(self):
        deleted = []
        for namespace in self.mapped_names():
            casting_item = self.get_mapped(namespace)
            casting_item.asset.set(None)
            deleted.append(namespace)
            self.remove(namespace)
        self.notify_modification(deleted, 'remove')

    def has_asset(self, asset):
        for name in self.mapped_names():
            if name.startswith(asset.name() + '_id'):
                return True
        return False

    def get_entity(self):
        return self._group

    def get_corresponding_cast_in_map_for_entity(self, entity):
        from smks_studio.flow.burrow.project.shot import Shot
        from smks_studio.flow.burrow.project.shot.sequence import Sequence
        from smks_studio.flow.burrow.project.asset import Asset
        from smks_studio.flow.burrow.project.set import Set

        if type(self.get_entity()) is Asset:
            return entity.cast_in_assets

        elif type(self.get_entity()) is Set:
            return entity.cast_in_sets

        elif type(self.get_entity()) is Shot:
            return entity.cast_in_shots

        elif type(self.get_entity()) is Sequence:
            return entity.cast_in_sequences

    def remove(self, name):
        removed_item = self.get_mapped(name)
        removed_cast_entity = removed_item.casted.get()
        super().remove(name)
        if removed_cast_entity:
            #  Remove the parent entity to the cast_in map of the removed item
            #  (only if there are no same entity as the removed one in the current entity)
            for item in self.mapped_items():
                cast = item.casted.get()
                if cast is removed_cast_entity:
                    return
            try:
                cast_in_map = self.get_corresponding_cast_in_map_for_entity(removed_cast_entity)
                cast_in_map.remove(self.get_entity().name())
                cast_in_map.touch()
            except flow.MappedNameError:
                # Not supposed to happen as whenever an entity is added to a casting,
                # the parent entity is added to the casted_in map, but we to a try except for good measure
                logging.getLogger("kabaret.smks_studio.casting").debug(
                    f"Tried to remove {self.get_entity().name()} "
                    f"from {removed_cast_entity.cast_in_shots} "
                    f"of entity {removed_cast_entity.name()} "
                    f"but failed as it did no exist"
                )

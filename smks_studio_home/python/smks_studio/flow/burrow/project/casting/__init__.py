# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow
from smks_kabaret.flow import SmksObject, SmksAction

from smks_kabaret.flow import SmksMap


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
        casting.remove(self._casting_item.name())
        casting.touch()


class ImportSubCastingAction(SmksAction):

    ICON = 'actors'

    _casting = flow.Parent(2)
    _casting_item = flow.Parent()

    OK_MISSING, OK_ALL = 'Import Missing', 'Import All'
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
        self.message.set("Import casting of %s (%d items)" % (casted.name(), len(sub_casting)))
        return buttons + [self.OK_ALL]

    def run(self, button):
        if button is self.CANCEL:
            return
        self._casting_item.import_sub_casting(button is self.OK_MISSING)


class ToggleCastingItemAction(SmksAction):

    _casted = flow.Parent()

    def _fill_ui(self, ui):
        if self._casted.enabled.get():
            ui["label"] = "Disable %s" % self._casted.name()
            ui["icon"] = "uncheck"
        else:
            ui["label"] = "Enable %s" % self._casted.name()
            ui["icon"] = "check"

    def run(self, button):
        self._casted.enabled.set(not self._casted.enabled.get())


class CastingItem(SmksObject):
    ICON = 'asset'

    _casting = flow.Parent()

    casted = flow.Connection(flow.Object).ui(editable=False)
    enabled = flow.BoolParam(True)

    cast_id = flow.Param(1).ui(editable=False, hidden=True)
    reference_id = flow.Param('').ui(editable=False)
    comment = flow.Param('').ui(hidden=True)

    origin = flow.Param('')
    parent = flow.Connection(flow.Object)

    toggle_this_asset = flow.Child(ToggleCastingItemAction).ui(hidden=True)
    duplicate_this_asset = flow.Child(DuplicateCastingItemAction).ui(hidden=True)
    remove_this_asset = flow.Child(RemoveCastingItemAction).ui(hidden=True)

    import_sub_casting_action = flow.Child(ImportSubCastingAction).ui(label="Import Sub Casting")

    _is_static_override = flow.Param(None)
    _use_shading_scene_override = flow.Param(None)

    def __init__(self, parent, name):
        super(CastingItem, self).__init__(parent, name)
        self.asset = self.casted  # compatibility
        self.namespace = self.reference_id
        if self.casted.get() and not self.reference_id.get():
            self.reference_id.set("%s_id%s" % (self.casted.get().name(), self.cast_id.get()))

    def get_casting_info(self):
        ref_namespace = self.namespace.get()
        ref_index = self.cast_id.get()

        asset = self.casted.get()
        return (
            'Bank',
            asset.__class__.__name__,
            asset.name(),
            ref_index,
            ref_namespace,
            asset.path(),
        )

    def get_namespace(self, suffix=''):
        return self.namespace.get() + suffix

    def sub_casting_modified(self, items, type):
        if self._casting.enable_auto_casting_update():
            if type == 'added':
                from ..asset import SetTask
                casted = self.casted.get()
                enabled = isinstance(casted, SetTask)
                sub_casting = casted.casting.mapped_items()

                to_cast = []
                for sub_item in items:
                    if not sub_item.casted.get():
                        continue
                    if self._casting.is_casted(sub_item.casted.get(), sub_item.cast_id.get()):
                        existing_item = self._casting.get_mapped(sub_item.name())
                        existing_item.enabled.set(enabled)
                        if not existing_item.origin.get():
                            existing_item.origin.set("%s Casting" % self.name())
                            existing_item.parent.set(self)
                        continue
                    to_cast.append((sub_item.casted.get(), sub_item.cast_id.get()))

                if to_cast:
                    self._casting.add_assets(to_cast, origin="%s Casting" % self.name(), parent=self, enabled=enabled)
                self._casting.touch()

    def import_sub_casting(self, only_missing=True):
        from ..asset import SetTask
        casted = self.casted.get()

        enabled = isinstance(casted, SetTask)

        sub_casting = casted.casting.mapped_items()

        if only_missing:
            existing = set(self._casting.mapped_names())
        else:
            existing = set()

        to_cast = []
        for sub_item in sub_casting:
            if not sub_item.casted.get():
                continue
            if sub_item.name() in existing:
                existing_item = self._casting.get_mapped(sub_item.name())
                existing_item.enabled.set(enabled)
                if not existing_item.origin.get():
                    existing_item.origin.set("%s Casting" % self.name())
                    existing_item.parent.set(self)
                continue
            to_cast.append((sub_item.casted.get(), sub_item.cast_id.get()))

        if to_cast:
            self._casting.add_assets(to_cast, origin="%s Casting" % self.name(), parent=self, enabled=enabled)
        self._casting.touch()


class AddSetAndContentToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        from ..asset import SetTask
        dropable_objects = [o for o in objects if isinstance(o, SetTask)]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s with theirs content to %s' % (', '.join(labels), self._casting._mng.parent.name())

    def run(self, objects, urls):
        from ..asset import SetTask

        for o in objects:
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, SetTask):
                    self._casting.add_asset(o)
                    for item in o.casting.mapped_items():
                        if not self._casting.has_mapped_name(item.name()):
                            self._casting.add_asset(item.casted.get(), cast_id=item.cast_id.get())
        self._casting.touch()


class AddAssetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        from ..asset import Asset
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
        try:
            self._choices = {i.namespace.get(): i.name() for i in self._casting.mapped_items()}
        except:
            return ['Error in choice list !']
        return self._choices.keys()

    def get_items_names(self):
        return [self._choices[namespace] for namespace in self.get()]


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
            self._casting.remove_assets(self.assets_to_delete.get_items_names())
            return self.get_result()


class ClearCastingAction(flow.Action):

    ICON = 'delete'

    _casting = flow.Parent()

    def get_buttons(self):
        if self._casting.mapped_names():
            self.message.set('BEWARE: NO UNDO!!!')
            return ['Confirm']
        else:
            self.message.set('The Casting is already empty...')
            return ['I know...']

    def run(self, button):
        if button != 'Confirm':
            return
        self._casting.clear()
        self._casting.touch()


class Casting(SmksMap):
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/casting"
    ICON = 'casting'

    _group = flow.Parent()

    _add_set_and_content = flow.Child(AddSetAndContentToCasting)
    _add_asset = flow.Child(AddAssetToCasting)
    _remove_asset = flow.Child(RemoveAssetFromCasting)
    _add_missing = flow.Child(AddMissingAssetToCasting)

    remove_assets_action = flow.Child(RemoveAssetsAction).ui(hidden=True, label='Remove many assets')
    clear_casting = flow.Child(ClearCastingAction).ui(hidden=True)
    force_usable = flow.Param(False).ui(editor='bool')

    @classmethod
    def mapped_type(cls):
        return CastingItem

    def __init__(self, *args, **kwargs):
        super(Casting, self).__init__(*args, **kwargs)
        self._extended_infos = False

    def get_casting_info(self):
        '''
        Returns a list of:
            (bank_name, asset_type, asset_name, ref_index, ref_namespace, for_anim)
        per casted asset.
        '''
        ret = []
        for item in self.mapped_items():
            ret.append(item.get_casting_info())
        return ret

    def enable_auto_casting_update(self):
        return True

    def notify_modification(self, items, type):
        try:
            self._group.casting_modified(items, type)
        except AttributeError:
            pass

    def do_toggle_more_infos(self):
        self._extended_infos = not self._extended_infos

    def remove_assets(self, names):
        for name in names:
            self.remove(name)
        self.notify_modification()
        self.touch()

    def columns(self):
        return ["Namespace", "Origin", "Parent"]

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Namespace=item.namespace.get(),
            Origin=item.origin.get(),
            Parent=item.parent.get().name() if item.parent.get() else ''
        ))

    def _fill_row_style(self, style, item, row):
        if not item.enabled.get():
            style['foreground-color'] = (80, 80, 80)
            style['Bank_foreground-color'] = (80, 80, 80)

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

    def multi_add(self, asset_name, count, origin='', parent=None):
        cast_id = self.get_next_id(asset_name)
        casting_items = []
        for i in range(count):
            casting_items.append(self.add(asset_name, cast_id + i, origin=origin, parent=parent))
        self.notify_modification()
        return casting_items

    def accepts_asset(self, asset):
        return True

    def add_asset(self, asset, cast_id=None, origin='', parent=None, notify=True):
        if not self.accepts_asset(asset):
            raise ValueError('Asset %r not from project bank nor from this film bank.' % (asset.name(),))
        casting_item = self.add(asset.name(), cast_id, origin=origin, parent=parent)
        casting_item.asset.set(asset)
        if notify:
            self.notify_modification()
        return casting_item

    def add_assets(self, assets, origin='', parent=None, enabled=True):
        """
        :param assets: list of tuples (asset, cast_id)
        """
        for asset, cast_id in assets:
            if not self.accepts_asset(asset):
                raise ValueError('Asset %r not from project bank nor from this film bank.' % (asset.name(),))
            casting_item = self.add(asset.name(), cast_id, origin=origin, parent=parent, enabled=enabled)
            casting_item.asset.set(asset)
        self.notify_modification()

    def add_assets_duplicates(self, asset, count, origin='', parent=None):
        if not self.accepts_asset(asset):
            raise ValueError('Asset %r not from project bank nor from this film bank.' % (asset.name(),))
        casting_items = self.multi_add(asset.name(), count, origin=origin, parent=parent)
        for item in casting_items:
            item.asset.set(asset)
        self.notify_modification()

    def remove_asset(self, asset):
        next_id = self.get_next_id(asset.name())
        last_id = next_id - 1
        namespace = self.make_namespace(asset.name(), last_id)
        casting_item = self.get_mapped(namespace)
        casting_item.asset.set(None)
        self.remove(namespace)
        self.notify_modification()

    def add_casting(self, casting):
        errors = []
        casting_parent = casting._mng.parent
        for casted in casting.mapped_items():
            try:
                self.add_asset(casted.asset.get(), casted.cast_id.get(), origin="%s Casting" % casting_parent.name(),
                               parent=casting_parent, notify=False)
            except Exception as e:
                errors.append("%s: %s" % (casted.cast_id.get(), e))
        if errors:
            raise RuntimeError('\n'.join(errors))
        self.notify_modification()

    def clear(self):
        for namespace in self.mapped_names():
            casting_item = self.get_mapped(namespace)
            casting_item.asset.set(None)
            self.remove(namespace)
        self.notify_modification()

    def make_namespace(self, asset_name, cast_id):
        return '%s_id%s' % (asset_name, cast_id)

    def has_asset(self, asset):
        for name in self.mapped_names():
            if name.startswith(asset.name() + '_id'):
                return True
        return False

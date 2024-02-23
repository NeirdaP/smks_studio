# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging

from kabaret.app import resources
from qtpy import QtWidgets, QtCore, QtGui


from kabaret import flow
from six import string_types as basestring
from smks_kabaret.flow import SmksAction

from smks_kabaret.flow import SmksMap
from smks_kabaret.flow.user import UserType
from smks_studio.utils import color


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

        casting = self._casting_item._parent_casting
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


class UpdateSetContentInCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def get_existing_sets(self, objects):
        dropable_objects = []
        return dropable_objects

    def accept_label(self, objects, urls):
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem
        if not self._casting.allow_drag_and_drop():
            return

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
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem
        from ..asset import Asset

        if not self._casting.allow_drag_and_drop():
            return
        dropable_objects = [o for o in objects
                            if isinstance(o, (Asset, CastingItem)) and not o.oid().startswith(self._casting.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._casting._mng.parent.name())

    def run(self, objects, urls):
        from ..asset import Asset
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem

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


class AddSetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        from smks_studio.flow.burrow.project.set import Set
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem
        if not self._casting.allow_drag_and_drop():
            return

        droppable_objects = [o for o in objects
                             if isinstance(o, (Set, CastingItem)) and not o.oid().startswith(self._casting.oid())]
        if not droppable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in droppable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._casting._mng.parent.name())

    def run(self, objects, urls):
        from smks_studio.flow.burrow.project.set import Set
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem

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
        self._casting.touch()


class AddMissingAssetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        from ..asset import Asset
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem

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
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem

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


class ManageCastingAction(SmksAction):
    ICON = "casting"
    _casting = flow.Parent()

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self.casting_manager = None

    def needs_dialog(self):
        return False

    def run(self, button):

        main_window = self.root().session().main_window_manager.main_window
        entity = self._casting.get_entity()
        casted = entity.casted.get()
        self.casting_manager = CastingManager(ref_entity=casted, managed_entity=entity, parent=main_window).show()


class Casting(SmksMap):

    # Todo: set the proper link
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/casting"
    ICON = 'casting'

    entity = flow.Parent()

    _update_set_content = flow.Child(UpdateSetContentInCasting)
    _add_asset = flow.Child(AddAssetToCasting)
    _add_set = flow.Child(AddSetToCasting)

    clean_casting = flow.Child(CleanCastingAction)
    remove_assets_action = flow.Child(RemoveAssetsAction).ui(hidden=True, label='Remove many assets')
    clear_casting = flow.Child(ClearCastingAction).ui(hidden=True)
    force_usable = flow.Param(False).ui(editor='bool')

    @classmethod
    def mapped_type(cls):
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem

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
            self.entity.casting_modified(items, type)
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
        return ["Namespace", "Origin", "Type", "Variation"]

    def _fill_row_cells(self, row, item):
        typename = None
        casted = item.casted.get()
        if casted:
            typename = casted.TYPENAME

        row.update(dict(
            Namespace=item.namespace.get() if casted else '/!\\ GHOST /!\\',
            Origin=item.origin.get(),
            Type=typename,
            Variation=item.is_variation()
        ))

    def _fill_row_style(self, style, item, row):
        casted = item.casted.get()

        if casted:
            style["Namespace_icon"] = ("icons.flow", casted.ICON)

        if not item.enabled.get():
            style['foreground-color'] = (80, 80, 80)
            if item.is_compound():
                style["foreground-color"] = color.COMET
            elif item.is_variation():
                style["foreground-color"] = color.SEA_GREEN

        else:
            if item.is_compound():
                style['foreground-color'] = color.INFO_COLOR
            elif item.is_variation():
                style["foreground-color"] = color.FOREST_GREEN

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
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem
        if asset is self.get_entity():
            logging.getLogger("kabaret.smks_studio").warning(
                "Cant add {} to its own casting".format(asset.name())
            )
            return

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

        for item in asset.casting.mapped_items():
            casting_item.casting.add(item.casted.get())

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
        if casting_item:
            casting_item.variation.set(True)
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
        return self.entity

    def allow_drag_and_drop(self):
        return True


class CastingManager(QtWidgets.QWidget):

    def __init__(self, ref_entity, managed_entity, parent=None):
        from kabaret.app import resources
        super().__init__(parent, QtCore.Qt.Window)

        self.setWindowTitle("Casting Manager")
        self.setWindowIcon(resources.get_icon(("icons.flow", "casting")))

        self.setLayout(QtWidgets.QVBoxLayout())
        casting_manager_widget = CastingManagerWidget(ref_entity, managed_entity)
        self.layout().addWidget(casting_manager_widget)


ARROW_ICON = resources.get_icon(("icons.flow", "arrow"))
ARROW_PIXMAP = resources.get_pixmap("icons.flow", "arrow")


class CastingList(QtWidgets.QListWidget):

    def __init__(self, parent=None):
        super(CastingList, self).__init__(parent)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self._item_context_menu_callback = None

    def set_item_context_callback(self, callback):
        self._item_context_menu_callback = callback

    def contextMenuEvent(self, event):
        pos = event.pos()
        item_widget = self.itemAt(pos)
        if item_widget and self._item_context_menu_callback:
            self._item_context_menu_callback(item_widget)

    def selectionChanged(self, selected, deselected):
        super(CastingList, self).selectionChanged(selected, deselected)

        try:
            import maya.cmds as cmds
            len(cmds.fileInfo(query=True))  # handle completion kit
        except (ImportError, TypeError):
            pass
        else:
            from ..utils import list_objects_in_namespace
            selected_contents = []
            for selected in self.selectedItems():
                meshes = []
                for mesh in cmds.ls(cmds.namespaceInfo(selected.text(), ls=True), visible=True):
                    shape = cmds.listRelatives(mesh, shapes=True, fullPath=True)
                    if shape:
                        shape = shape[-1]
                        shape_type = cmds.nodeType(shape) or ''
                        try:
                            if 'mesh' in (cmds.nodeType(shape) or ''):
                                meshes.append(mesh)
                            if 'gpu' in shape_type:
                                meshes.append(mesh)
                                meshes += cmds.listRelatives(mesh, p=True)
                        except RuntimeError:
                            pass
                        else:
                            if len(meshes) > 10:
                                break
                selected_contents += meshes
            cmds.select(list(selected_contents))


class CastingLists(QtWidgets.QWidget):

    def __init__(self, casting_manager):
        super(CastingLists, self).__init__(casting_manager)
        self.setStyleSheet("QWidget {"
                           "    background: rgb(30, 30, 50);"
                           "    color: rgb(255, 255, 224);"
                           "}"
                           
                           "QToolTip {"
                           "   background-color: rgb(255, 255, 255"
                           "   color: rgb(255, 255, 224);"
                           "}"
                           )
        self._items = []
        self._casting_manager = casting_manager

        layout = QtWidgets.QHBoxLayout()
        self.setLayout(layout)
        self._uncasted_list = CastingList()
        self._casted_list = CastingList()
        self._add_button = QtWidgets.QPushButton()
        self._add_button.setToolTip("Add to casting")
        self._add_button.setIcon(ARROW_ICON)
        self._remove_button = QtWidgets.QPushButton()
        self._remove_button.setToolTip("Remove from casting")
        t = QtGui.QTransform()
        t.rotate(180)
        _image = QtGui.QPixmap(ARROW_PIXMAP)
        _transformed_image = _image.transformed(t)
        self._remove_button.setIcon(_transformed_image)

        buttons = QtWidgets.QWidget()
        buttons.setStyleSheet("QAbstractButton {"
                              "     background: rgb(50, 50, 80);"
                              "}"
                              "QAbstractButton::checked {"
                              "     background: rgb(20, 20, 50);"
                              )

        buttons_layout = QtWidgets.QVBoxLayout()
        buttons.setLayout(buttons_layout)

        casted_group = QtWidgets.QGroupBox("Casted")
        casted_group.setLayout(QtWidgets.QVBoxLayout())
        casted_group.layout().addWidget(self._casted_list)

        uncasted_group = QtWidgets.QGroupBox("Uncasted")
        uncasted_group.setLayout(QtWidgets.QVBoxLayout())
        uncasted_group.layout().addWidget(self._uncasted_list)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self._add_button)
        buttons_layout.addWidget(self._remove_button)
        buttons_layout.addStretch()

        layout.addWidget(uncasted_group, 40)
        layout.addWidget(buttons, 10)
        layout.addWidget(casted_group, 40)

        self.configure_widgets()

    def configure_widgets(self):
        for list in (self._uncasted_list, self._casted_list):
            list.setSortingEnabled(True)
            list.setSelectionMode(list.ExtendedSelection)
        self._add_button.clicked.connect(self.cast_selected)
        self._remove_button.clicked.connect(self.uncast_selected)
        # self._uncasted_list.customContextMenuRequested.connect(self._on_casting_tree_context_menu)

    def cast_selected(self):
        casted = dict()
        for selected in self._uncasted_list.selectedItems():
            self._uncasted_list.takeItem(self._uncasted_list.row(selected))
            self._casted_list.addItem(selected)
            casted[selected._namespace] = selected._casting_info
        self._casting_manager.cast(casted)

    def uncast_selected(self):
        casted = dict()
        for selected in self._casted_list.selectedItems():
            self._casted_list.takeItem(self._casted_list.row(selected))
            self._uncasted_list.addItem(selected)
            casted[selected._namespace] = selected._casting_info
        self._casting_manager.uncast(casted)

    def apply_filter(self, filter):
        filter = filter.lower()
        if not filter:
            for item in self._items:
                item.setHidden(False)
        else:
            for item in self._items:
                if filter in item.text().lower():
                    item.setHidden(False)
                else:
                    item.setHidden(True)

    def clear(self):
        self._uncasted_list.clear()
        self._casted_list.clear()

    def set_casting(self, casting):
        self._items = []

        for namespace, info in casting.items():
            item = QtWidgets.QListWidgetItem()
            self._uncasted_list.addItem(item)
            item.setText(namespace)
            item._casting_info = info
            item._namespace = namespace
            self._items.append(item)

    def enable(self):
        self._add_button.setEnabled(True)
        self._remove_button.setEnabled(True)

    def disable(self):
        self._add_button.setEnabled(False)
        self._remove_button.setEnabled(False)

    def update_casted(self, casting):
        to_cast = []
        to_uncast = []

        count = self._casted_list.count()
        row = 0
        while row < count:
            item = self._casted_list.item(row)
            if item.text() not in casting:
                item = self._casted_list.takeItem(row)
                count -= 1
                to_uncast.append(item)
            else:
                row += 1

        count = self._uncasted_list.count()
        row = 0
        while row < count:
            item = self._uncasted_list.item(row)
            if item.text() in casting:
                item = self._uncasted_list.takeItem(row)
                count -= 1
                to_cast.append(item)
            else:
                row += 1

        for item in to_cast:
            self._casted_list.addItem(item)
        for item in to_uncast:
            self._uncasted_list.addItem(item)


class CastingManagerWidget(QtWidgets.QWidget):

    def __init__(self, ref_entity, managed_entity, parent=None):
        super().__init__(parent)
        self.ref_entity_with_casting = ref_entity
        self.managed_entity = managed_entity
        self._casting_info = None

        self.setLayout(QtWidgets.QVBoxLayout())

        self.casting_lists = CastingLists(self)
        self.filter_field = QtWidgets.QLineEdit(self)
        self.filter_field.setPlaceholderText("Filter...")
        self.filter_field.editingFinished.connect(self._filter_casting)
        self.filter_field.setShortcutEnabled(QtGui.QKeySequence.Undo, False)

        self.layout().addWidget(self.filter_field)
        self.layout().addWidget(self.casting_lists)

        self.init_casting()

    def init_casting(self):
        self.update_casting()
        self.casting_lists.update_casted(self.managed_entity.casting.mapped_names())

    def _filter_casting(self):
        self.apply_filter(self.filter_field.text())

    def apply_filter(self, string_filter):
        self.casting_lists.apply_filter(string_filter)

    def cast(self, casted):
        for item in casted.values():

            kabaret_object = self.managed_entity.root().get_object(item["asset_oid"])

            self.managed_entity.casting.add(
                kabaret_object,
                item["ref_id"]
            )

    def uncast(self, casted):
        print(casted)
        for item in casted.values():
            if self.managed_entity.casting.has_mapped_name(item["namespace"]):
                self.managed_entity.casting.remove(item["namespace"])

    def update_casting(self):
        self.casting_lists.clear()

        if not self._casting_info:
            self._casting_info = self.ref_entity_with_casting.get_casting_info()
        self.casting_lists.set_casting(self._casting_info)

    def get_casting_info(self):
        return self._casting_info


class ItemCasting(Casting):

    casting_item = flow.Parent()
    manage_casting_action = flow.Child(ManageCastingAction)


    def add(self, asset, cast_id=None, origin='', parent=None, enabled=True):
        from smks_studio.flow.burrow.project.asset import Asset
        parent_casted_assets = self.get_parents_items_casted_assets()

        grand_parent = self.get_root_item().get_entity().get_entity()
        if isinstance(asset, Asset):
            parent_casted_assets.append(grand_parent)

        if asset in parent_casted_assets:
            logging.getLogger("kabaret.smks_studio").warning(
                "Asset {} is already casted in one of it's parents, "
                "can't add it to casting of {} (would create an infinite cycle)".format(
                    asset.name(),
                    self.casting_item.name()
                )
            )
            return
        super().add(asset, cast_id, origin, parent, enabled)

    def get_parents_items_casted_assets(self):

        parent_items = self.casting_item.get_recursive_parents_items()
        parent_items.append(self.casting_item)
        parent_items_casted_assets = [item.casted.get() for item in parent_items if item.casted.get()]
        return parent_items_casted_assets

    # def get_item_recursive_casting(self, item, asset_list=None):
    #     """
    #     Gets casting of item and casting of all of its casted items recursively
    #     """
    #     if not asset_list:
    #         asset_list = []
    #     for casting_item in item.casting.mapped_items():
    #         casted = casting_item.casted.get()
    #         if casted:
    #             asset_list.append(casted)
    #         asset_list.append(casted)
    #         return self.get_item_recursive_casting(casting_item, asset_list)
    #     return asset_list

    def get_root_item(self):
        from smks_studio.flow.burrow.project.casting.casting_items import CastingItem
        root_entity = self
        while isinstance(root_entity.get_entity(), CastingItem):
            root_entity = root_entity.get_entity()
        return root_entity

    def is_already_casted_by_parents(self, asset):
        """
        Checks if given asset is already casted by one of its parents
        """
        # Get all assets in casting recursively
        asset_recursive_casting = self.get_asset_recursive_casting(asset)

        casted_parent_asset = self.casting_item.casted.get()
        if casted_parent_asset == asset:
            return True

        casting_item_parent = self.casting_item.get_entity()
        if isinstance(casting_item_parent, ItemCasting):
            return self.is_already_casted_by_parents(asset)
        else:
            return False

    def allow_drag_and_drop(self):
        return False
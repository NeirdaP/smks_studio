import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction
from smks_kabaret.values.overridable import OverridableComputed

# smks_studio.flow.organ imports
from ..bank.asset import Asset
from .casted_hair import CastedAssetHairTask
from .casted_cfx import CastedAssetCFXTask


class AddAssetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, (Asset, CastingItem)) and not o.oid().startswith(self._casting.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._casting.shot.name())

    def run(self, objects, urls):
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
                    self._casting.add_asset(asset, cast_id=cast_id)
        self._casting.touch()


class AddMissingAssetToCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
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
        return 'Add missing (%s) to %s' % (', '.join(labels), self._casting.shot.name())

    def run(self, objects, urls):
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
                    self._casting.add_asset(asset, cast_id=cast_id)
        self._casting.touch()


class RemoveAssetFromCasting(flow.ConnectAction):

    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        removable_objects = [o for o in objects if isinstance(o, Asset) and self._casting.has_asset(o)]
        if not removable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in removable_objects]
        return 'Remove %s from %s' % (', '.join(labels), self._casting.shot.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(o, Asset) and self._casting.has_asset(o):
                self._casting.remove_asset(o)
        self._casting.touch()


class AddCastingToCasting(flow.ConnectAction):
    
    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects if isinstance(o, Casting)]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add all assets from %s to %s' % (', '.join(labels), self._casting.shot.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(object, Casting):
                self._casting.add_casting(o)
        self._casting.touch()
        
class DuplicateCastingItemAction(flow.Action):

    ICON = 'add'

    _casting_item = flow.Parent()
    count = flow.Param(1)

    _CANCEL, _OK = "Cancel", "Duplicate"

    def __init__(self, parent, name):
        super(DuplicateCastingItemAction, self).__init__(parent, name)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Duplicate %r:" % self._casting_item.name())
        return [self._CANCEL, self._OK]

    def run(self, button):
        try:
            count = int(self.count.get())
        except:
            self.message.set("Please set a number")
            return self.get_result(close=False)

        casting = self._casting_item._casting
        casting.add_assets(self._casting_item.asset.get(), count)
        casting.touch()
        
class RemoveCastingItemAction(flow.Action):

    ICON = 'delete'

    _casting_item = flow.Parent()

    def __init__(self, parent, name):
        super(RemoveCastingItemAction, self).__init__(parent, name)

    def get_buttons(self):
        self.message.set('Confirm? (no undo...)')
        return ['Confirm']

    def run(self, button):
        if button != 'Confirm':
            self.message.set('Remove from casting canceled.')
            return

        casting = self._casting_item._casting
        casting.remove(self._casting_item.namespace.get())
        casting.touch()


class NeedsCFXChoices(flow.values.ChoiceValue):
    
    CHOICES = ['Default', 'Forced', 'Skipped']


class GotoAssetAction(flow.Action):
    
    _casting_item = flow.Parent()
    
    def get_buttons(self):
        try:
            self._casting_item.asset.get()
        except:
            self.message.set('Could not resolve asset path :/')
            return ['Show me the Casting Item']
        else: 
            return ['Mod', 'Facial', 'Setup', 'Hair', 'Shad Render']
        
    def run(self, button):
        if 'Casting' in button:
            dst = self._casting_item
        else:
            asset = self._casting_item.asset.get()
            dst = getattr(asset, button.lower().replace(' ', '_'))
        return self.get_result(goto=dst.oid())


class DisableCastingItemAction(SmksAction):
    _item = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._item.enabled.set(False)


class EnableCastingItemAction(SmksAction):
    _item = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._item.enabled.set(True)


class CastingItem(SmksObject):

    ICON = 'asset'

    _casting = flow.Parent()

    asset = flow.Connection(Asset)
    enabled = flow.BoolParam(True).ui(hidden=True)
    
    cast_id = flow.Param(0).ui(editable=False, hidden=True)
    namespace = flow.Param('').ui(editable=False)
    comment = flow.Param('').ui(hidden=True)
    
    disable_this_asset = flow.Child(DisableCastingItemAction).ui(hidden=True)
    enable_this_asset = flow.Child(EnableCastingItemAction).ui(hidden=True)
    duplicate_this_asset = flow.Child(DuplicateCastingItemAction).ui(hidden=True)
    remove_this_asset = flow.Child(RemoveCastingItemAction).ui(hidden=True)

    _is_static_override = flow.Param(None)
    _use_shading_scene_override = flow.Param(None)

    is_static = OverridableComputed().ui(editor='bool', label='Static',
                                         tooltip='If checked the asset will be baked in one frame')
    use_static_cache = OverridableComputed().ui(editor='bool',
                                         tooltip='If checked the asset will be baked in one frame')
    use_shading_scene = OverridableComputed().ui(editor='bool',
                                           tooltip='If checked the asset will import shading scene in lighting')

    with flow.group('Simulation'):
        hair = flow.Child(CastedAssetHairTask)
        needs_cfx = flow.Param('Default', NeedsCFXChoices)
        cfx = flow.Child(CastedAssetCFXTask)

    def compute_child_value(self, child_value):
        from ..bank.asset import BakableAssetConfig
        asset = self.asset.get()
        if child_value is self.is_static:
            if asset and isinstance(asset.asset_config, BakableAssetConfig):
                self.is_static.set(asset.asset_config.is_static.get())
        elif child_value is self.use_shading_scene:
            if asset and isinstance(asset.asset_config, BakableAssetConfig):
                self.use_shading_scene.set(asset.asset_config.use_shading_scene.get())
        elif child_value is self.use_static_cache:
            if asset and isinstance(asset.asset_config, BakableAssetConfig):
                self.use_static_cache.set(asset.shad_anim.use_static_cache.get())
        else:
            super(CastingItem, self).compute_child_value(child_value)
    
    def get_maya_namespace(self, for_dept=None):
        ns = self.namespace.get()
        if not for_dept:
            return ns
        name, id = ns.split('_')
        return '_'.join((name, 'For', for_dept, id))

    def get_anim_casting_infos(self):
        '''
        Returns:
            (bank_name, asset_type, asset_name, ref_index, ref_namespace, for_anim)
        for this casting item.
        '''
        ref_namespace = self.namespace.get()
        ref_index = self.cast_id.get()
        
        asset = self.asset.get()
        return (
            asset.bank.name(),
            asset.__class__.__name__,
            asset.name(),
            ref_index,
            ref_namespace,
            asset.get_for_anim_path(),
        )
    
    def get_shad_render_stage(self):
        asset = self.asset.get()
        return asset.shad_render.stage.filename.get()

    def get_shad_hair_stages(self):
        asset = self.asset.get()
        if not asset.asset_config.has_hair.get():
            return []
        hair_cache_stage = self.hair.hair_cache.get_VALID_vrak_filename()
        return [hair_cache_stage]

    def get_render_cam_name(self):
        asset = self.asset.get()
        return asset.asset_config.get_render_camera_name()
    
    def get_usable(self):
        if not self.enabled.get():
            return False
        try:
            asset = self.asset.get()
        except:
            return False
        try:
            return asset.usable.get()
        except:
            return False

    def _get_asset_comment(self):
        try:
            asset = self.asset.get()
        except:
            return ''
        try:
            ret = asset.comment.get()
        except:
            return ''
        else:
            return str(ret or '').strip()
            
    def get_comments(self):
        item_comment = str(self.comment.get() or '').strip()
        asset_comment = self._get_asset_comment()
        
        if item_comment and asset_comment:
            return '%s (%s)' % (item_comment, asset_comment)

        return item_comment+asset_comment
    
    def get_needs_cfx(self):
        try:
            asset = self.asset.get()
        except:
            return False

        return (
            self.needs_cfx.get() != 'Skipped'
            and 
            asset.asset_config.has_cfx.get()
        )
    
    def get_namespaced_anim_override_caches(self):
        try:
            asset = self.asset.get()
        except:
            return []
        
        ret = {}
        
        base_namespace = self.namespace.get()

        # Hair
        # namespace_suffix = '_HAIR'
        # -> no hair cache, it's VRAK managed...

        #CFX
        namespace_suffix = '_CFX'
        if self.needs_cfx.get() != 'Skipped' and asset.asset_config.has_cfx.get():
            path = self.cfx.cfx_export.get_direct_read_path()
            # only feed path that are ready to use:
            if os.path.exists(path):
                ret[base_namespace+namespace_suffix] = path
            
        return ret

    def get_namespaced_static_caches(self):
        try:
            asset = self.asset.get()
        except:
            return []

        ret = {}

        if not asset.shad_anim.use_static_cache.get():
            return ret

        base_namespace = self.namespace.get()

        namespace_suffix = '_STATIC'
        path = asset.shad_anim.static_cache.get_direct_read_path()
        # only feed path that are ready to use:
        if os.path.exists(path):
            ret[base_namespace + namespace_suffix] = path

        return ret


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

class ToggleMoreInfosAction(flow.Action):
    
    _casting = flow.Parent()
    
    def __init__(self, *args, **kwargs):
        super(ToggleMoreInfosAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False
    
    def run(self, button):
        self._casting.do_toggle_more_infos()
        self._casting.touch()


class InitializeAllHairAction(flow.Action):
    ICON = 'init-file'
    _casting = flow.Parent()

    def get_buttons(self):
        self.message.set(
            "This will initialize all hair scenes for assets configured with Hair. It will erase all the previous work on those scene !"
        )
        return ['Confirm','Cancel']

    def run(self, button):
        if button != 'Confirm':
            return

        for name in self._casting.mapped_names():
            casted_item = self._casting.get_mapped(name)
            asset = casted_item.asset.get()
            if asset is None :
                continue
            has_hair = asset.asset_config.has_hair.get()
            if has_hair:
                casted_item.hair.initialize_scene.submit.run(None)

class BakeAllHairAction(flow.Action):

    _casting = flow.Parent()

    def get_buttons(self):
        self.message.set("This will bake all asset's hair scenes.")
        return ['Confirm','Cancel']

    def run(self, button):
        if button != 'Confirm':
            return

        for name in self._casting.mapped_names():
            casted_item = self._casting.get_mapped(name)
            asset = casted_item.asset.get()
            if asset is None :
                continue
            has_hair = asset.asset_config.has_hair.get()
            if has_hair:
                casted_item.hair.bake_hair.submit.run(None)

class InitializeAllForCFXAction(flow.Action):
    ICON = 'init-file'
    _casting = flow.Parent()
    
    def get_buttons(self):
        self.message.set(
            'This will initialize the For-CFX scenes for each asset configured with CFX.\n(The CFX Scene will probably need to be re-worked...)'
        )
        return ['Confirm', 'Cancel']
    
    def run(self, button):
        if button != 'Confirm':
            return
        
        err_msgs = []
        for name in self._casting.mapped_names():
            casted_item = self._casting.get_mapped(name)
            asset = casted_item.asset.get()
            if asset is None :
                err_msgs.append('Problem with asset in %r' % (name,))
                continue
            has_cfx = asset.asset_config.has_cfx.get()
            if has_cfx:
                casted_item.cfx.init_for_cfx.submit.run_without_confirm()
        
        if err_msgs:
            self.message.set('<font color=red><h2>ERRORS</h2></font><br>'+'<br>'.join(err_msgs))
            return self.get_result(close=False)
        else:
            return self.get_result()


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


class Casting(SmksMap):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/casting"
    ICON = 'casting'

    shot = flow.Parent()

    _add_asset = flow.Child(AddAssetToCasting)
    _remove_asset = flow.Child(RemoveAssetFromCasting)
    _add_missing = flow.Child(AddMissingAssetToCasting)
    _add_casting = flow.Child(AddCastingToCasting)
    
    toggle_more_infos = flow.Child(ToggleMoreInfosAction).ui(group='ui')
    initialize_all_hair = flow.Child(InitializeAllHairAction).ui(group='batch_action')
    bake_all_hair = flow.Child(BakeAllHairAction).ui(group='batch_action')
    initialize_all_for_cfx = flow.Child(InitializeAllForCFXAction).ui(group='batch_action')

    remove_assets_action = flow.Child(RemoveAssetsAction).ui(hidden=True, label='Remove many assets')
    clear_casting = flow.Child(ClearCastingAction).ui(hidden=True)
    force_usable = flow.Param(False).ui(editor='bool')

    @classmethod
    def mapped_type(cls):
        return CastingItem

    def __init__(self, *args, **kwargs):
        super(Casting, self).__init__(*args, **kwargs)
        self._extended_infos = False
        
    def do_toggle_more_infos(self):
        self._extended_infos = not self._extended_infos
        
    def columns(self):
        return ['Namespace', 'Bank']+(self._extended_infos and ['Usable', 'Hair', 'CFX', 'Comments'] or [])

    def remove_assets(self, names):
        for name in names:
            self.remove(name)
        self.touch()

    def _fill_row_cells(self, row, item):
        extended_infos = self._extended_infos
        # force_usable = self.force_usable.get()
        asset = item.asset.get()

        if asset is not None:
            bank = asset.bank
            bankp = bank._banks
            bank = '/'.join((bankp.name(), bank.name()))
        else:
            bank = 'NONE'

        if extended_infos:
            row.update(dict(
                Usable=item and 'Forced' or item.get_usable() and 'Yep' or 'Nope :/',
                Hair=item.hair.text_summary(),
                CFX=item.cfx.text_summary(),
                Comments=item.get_comments(),
            ))

        row['Namespace'] = item.name()
        row['Bank'] = bank

    def _fill_row_style(self, style, item, row):
        if not item.enabled.get():
            style['foreground-color'] = (80, 80, 80)
            style['Bank_foreground-color'] = (80, 80, 80)
    
    def add(self, asset_name, cast_id=None):
        if cast_id is None:
            cast_id = self.get_next_id(asset_name)
        namespace = self.make_namespace(asset_name, cast_id)
        casting_item = super(Casting, self).add(namespace)

        casting_item.cast_id.set(cast_id)
        casting_item.namespace.set(namespace)

        return casting_item

    def multi_add(self, asset_name, count):
        cast_id = self.get_next_id(asset_name)
        casting_items = []
        for i in range(count):
            casting_items.append(self.add(asset_name, cast_id+i))
        return casting_items

    def accepts_asset(self, asset):
        # TMP FOR MAX (use cases needed for film's bank assets...)
        return True

        # if asset.bank.is_film_bank():
        #     if not asset.bank.get_film() == self.shot.sequence.film:
        #         return False
        # return True
    
    def add_asset(self, asset, cast_id=None):
        if not self.accepts_asset(asset):
            raise ValueError('Asset %r not from project bank nor from this film bank.' % (asset.name(),))
        casting_item = self.add(asset.name(), cast_id)
        casting_item.asset.set(asset)

    def add_assets(self, asset, count):
        if not self.accepts_asset(asset):
            raise ValueError('Asset %r not from project bank nor from this film bank.' % (asset.name(),))
        casting_items = self.multi_add(asset.name(), count)
        for item in casting_items:
            item.asset.set(asset)

    def remove_asset(self, asset):
        next_id = self.get_next_id(asset.name())
        last_id = next_id-1
        namespace = self.make_namespace(asset.name(), last_id)
        casting_item = self.get_mapped(namespace)
        casting_item.asset.set(None)
        self.remove(namespace)

    def add_casting(self, casting):
        raise NotImplementedError()
    
    def clear(self):
        for namespace in self.mapped_names():
            casting_item = self.get_mapped(namespace)
            casting_item.asset.set(None)
            self.remove(namespace)

    def make_namespace(self, asset_name, cast_id):
        return '%s_id%s' % (asset_name, cast_id)

    def get_next_id(self, asset_name):
        names = self.mapped_names()
        max_index = -1
        for name in names:
            if name.startswith(asset_name+'_id'):
                name, index = name.split('_id')
                index = int(index)
                max_index = max(max_index, index)
        return max_index + 1

    def has_asset(self, asset):
        for name in self.mapped_names():
            if name.startswith(asset.name()+'_id'):
                return True
        return False

    def get_maya_namespaces(self, for_dept=None):
        '''
        Used by the Bake files.
        The for_dept param can be None or a string like 'Anim' (used by the old pipe)
        '''
        ret = []
        for namespace in self.mapped_names():
            casting_item = self.get_mapped(namespace)
            ret.append(casting_item.get_maya_namespace(for_dept))
        return ret
    
    def get_anim_casting_infos(self, usable_only=True):
        '''
        Returns a list of:
            (bank_name, asset_type, asset_name, ref_index, ref_namespace, for_anim)
        per casted asset.
        '''
        force_usable = self.force_usable.get()
        ret = [ 
            casting_item.get_anim_casting_infos() 
            for casting_item in self.mapped_items()
            if force_usable or (not usable_only or casting_item.get_usable()) 
        ]
        return ret
    
    def get_casted_vrak_stages(self, usable_only=True):
        '''
        Returns the list of shad render stages casted here.
        '''
        force_usable = self.force_usable.get()
        ret = []
        for casting_item in self.mapped_items():
            if force_usable or (not usable_only or casting_item.get_usable()):
                stage = casting_item.get_shad_render_stage()
                if stage not in ret:
                    ret.append(stage)
                hair_stages = casting_item.get_shad_hair_stages()
                for stage in hair_stages:
                    if stage not in ret:
                        ret.append(stage)
        return ret

    def get_blast_camera_names(self):
        '''
        Returns a list of (namespaced) camera names usable for blast.
        '''
        return ["%s:camera" % casting_item.namespace.get()
                for casting_item in self.mapped_items() if casting_item.get_render_cam_name()]

    def get_render_camera_names(self):
        '''
        Returns a list of (namespaced) camera names usable for render.
        '''
        ret = [casting_item.get_render_cam_name() for casting_item in self.mapped_items()]
        return [ i for i in ret if i is not None ]
    
    def get_cfx_asset_namespaces(self):
        '''
        Returns a list of namespace (asset_idX) that requires a CFX scene.
        '''
        ret = [casting_item.namespace.get() for casting_item in self.mapped_items() if casting_item.get_needs_cfx()]
        return ret
    
    def get_namespaced_anim_override_caches(self):
        '''
        Returns a list of alembic files with shapes that should replace the ones from anim bake.
        (Path is VALID and in the repo)
        '''
        ret = {}
        [ret.update(casting_item.get_namespaced_anim_override_caches()) for casting_item in self.mapped_items()]
        return ret

    def get_namespaced_static_caches(self):
        '''
        Returns a dict of namespace->alembic_files with static content to use in the cook scene.
        '''
        ret = {}
        [ ret.update(casting_item.get_namespaced_static_caches()) for casting_item in self.mapped_items() ]
        return ret

    def _sync_with_disk(self, logger, maya_scene_path):
        import re
        import os

        namespace_pattern = re.compile("\"\w+\d+\" -rfn \"(.*)RN\"")
        file_pattern = re.compile("\"P:/KABARET_PROJECTS(.*).ma\"")
        if os.path.isfile(maya_scene_path):
            self.clear()
            with open(maya_scene_path) as fd:
                for line in fd:
                    if 'setAttr' in line:
                        break
                    if not line.startswith('file -rdi'):
                        continue
                    namespace = namespace_pattern.search(line)
                    if not namespace:
                        logger("Cannot find namespace in maya referencing for %r" % self.name())
                        continue
                    filename = file_pattern.search(line)
                    if not filename:
                        logger("Cannot find file path in maya referencing for %r" % self.name())
                        continue
                    namespace = namespace.group(1)
                    filename = filename.group(1)
                    oid = filename.replace('/WORK', '').split('/shad', 1)[0]
                    for asset_type in ['CAMS', 'PROPS', 'CHARS', 'SETS', 'LIGHTSETS']:
                        if asset_type in oid:
                            oid = oid.replace(asset_type, 'assets')
                    try:
                        asset = self.root().session().get_actor('Flow').get_object(oid)
                    except (flow.MappedNameError, flow.MissingRelationError):
                        logger("Setting casting: ", oid, "does not exist, this asset has been skipped")
                    else:
                        if namespace not in self.mapped_names():
                            try:
                                self.add_asset(asset, cast_id=int(namespace.split('_id', 1)[-1]))
                            except ValueError:
                                logger("Setting casting: ", namespace, " already exists, this asset has been skipped")
                        else:
                            logger("Setting casting: ", namespace, " already exists, this asset has been skipped")
        logger(" Sync Casting of", self.oid(), "done")

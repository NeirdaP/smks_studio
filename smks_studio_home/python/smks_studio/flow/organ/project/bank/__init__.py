# lib imports
import kabaret.flow as flow

from smks_kabaret.values.user_value import CustomizableParam

# smks_studio.flow.organ imports
from ...file.path import FolderMixin
from ...file.browsing.browser import Browser

from .asset import Asset, Char, Prop, Set, LightSet, Cam, _CrossProjectAssetRef_
from .shared_vsl import SharedVSL
from ..settings import ImageSettings, MayaSettings, LightingRenderSettings, CompoRenderSettings, Settings

from ...utils.flow_utils import SyncWithDiskAction

from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction


DEFAULT_CAM_CONTENT = "createNode transform -n \"CAMERA_ROOT\";\n" \
    "createNode transform -n \"%(name)s\" -p \"CAMERA_ROOT\";\n" \
        "addAttr -ci true -sn \"CAM_INFO\" -ln \"CAM_INFO\" -min 0 -max 1 -en \"off:on\" -at \"enum\";\n" \
        "addAttr -ci true -sn \"NEAR_FAR\" -ln \"NEAR_FAR\" -min 0 -max 1 -en \"off:on\" -at \"enum\";\n" \
        "addAttr -ci true -sn \"FOCUS\" -ln \"FOCUS\" -min 0 -max 1 -en \"off:on\" -at \"enum\";\n" \
        "setAttr \".t\" -type \"double3\" -40.5077 19.7361 14.7436 ;\n" \
        "setAttr \".r\" -type \"double3\" -24.6 -70 0.0 ;\n" \
        "setAttr -cb on \".CAM_INFO\" 1;\n" \
        "setAttr -cb on \".NEAR_FAR\";\n" \
        "setAttr -cb on \".FOCUS\";\n" \
        "setAttr -cb on \".FrameDisplay\" 2;\n" \
    "createNode camera -n \"%(name)sShapef\" -p \"%(name)s\";\n" \
        "setAttr -k off \".v\";\n" \
        "setAttr \".rnd\" no;\n" \
        "setAttr \".cap\" -type \"double2\" 1.6797 0.945 ;\n" \
        "setAttr \".ff\" 0;\n" \
        "setAttr \".ovr\" 1.3;\n" \
        "setAttr \".fl\" 50.0;\n" \
        "setAttr \".ncp\" 0.001;\n" \
        "setAttr \".fcp\" 100000;\n" \
        "setAttr \".fd\" 30.2354;\n" \
        "setAttr \".coi\" 47.41062;\n" \
        "setAttr \".ow\" 30;\n" \
        "setAttr \".imn\" -type \"string" "%(name)s1\";\n" \
        "setAttr \".den\" -type \"string" "%(name)s1_depth\";\n" \
        "setAttr \".man\" -type \"string" "%(name)s1_mask\";\n" \
        "setAttr \".dr\" yes;\n"


class _CreateAssetAction(flow.Action):

    _assets = flow.Parent()
    asset_name = flow.Param('')

    ASSET_TYPE = None # must be set in subclasses

    CANCEL, OK, OK_GOTO = 'Cancel', 'Create', 'Create and Open'

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST)

    def get_buttons(self):
        return [self.CANCEL, self.OK, self.OK_GOTO]

    def needs_dialog(self):
        return True

    def run(self, button):
        asset_name = str(self.asset_name.get().strip()) # be sure to avoid unicodes!!
        if not asset_name:
            self.message.set('Please enter an Asset Name')
            return self.get_result(close=False)

        asset_names = self._assets.mapped_names()
        if asset_name in asset_names:
            self.message.set('The Asset %r already exists in %s.' % (asset_name, self._assets.name()))
            return

        asset = self._assets.add(asset_name, self.ASSET_TYPE)
        self._assets.touch()

        self.message.set('Asset %r Created.' % (asset_name,))
        self.asset_name.set('')

        if button == self.OK_GOTO:
            return self.get_result(goto=asset.oid())
        else:
            return self.get_result(close=False)


class CreateCharAction(_CreateAssetAction):

    ASSET_TYPE = Char

class CreatePropAction(_CreateAssetAction):

    ASSET_TYPE = Prop

class CreateSetAction(_CreateAssetAction):

    ASSET_TYPE = Set

class CreateLightsetAction(_CreateAssetAction):

    ASSET_TYPE = LightSet


class CreateCamAction(_CreateAssetAction):

    ASSET_TYPE = Cam

    def run(self, button):
        import time
        if button == self.CANCEL:
            return
        asset_name = self.asset_name.get()
        result = super(CreateCamAction, self).run(button)
        if not self._assets.has_mapped_name(asset_name):
            return result
        asset = self._assets.get_mapped(asset_name)
        asset.usable.set(True)
        for_anim_scene = asset.shad_anim.for_anim_scene
        for_anim_scene.do_add_to_reversion()
        env = for_anim_scene.maya_edit.get_environment()
        if not env:
            raise RuntimeError("Maya environment is not set correctly ! Please refer to your lead.")
        time.sleep(2)  # delay for server acknowledgement
        camera_name = "render_%s" % asset_name.lower()
        with open(for_anim_scene.filename.get(), 'w') as fp:
            fp.write(
                env.empty_file_content(for_anim_scene.filename.get())
            )
            fp.write(
                DEFAULT_CAM_CONTENT % dict(name=camera_name)
            )
        for_anim_scene.do_publish("Auto Cam Creation", True)
        asset.asset_config.render_cam_name.set("AnimBake:%s" % camera_name)
        return result



class AssetTypeChoice(flow.values.ChoiceValue):

    CHOICES = {
        CreateCharAction.ASSET_TYPE.__name__: CreateCharAction.ASSET_TYPE,
        CreatePropAction.ASSET_TYPE.__name__: CreatePropAction.ASSET_TYPE,
        CreateSetAction.ASSET_TYPE.__name__: CreateSetAction.ASSET_TYPE,
        CreateLightsetAction.ASSET_TYPE.__name__: CreateLightsetAction.ASSET_TYPE,
        CreateCamAction.ASSET_TYPE.__name__: CreateCamAction.ASSET_TYPE,
    }

    def choices(self):
        return self.CHOICES.keys()

    def get_asset_type(self):
        return self.CHOICES[self.get()]


class CreateOneAssetAction(_CreateAssetAction):

    type = flow.Param(next(iter(AssetTypeChoice.CHOICES.keys())), AssetTypeChoice)

    def get_buttons(self):
        self.message.set("Enter the new asset name:")
        return super(CreateOneAssetAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        asset_name = str(self.asset_name.get())  # be sure to avoid unicodes!!
        if not asset_name:
            self.message.set("<font color='red'>Please enter the new asset name:</font>")
            return self.get_result(close=False)

        asset_names = self._assets.mapped_names()
        if asset_name in asset_names:
            self.message.set("<font color='red'>The Asset %r already exists in %s.</font>"
                             % (asset_name, self._assets.name()))
            return self.get_result(close=False)

        new_asset = self._assets.add(asset_name, self.type.get_asset_type())
        self._assets.touch()

        self.message.set('Asset %r Created.' % (asset_name,))
        self.asset_name.set('')
        if button == self.OK_GOTO:
            return self.get_result(goto=new_asset.oid())
        return self.get_result()


class CreateMultiAction(_CreateAssetAction):

    type = flow.Param(next(iter(AssetTypeChoice.CHOICES.keys())), AssetTypeChoice)

    def get_buttons(self):
        self.message.set("Enter assets names separated by space")
        return ['Cancel', 'Create']

    def run(self, button):
        if button == 'Create':
            for name in self.asset_name.get().replace('\n', ' ').split(' '):
                asset_name = str(name.strip())  # be sure to avoid unicodes!!
                if not asset_name:
                    continue

                asset_names = self._assets.mapped_names()
                if asset_name in asset_names:
                    self.message.set('The Asset %r already exists in %s.' % (asset_name, self._assets.name()))
                    continue

                self._assets.add(asset_name, self.type.get_asset_type())
                self._assets.touch()

                self.message.set('Asset %r Created.' % (asset_name,))
                self.asset_name.set('')
        return self.get_result()


class CreateFromAction(_CreateAssetAction):

    from_asset = flow.Connection()
    with_cases = flow.Param(True).ui(editor='bool')

    status = flow.Param('').ui(editor='textarea', editable=False, html=True)
    CANCEL, OK = "Cancel", "Create"

    def needs_dialog(self):
        self.from_asset.set(None)
        self.status.set("Status:\n<br>")
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if not self.asset_name.get():
            self.status.set("<font color='red'>Please set a name !</font>")
            return self.get_result(close=False)
        if self._assets.has_mapped_name(self.asset_name.get()):
            self.status.set("<font color='red'>Asset name is already taken !</font>")
            return self.get_result(close=False)
        if not self.from_asset.get():
            self.status.set("<font color='red'>Please set a valid asset !</font>")
            return self.get_result(close=False)

        asset_name = str(self.asset_name.get().strip())
        self.ASSET_TYPE = self.from_asset.get().__class__
        super(CreateFromAction, self).run(button)
        asset = self._assets.get_mapped(asset_name)
        asset.grab_from_asset.from_asset.set(self.from_asset.get())
        asset.grab_from_asset.with_cases.set(self.with_cases.get())
        asset.grab_from_asset.warned = asset.grab_from_asset.sources() # bypass warning
        asset.grab_from_asset.run(asset.grab_from_asset.OK)
        self.status.set(asset.grab_from_asset.status.get())
        return self.get_result(close=False)
        

CreateFromAction.from_asset.related_type = _CrossProjectAssetRef_


class ToggleChoiceSelectionAction(flow.Action):

    _choice = flow.Parent()
    _choices = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._choice.is_selected.set(not self._choice.is_selected.get())
        self._choices.touch()
        return self.get_result(close=False)


class AssetChoice(flow.SessionObject):

    is_selected = flow.Param(False).ui(editor='bool')
    select = flow.Child(ToggleChoiceSelectionAction).ui(label='Select/Deselect')


class AssetsChoices(flow.DynamicMap):

    _assets = flow.Parent(2)

    @classmethod
    def mapped_type(cls):
        return AssetChoice

    def _fill_row_style(self, style, item, row):
        if item.is_selected.get():
            style['icon'] = ('icons.gui', 'opened_garbage')
        else:
            style['icon'] = ('icons.gui', 'empty')

    def mapped_names(self, page_num=0, page_size=None):
        return self._assets.mapped_names(page_num, page_size)

    def get(self):
        selected = []
        for item in self.mapped_items():
            if item.is_selected.get():
                selected.append(item)
        return selected

    def set(self, asset_names):
        selected = []
        for item in self.mapped_items():
            item.is_selected.set(item.name() in asset_names)
        return selected


class RemoveAssetsAction(flow.Action):

    _assets = flow.Parent()

    assets = flow.Child(AssetsChoices).ui(show_filter=True)
    password = flow.SessionParam('').ui(editor='password')

    MESSAGE = "<font color='orange'>WARNING: this action is not undoable</font>\n<br>" \
              "Select the assets you want to remove (right-click > Select):"
    CANCEL, OK = 'Cancel', 'Go for it man !'

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(self.MESSAGE)
        self.password.set('')
        self.assets.set([])
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button != self.CANCEL:
            if self.password.get() != "FUCKIT":
                self.message.set(self.MESSAGE + "\n<br><font color='red'>Wrong password :p</font>")
                return self.get_result(close=False)
            for asset in self.assets.get():
                self._assets.remove(asset.name())
            self._assets.touch()

            
class Assets(flow.Map, FolderMixin):

    ICON = 'asset'

    bank = flow.Parent()
    
    create_asset = flow.Child(CreateOneAssetAction)
    create_cam = flow.Child(CreateCamAction)
    create_multi = flow.Child(CreateMultiAction)
    create_from = flow.Child(CreateFromAction)

    remove_assets = flow.Child(RemoveAssetsAction).ui(group='Admin')

    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Asset

    def columns(self):
        return ['Name', 'Type']

    # TODO: sort rows
    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Type'] = type(item).__name__.rsplit('.', 1)[-1]

    def _fill_row_style(self, style, item, row):
        super(Assets, self)._fill_row_style(style, item, row)
        if type(item) == Char:
            style['icon'] = 'actor'
        if type(item) == Prop:
            style['icon'] = 'prop'
        if type(item) == Cam:
            style['icon'] = 'camera'
        if type(item) == Set:
            style['icon'] = 'set'

    def path_basename(self):
        return ''

    def _sync_with_disk(self, logger, recursive=False):
        asset_type_names = (
            'char',
            'prop',
            'set',
            'lightset',
            'cam',
        )
        for type_name in asset_type_names:
            self._sync_assets_with_disk(type_name, logger, recursive)

        logger('Done syncing', self.oid())

    def _sync_assets_with_disk(self, asset_type_name, logger, recursive):
        import os

        path = self.path()+'/'+(asset_type_name+'s').upper()
        if not os.path.isdir(path):
            logger('No', asset_type_name, 'found on disk')
            return

        folders = [
            name for name in
            os.listdir(path)
            if (
                '.' not in name
                and '-' not in name
                and os.path.isdir(path+'/'+name)
            )
        ]
        for name in folders:
            if name in self.mapped_names():
                logger(' skipping', name, '(already exists)')
            else:
                logger('Adding', asset_type_name, name)
                self.create_asset.type.set(asset_type_name.title())
                self.create_asset.asset_name.set(name)
                self.create_asset.run(None)
            if recursive:
                asset = self.get_mapped(name)
                asset._sync_with_disk(logger, recursive)

        logger('Done syncing', self.oid())


class BankSourcesFolder(Browser):
    _sources = flow.Parent()

    def get_root_path(self):
        return self._sources.path()


class Sources(flow.Object, FolderMixin):
    ICON = 'folder'
    _bank = flow.Parent()

    folder = flow.Child(BankSourcesFolder)


class PackReport(InGridConfig):

    _SEP = '----------'

    _pack = flow.Parent()

    COLUMNS = ["MOD", "FACIAL", "SETUP", "HAIR", "SHAD_ANIM", "SHAD_RENDER"]

    def __init__(self, *args, **kwargs):
        super(PackReport, self).__init__(*args, **kwargs)
        self._row_cache = None
        self._col_cache = None

    def clear_cache(self):
        self._row_cache = None
        self._col_cache = None

    def get_related_config_oids(self):
        return []  # self.root().project().get_ingrid_config_oids()

    def get_rows(self):
        if self._row_cache is not None:
            return self._row_cache

        rows = []
        for asset in self._pack.assets.mapped_items():
            asset_name = asset.name()
            rows.append(
                dict(
                    display=asset_name,
                    oid=asset.oid(),
                    bg=None,
                    fg=None,
                    icon=None
                )
            )

        self._row_cache = rows
        return rows

    def get_columns(self):
        columns = []
        for column in self.COLUMNS:
            columns.append(dict(
                display=column,
            ))
        return columns

    def get_cell(self, row, column):
        asset = self.get_rows()[row]['display']
        asset = self._pack.assets.get_mapped(asset)
        column = self.get_columns()[column]['display']

        bg = None
        fg = None
        oid = None
        display = getattr(asset, column.lower()).summary()

        return dict(
            display=display,
            oid=oid,
            bg=bg,
            fg=fg,
        )

class Bank(flow.Object, FolderMixin):

    ICON = 'bank'

    _banks = flow.Parent()
    
    shared_vsl = flow.Child(SharedVSL)
    assets = flow.Child(Assets).ui(show_filter=True, columns_width=(60, 40), auto_fit=False, sort_by="Name")
    pack_report = flow.Child(PackReport).ui(hidden=True)
    open_report = flow.Child(ShowInGridDialogAction)

    sources = flow.Child(Sources)
    settings = flow.Child(Settings)
    for_anim_script = CustomizableParam('')

    def get_asset_count(self):
        return len(self.assets)

    def get_ingrid_config_oids(self):
        return [
            self.pack_report.oid()
        ]
    
    def is_project_bank(self):
        return True
    
    def is_film_bank(self):
        return False
    
    def get_film(self):
        return None

    def get_settings(self):
        return self.settings

    def _sync_with_disk(self, logger, recursive):
        self.shared_vsl._sync_with_disk(logger, recursive)
        self.assets._sync_with_disk(logger, recursive)


class FilmBank(Bank):

    def is_project_bank(self):
        return False
    
    def is_film_bank(self):
        return True

    def get_film(self):
        return self._banks
    

class CreateBankAction(flow.Action):
    
    _banks = flow.Parent()
    bank_name = flow.Param('Bank')
    create_camera = flow.Param(False).ui(editor='bool')
    image = flow.Child(ImageSettings).ui(label="Image Settings")
    lighting_render = flow.Child(LightingRenderSettings).ui(label="Lighting Settings")
    compo_render = flow.Child(CompoRenderSettings).ui(label="Compo Settings")
    maya = flow.Child(MayaSettings).ui(label="Maya Settings")

    def needs_dialog(self):
        return True
    
    def run(self, button):
        bank_name = str(self.bank_name.get()).strip()
        
        bank_names = self._banks.mapped_names()
        if bank_name in bank_names:
            self.message.set('The Bank %r already exists.' % (bank_name,))
            return self.get_result(close=False)
        
        bank = self._banks.add(bank_name)
        bank.settings.set_settings(self)
        if self.create_camera.get():
            bank.assets.create_cam.asset_name.set("Camera")
            bank.assets.create_cam.run(bank.assets.create_cam.OK)

        self.message.set('Bank %r Created.' % (bank_name,))
        self._banks.touch()
        return self.get_result(goto=self._banks.get_mapped(bank_name).oid())


class ExistingBanksName(flow.values.ChoiceValue):

    _banks = flow.Parent(2)

    @classmethod
    def get_default(cls):
        return 'Bank'

    def __init__(self, *args, **kwargs):
        super(ExistingBanksName, self).__init__(*args, **kwargs)

    def choices(self):
        return self._banks.mapped_names()


class ConfirmAction(flow.Action):

    _action_to_do = flow.Parent()

    def get_buttons(self):
        self.message.set('Are you sure to do that ?')
        return ['do it !']

    def run(self, button):
        self._action_to_do.do_it(self)
        return self.get_result()


class RemoveBankAction(flow.Action):
    _banks = flow.Parent()

    bank_name = flow.Param('Bank', ExistingBanksName)
    confirm = flow.Child(ConfirmAction).ui(hidden=True)

    def needs_dialog(self):
        return True

    def run(self, button):
        bank_name = str(self.bank_name.get()).strip()

        bank_names = self._banks.mapped_names()
        if bank_name in bank_names:
            return self.get_result(next_action=self.confirm.oid())

        self.message.set('The bank %r doesn\'t exist.' % (bank_name,))
        return self.get_result(close=False)

    def do_it(self, action):
        bank_name = str(self.bank_name.get()).strip()
        self._banks.remove(bank_name)
        action.message.set('Bank %r Removed.' % (bank_name,))
        self._banks.touch()
        return self.get_result()


class Banks(flow.Map, FolderMixin):

    ICON = 'bank'

    project = flow.Parent()
    default_bank = flow.Connection(Bank)
    default_cam = flow.Connection(Cam)
    
    create_bank = flow.Child(CreateBankAction)
    remove_bank = flow.Child(RemoveBankAction)

    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Bank

    def columns(self):
        return ['Name', 'Asset Count']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        if item.get_asset_count():
            row['Asset Count'] = item.get_asset_count()
        else:
            row['Asset Count'] = "empty"
    
    def get_default_bank(self):
        bank = self.default_bank.get()
        if bank is None:
            bank = self.mapped_items()
            if bank:
                bank = bank[0]
            else:
                bank = None
        return bank

    def get_default_cam(self):
        cam = self.default_cam.get()
        if cam:
            return cam
        bank = self.get_default_bank()
        if bank:
            for asset in bank.assets.mapped_items():
                if isinstance(asset, Cam):
                    self.default_cam.set(asset)
                    return asset
        raise RuntimeError("There is no default camera in banks !")

    def _sync_with_disk(self, logger, recursive=False):
        import os

        path = self.path()
        folders = [
            name for name in
            os.listdir(path)
            if (
                '.' not in name
                and '-' not in name
                and os.path.isdir(path+'/'+name)
            )
        ]
        for name in folders:
            if name not in self.mapped_names():
                logger('Adding Bank', name)
                self.create_bank.bank_name.set(name)
                self.create_bank.run(None)
            else:
                logger(' skipping creation of', name, '(already exists)')
            if recursive:
                bank = self.get_mapped(name)
                bank._sync_with_disk(logger, recursive)

        logger('Done syncing', self.oid(), '(recursive=%r)'%(recursive,))

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserDepartments, UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST):
            return

        bank_departments = (UserDepartments.MOD, UserDepartments.SETUP, UserDepartments.SHADING)
        ui['hidden'] = all(dpt not in current_user['departments'] for dpt in bank_departments)

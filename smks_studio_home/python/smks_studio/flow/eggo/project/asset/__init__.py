"""
The Asset Module
"""

# lib imports
import kabaret.flow as flow

from smks_kabaret.flow import SmksMap, SmksAction

from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.file.path import FolderMixin

from smks_kabaret.values.choices import SmksMultiChoice

from .asset import Asset, Char, Prop, Env, AssetCategoryChoice

from smks_studio.utils.flow_utils import SyncWithDiskAction

try:
    from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction
except ImportError:
    InGridConfig, ShowInGridDialogAction = flow.Object, flow.Action


class _CreateAssetAction(SmksAction):

    _assets = flow.Parent()
    asset_name = flow.Param('')

    ASSET_TYPE = None  # must be set in subclasses
    ASSET_CATEGORY = None

    CANCEL, OK, OK_GOTO = 'Cancel', 'Create', 'Create and Open'

    def get_buttons(self):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST):
            self.message.set("<font color='orange'><b>Please ask your lead before creating an asset !</b></orange>")
        return [self.CANCEL, self.OK, self.OK_GOTO]

    def needs_dialog(self):
        return True

    def run(self, button):
        asset_name = str(self.asset_name.get().strip())  # be sure to avoid unicodes!!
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


class CreateEnvAction(_CreateAssetAction):

    ASSET_TYPE = Env


class AssetTypeChoice(flow.values.ChoiceValue):

    CHOICES = {
        CreateCharAction.ASSET_TYPE.__name__: CreateCharAction.ASSET_TYPE,
        CreatePropAction.ASSET_TYPE.__name__: CreatePropAction.ASSET_TYPE,
        CreateEnvAction.ASSET_TYPE.__name__: CreateEnvAction.ASSET_TYPE,
    }

    def choices(self):
        return self.CHOICES.keys()

    def get_asset_type(self):
        return self.CHOICES[self.get()]


class CreateAssetCategoryChoice(AssetCategoryChoice):

    create_asset_action = flow.Parent()

    def asset_type(self):
        return self.create_asset_action.type.get()


class CreateOneAssetAction(_CreateAssetAction):

    ICON = 'actor'

    type = flow.Param(next(iter(AssetTypeChoice.CHOICES.keys())), AssetTypeChoice).watched()
    category = flow.Param('', CreateAssetCategoryChoice)

    def child_value_changed(self, child_value):
        if child_value is self.type:
            self.category.touch()

    def get_buttons(self):
        self.message.set("Enter the new asset name:")
        return super(CreateOneAssetAction, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return
        asset_name = str(self.asset_name.get())  # be sure to avoid unicodes!!
        if not asset_name:
            self.message.set("<font color='#F05656'>Please enter the new asset name:</font>")
            return self.get_result(close=False)

        asset_names = self._assets.mapped_names()
        if asset_name in asset_names:
            self.message.set("<font color='#F05656'>The Asset %r already exists in %s.</font>"
                             % (asset_name, self._assets.name()))
            return self.get_result(close=False)

        if self.type.get() == 'Char':
            if self.category.get() == "Eggo":
                type_name = 'CH01_'
            elif self.category.get() == "Enemy":
                type_name = 'CH02_'
            else:
                type_name = 'CH03_'
        else:
            type_name = ''

        new_asset = self._assets.add(type_name + asset_name, self.type.get_asset_type())
        new_asset.category.set(self.category.get())
        self._assets.touch()

        self.message.set('Asset %r Created.' % (asset_name,))
        self.asset_name.set('')
        if button == self.OK_GOTO:
            return self.get_result(goto=new_asset.oid())
        return self.get_result()


class CreateMultiAction(_CreateAssetAction):

    ICON = 'actors'

    type = flow.Param(next(iter(AssetTypeChoice.CHOICES.keys())), AssetTypeChoice).watched()
    category = flow.Param('', CreateAssetCategoryChoice)

    def child_value_changed(self, child_value):
        if child_value is self.type:
            self.category.touch()

    def get_buttons(self):
        self.message.set("Enter asset names separated by space")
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

                new_asset = self._assets.add(asset_name, self.type.get_asset_type())
                new_asset.category.set(self.category.get())
                self._assets.touch()

                self.message.set('Asset %r Created.' % (asset_name,))
                self.asset_name.set('')
        return self.get_result()


class CreateFromAction(_CreateAssetAction):

    ICON = 'duplicate_actor'

    from_asset = flow.Connection(Asset)
    bash_mode = flow.Param(True).ui(editor='bool')
    with_maps = flow.Param(True).ui(editor='bool')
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
        import time
        if button == self.CANCEL:
            return
        if not self.asset_name.get():
            self.status.set("<font color='#F05656'>Please set a name !</font>")
            return self.get_result(close=False)
        if self._assets.has_mapped_name(self.asset_name.get()):
            self.status.set("<font color='#F05656'>Asset name is already taken !</font>")
            return self.get_result(close=False)
        if not self.from_asset.get():
            self.status.set("<font color='#F05656'>Please set a valid asset !</font>")
            return self.get_result(close=False)

        asset_name = str(self.asset_name.get().strip())
        self.ASSET_TYPE = self.from_asset.get().__class__
        super(CreateFromAction, self).run(button)
        asset = self._assets.get_mapped(asset_name)
        asset.grab_from_asset.from_asset.set(self.from_asset.get())
        asset.grab_from_asset.with_cases.set(self.with_cases.get())
        asset.grab_from_asset.bash_mode.set(self.bash_mode.get())
        asset.grab_from_asset.with_maps.set(self.with_maps.get())
        asset.grab_from_asset.publish_and_validate_after_clone.set(True)
        asset.grab_from_asset.warned = asset.grab_from_asset.sources()  # bypass warning
        asset.grab_from_asset.run(asset.grab_from_asset.OK)
        self.status.set(asset.grab_from_asset.status.get())
        time.sleep(1)
        return self.get_result(close=True)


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


class RemoveAssetsAction(SmksAction):

    _assets = flow.Parent()

    assets = flow.Child(AssetsChoices).ui(show_filter=True)
    password = flow.SessionParam('').ui(editor='password')

    MESSAGE = "<font color='orange'>WARNING: this action is not undoable</font>\n<br>" \
              "Select the asset you want to remove (right-click > Select):"
    CANCEL, OK = 'Cancel', 'Go for it man !'

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return True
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
                self.message.set(self.MESSAGE + "\n<br><font color='#F05656'>Wrong password :p</font>")
                return self.get_result(close=False)
            for asset in self.assets.get():
                self._assets.remove(asset.name())
            self._assets.touch()


class AnimBankFolder(Folder):

    def path_basename(self):
        return super(AnimBankFolder, self).path_basename().upper()


class AssetsChoice(SmksMultiChoice):

    _assets = flow.Parent(2)

    def unfiltered_choices(self):
        return self._assets.mapped_names()


class SendMultiToUnity(SmksAction):
    ICON = 'unity'

    _assets = flow.Parent()
    project = flow.Parent(2)

    to_send = flow.Param([], AssetsChoice)

    DEFAULT_MESSAGE = "Send Valid files to Unity"

    OK = 'Send'

    def needs_dialog(self):
        return True

    def run(self, button):
        import logging
        from .outputs import Outputs
        from smks_studio.flow.eggo.project.asset.unity import send_to_unity

        if button is self.CANCEL:
            return

        logger = logging.getLogger("kabaret.smks_studio")
        nb_asset_to_send = len(self.to_send.get())
        progress_coef = 1.0 / nb_asset_to_send

        json_path = self.project.admin.project_settings.unity_json.get()

        for i, asset_name in enumerate(self.to_send.get()):
            logger.info("Send asset %s %d/%d \nprogress:%s"
                        % (asset_name, i + 1, nb_asset_to_send, i * progress_coef))

            asset = self._assets.get_mapped(asset_name)
            send_to_unity(asset, json_path)


class Assets(SmksMap, FolderMixin):
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/assets"

    ICON = 'asset'

    create_asset = flow.Child(CreateOneAssetAction)
    create_multi = flow.Child(CreateMultiAction)    # TODO: set up the categories
    # create_from = flow.Child(CreateFromAction)      # TODO: set up the categories

    send_to_unity = flow.Child(SendMultiToUnity)

    anim_bank = flow.Child(AnimBankFolder).ui(hidden=True)

    remove_assets = flow.Child(RemoveAssetsAction).ui(group='Admin')

    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Asset

    def columns(self):
        return ['Name', 'Type', 'Category']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Type'] = type(item).__name__.rsplit('.', 1)[-1]
        row['Category'] = item.category.get()

    def _fill_row_style(self, style, item, row):
        super(Assets, self)._fill_row_style(style, item, row)
        if type(item) == Char:
            style['icon'] = 'actor'
        if type(item) == Prop:
            style['icon'] = 'prop'
        if type(item) == Env:
            style['icon'] = 'set'

    def _filter_item(self, item_name, filters, extra_filters):
        for filter in filters:
            if 'category:' in filter:
                requested_category = filter.split('category:')[-1].lower()
                item = self.get_mapped(item_name)
                item_category = item.category.get().lower()
                print('ITEM = ', item_name, ' / REQUESTED = ', requested_category, ' / CATEGORY = ', item_category)
                if requested_category in item_category:
                    return item
                else:
                    return None
            if 'type:' in filter:
                requested_type = filter.split('type:')[-1].lower()
                item = self.get_mapped(item_name)
                item_type = type(item).__name__.rsplit('.', 1)[-1].lower()
                if requested_type in item_type:
                    return item
                else:
                    return None
        return super(Assets, self)._filter_item(item_name, filters, extra_filters)

    def path_basename(self):
        return ''

    def _sync_with_disk(self, logger, recursive=False):
        asset_type_names = (
            'char',
            'prop',
            'env',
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

    def get_anim_bank_folder_path(self, create=False):
        import os
        path = self.anim_bank.path()
        if create and not os.path.isdir(path):
            os.makedirs(path)
        return self.anim_bank.get_direct_write_path(in_repo=True)

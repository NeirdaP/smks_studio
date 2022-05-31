

from kabaret import flow

from smks_studio.flow.organ.file.path import FolderMixin

from .asset_anim import AssetAnim
from .asset_actions import AssetActionLibs

from .reports import USE_INGRID
if USE_INGRID:
    from .reports.asset_report import (
        AssetAnimReport, AssetRenderReport,
        ShowInGridDialogAction
    )

class GotoSourceAction(flow.Action):

    _asset = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        source = self._asset.get_source()
        if source is not None:
            return self.get_result(goto=source.oid())

if USE_INGRID:
    class ClearCacheShowInGridDialogAction(ShowInGridDialogAction):

        def run(self, button):
            config = dict(self._configs_cache)[button]
            config.clear_cache()
            return super(ClearCacheShowInGridDialogAction, self).run(button)

class Asset(flow.Object, FolderMixin):

    ICON = ('icons.flow', 'asset')

    _assets = flow.Parent()
    pack = flow.Parent(2)

    status = flow.Param('NYS').ui(editable=False) # use actions !
    anim = flow.Child(AssetAnim)
    action_libs = flow.Child(AssetActionLibs).ui(show_filter=True)

    if USE_INGRID:
        asset_anim_report = flow.Child(AssetAnimReport).ui(hidden=True)
        asset_render_report = flow.Child(AssetRenderReport).ui(hidder=True)
        open_report = flow.Child(ClearCacheShowInGridDialogAction)

    with flow.group('Source'):
        source = flow.Param('').ui(editable=False)
        anim_set = flow.Param('all_anim_set')
        goto_source = flow.Child(GotoSourceAction)

    def get_source(self):
        try:
            return self.root().session().get_actor('Flow').get_object(
                self.source.get()
            )
        except Exception:
            return None

    def _get_path_folder_object(self):
        return self.pack

    def get_ingrid_config_oids(self):
        return [
            self.asset_anim_report.oid(),
            self.asset_render_report.oid(),
        ]

    def get_prev_asset(self):
        names = self._assets.mapped_names()
        try:
            index = names.index(self.name())
        except ValueError:
            return None

        return self._assets.get_mapped(names[index - 1])

    def get_next_asset(self):
        names = self._assets.mapped_names()
        if self.name() == names[-1]:
            index = -1
        else:
            try:
                index = names.index(self.name())
            except ValueError:
                return None
        return self._assets.get_mapped(names[index + 1])


#
#
#       ASSET MAP
#
#


class AssetConnectAction(flow.ConnectAction):

    def get_connectables(self, objects):
        ret = []
        for object in objects:
            try:
                object.shad_anim
            except AttributeError:
                continue
            ret.append(object)
        return ret

class CancelAddAssetConnectAction(AssetConnectAction):

    ICON = ('icons.gui', 'remove-symbol')

    def accept_label(self, objects, urls):
        if self.get_connectables(objects):
            return "Cancel"

    def run(self, objects, urls):
        pass

class AddAssetConnectAction(AssetConnectAction):

    ICON = ('icons.gui', 'plus-symbol-in-a-rounded-black-square')

    _assets = flow.Parent()

    def accept_label(self, objects, urls):
        connectable = self.get_connectables(objects)
        if not connectable:
            return None
        return 'Add {}\n here'.format(
            ', '.join([ '"'+o.name()+'"' for o in connectable ])
        )

    def run(self, objects, urls):
        for connectable in self.get_connectables(objects):
            self._assets.add_asset(connectable)
        self._assets.touch()


class Assets(flow.Map):

    ICON = ('icons.flow', 'assets')

    _add_asset = flow.Child(AddAssetConnectAction)
    _cancel_connection = flow.Child(CancelAddAssetConnectAction)

    @classmethod
    def mapped_type(cls):
        return Asset

    def summary(self):
        return '(drop assets from you project here...)'

    def add_asset(self, source_asset):
        name = source_asset.name()
        if name in self.mapped_names():
            return

        asset = self.add(name)
        asset.source.set(source_asset.oid())

    def columns(self):
        return ['Asset', 'Status']

    def _fill_row_cells(self, row, item):
        row['Asset'] = item.name()
        row['Status'] = item.status.get()

    def _fill_row_style(self, style, item, row):
        style['Status_icon'] = ('icons.status', item.status.get())

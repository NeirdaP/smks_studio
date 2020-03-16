
import os

from kabaret import flow

try:
    from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction
except ImportError:
    InGridConfig, ShowInGridDialogAction = flow.Object, flow.Action

from .asset_report import AssetAnimReport, AssetRenderReport

class PackReport(InGridConfig):

    _SEP = '----------'

    _pack = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(PackReport, self).__init__(*args, **kwargs)
        self._row_cache = None
        self._col_cache = None
        self._action_libs_cache = None

    def clear_cache(self):
        self._row_cache = None
        self._col_cache = None
        self._action_libs_cache = None

    def get_related_config_oids(self):
        return []  # self.root().project().get_ingrid_config_oids()

    def _get_asset_and_action_libs(self):
        if self._action_libs_cache is not None:
            return self._action_libs_cache

        # !! THIS SHOULD BE CACHED, ITS USED IN get_cell() !!
        libs = []
        for asset in self._pack.assets.mapped_items():
            if libs:
                libs.append((asset, self._SEP))
            for action_lib in asset.action_libs.mapped_items():
                status = action_lib.status.get()
                if status == 'OOP':
                    continue
                libs.append((asset, action_lib))

        self._action_libs_cache = libs
        return libs

    def get_rows(self):
        if self._row_cache is not None:
            return self._row_cache

        rows = []
        for asset, action_lib in self._get_asset_and_action_libs():
            if action_lib == self._SEP:
                rows.append(dict(
                    display='---{}---'.format(asset.name()),
                    bg='#000000'
                ))
                continue

            status = action_lib.status.get()
            icon = ('icons.status', status)

            asset_name = action_lib.asset.name()
            rows.append(
                dict(
                    display='{} {}'.format(asset_name, action_lib.name()),
                    oid=action_lib.oid(),
                    bg=None,
                    fg=None,
                    icon=icon
                )
            )

        self._row_cache = rows
        return rows

    def get_columns(self):
        if self._col_cache is not None:
            return self._col_cache

        # !! THIS SHOULD BE CACHED, IT IS USED IN get_cell() !!
        columns = []
        for framing in self._pack.actions.get_all_framings():
            columns.append(dict(
                display=framing,
            ))

        self._col_cache = columns
        return columns

    @classmethod
    def get_framing_cell(cls, framing):
        return AssetAnimReport.get_framing_cell(framing)
        #
        # display = framing.name()
        # bg = '#008888'
        # fg = '#88FFFF'
        # icon = None
        # oid = framing.oid()
        #
        #
        # if not framing.asset_motion.exists.get():
        #     display = 'Default Anim'
        #     bg = '#880088'
        #     fg = '#FF88FF'
        #     if 0 and not os.path.exists(framing.asset_motion.item_path.get()):
        #         display = '! NO ANIM !'
        #         bg = '#880000'
        #         fg = '#FF8888'
        #
        # return dict(
        #     display=display,
        #     oid=oid,
        #     bg=bg,
        #     fg=fg,
        #     icon=icon,
        # )

    def get_cell(self, row, column):
        asset, action = self._get_asset_and_action_libs()[row]
        if action == self._SEP:
            return dict(
                display='==== {} ===='.format(asset.name()),
                bg='#000000',
                oid=asset.oid()
            )

        framing_name = self.get_columns()[column]['display']
        if framing_name in action.framings.mapped_names():
            framing = action.framings.get_mapped(framing_name)
            return self.get_framing_cell(framing)
        else:
            bg = None
            fg = None
            icon = None
            oid = None
            display = ''

        return dict(
            display=display,
            oid=oid,
            bg=bg,
            fg=fg,
            icon=icon,
        )

    def get_action(self, *row_column_pairs):
        all_actions = []
        for row, column in row_column_pairs:
            actions = []
            all_actions.append(actions)
            cell = self.get_cell(row, column)
            oid = cell.get('oid')
            if oid is not None:
                actions.append(('Explore', oid+'/explore'))
        return all_actions

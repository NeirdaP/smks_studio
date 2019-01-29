
from kabaret import flow

from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction


class AssetReport(InGridConfig):

    _asset = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(AssetReport, self).__init__(*args, **kwargs)
        self._row_cache = None
        self._col_cache = None

    def clear_cache(self):
        print '--- CLEAR INGRID CACHE', self.oid()
        self._row_cache = None
        self._col_cache = None

    def get_related_config_oids(self):
        return []#self.root().project().get_ingrid_config_oids()

    def _get_action_libs(self):
        # !! THIS SHOULD BE CACHED, ITS USED IN get_cell() !!
        return self._asset.action_libs.mapped_items()

    def get_rows(self):
        if self._row_cache is not None:
            return self._row_cache

        asset_name = self._asset.name()
        rows = []
        for action_lib in self._get_action_libs():
            rows.append(
                dict(
                    display='{} {}'.format(asset_name, action_lib.name()),
                    oid=action_lib.oid(),
                    bg=None,
                    fg=None,
                    icon=None
                )
            )

        self._row_cache = rows
        return rows

    def get_columns(self):
        if self._col_cache is not None:
            return self._col_cache

        # !! THIS SHOULD BE CACHED, IT IS USED IN get_cell() !!
        columns = []
        for framing in self._asset.pack.actions.get_all_framings():
            columns.append(dict(
                display=framing,
            ))

        self._col_cache = columns
        return columns

    def get_cell(self, row, column):
        action = self._get_action_libs()[row]
        framing_name = self.get_columns()[column]['display']
        if framing_name in action.framings.mapped_names():
            framing = action.framings.get_mapped(framing_name)
            bg = '#880000'
            fg = '#FF8888'
            display = 'Missing'
            icon = ('icons.gui', 'cross-mark-on-a-black-circle-background')
            if framing.exists.get():
                bg = '#008800'
                fg = '#88FF88'
                icon = ('icons.gui', 'correct-symbol')
                display = 'Found'
            oid = framing.oid()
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

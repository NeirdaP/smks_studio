

from kabaret import flow

try:
    from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction
except ImportError:
    InGridConfig, ShowInGridDialogAction = flow.Object, flow.Action

class RenderTrackingGrid(InGridConfig):

    LIB_SEP = '=============='

    _pack = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(RenderTrackingGrid, self).__init__(*args, **kwargs)
        # self._row_cache = None
        self._col_cache = None
        self._action_libs_cache = None

    def clear_cache(self):
        # self._row_cache = None
        self._col_cache = None
        self._action_libs_cache = None

    def get_related_config_oids(self):
        return []  # self.root().project().get_ingrid_config_oids()

    def _get_asset_and_action_libs(self):
        if self._action_libs_cache is not None:
            return self._action_libs_cache

        libs = []
        for asset in self._pack.assets.mapped_items():
            libs.append((asset, self.LIB_SEP))
            for action_lib in asset.action_libs.mapped_items():
                status = action_lib.status.get()
                if status == 'OOP':
                    continue
                libs.append((asset, action_lib))

        self._action_libs_cache = libs
        return libs

    def get_rows(self):
        # if self._row_cache is not None:
        #     return self._row_cache

        rows = []
        for asset, action_lib in self._get_asset_and_action_libs():
            if action_lib == self.LIB_SEP:
                rows.append(dict(
                    display='{n} {s}'.format(n=asset.name(), s=self.LIB_SEP),
                    bg='#000000',
                    oid=asset.oid()
                ))
                continue

            status = action_lib.status.get()
            icon = ('icons.status', status)

            asset_name = action_lib.asset.name()
            rows.append(
                dict(
                    display='{}'.format(action_lib.name()),
                    oid=action_lib.oid(),
                    bg=None,
                    fg=None,
                    icon=icon
                )
            )

        # self._row_cache = rows
        return rows

    def get_columns(self):
        if self._col_cache is not None:
            return self._col_cache

        columns = []
        for framing in self._pack.actions.get_all_framings():
            columns.append(dict(
                display=framing,
            ))

        self._col_cache = columns
        return columns

    def get_render_cell(self, render):
        render_oid = render.oid()
        status = render.status.get()
        icon = ('icons.status', status)
        bg = dict(
            NYS=None,
            WIP='#880088',
            RVW='#884400',
            DONE='#008800'
        ).get(status, '#008888')

        return dict(
            display=status,
            oid=render_oid,
            icon=icon,
            bg=bg,

            status=status,
            render_oid=render_oid,
        )

    def get_cell(self, row, column):
        asset, action = self._get_asset_and_action_libs()[row]
        if action == self.LIB_SEP:
            return dict(
                display='{s}'.format(n=asset.name(), s=self.LIB_SEP),
                bg='#000000',
                oid=asset.oid(),
                render_oid=None
            )

        framing_name = self.get_columns()[column]['display']
        if framing_name in action.framings.mapped_names():
            framing = action.framings.get_mapped(framing_name)
            render = framing.render
            return self.get_render_cell(render)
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

    def _get_actions_for_render_oid(self, oid):
        return (
            ('Play Blast', oid+'/blast/play'),
            ('Play Render', oid + '/render/open_rendered'),
            ('Play AO', oid + '/render/open_AO'),
            ('Explore Render', oid + '/render/explore_rendered'),
        )

    def get_actions(self, *row_column_pairs):
        all_actions = []
        for row, column in row_column_pairs:
            cell = self.get_cell(row, column)
            oid = cell.get('render_oid')
            if oid is not None:
                all_actions.extend(
                    self._get_actions_for_render_oid(oid)
                )
        return all_actions

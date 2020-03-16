
import os

from kabaret import flow

try:
    from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction
except ImportError:
    InGridConfig, ShowInGridDialogAction = flow.Object, flow.Action

class _AbstractAssetReport(InGridConfig):

    _asset = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(_AbstractAssetReport, self).__init__(*args, **kwargs)
        self._row_cache = None
        self._col_cache = None

    def get_config_name(self):
        return self._asset.name()+' ABSTRACT REPORT !!!'

    def clear_cache(self):
        print '--- CLEAR INGRID CACHE', self.oid()
        self._row_cache = None
        self._col_cache = None

    def get_related_config_oids(self):
        related = []

        prev_asset = self._asset.get_prev_asset()
        if prev_asset is not None:
            related.extend(prev_asset.get_ingrid_config_oids())

        related.extend(self._asset.pack.get_ingrid_config_oids())

        my_reports = self._asset.get_ingrid_config_oids()
        my_oid = self.oid()
        related.extend([ r for r in my_reports if r != my_oid ])

        next_asset = self._asset.get_next_asset()
        if next_asset is not None:
            related.extend(next_asset.get_ingrid_config_oids())

        return related

    def _get_action_libs(self):
        # !! THIS SHOULD BE CACHED, ITS USED IN get_cell() !!
        return self._asset.action_libs.mapped_items()

    def get_rows(self):
        if 0 and self._row_cache is not None:
            return self._row_cache

        pack_name = self._asset.pack.name()
        asset_name = self._asset.name()
        rows = []
        for action_lib in self._get_action_libs():
            status = action_lib.status.get()
            icon = ('icons.status', status)
            rows.append(
                dict(
                    #display='{} {} [{}]'.format(pack_name, asset_name, action_lib.name()),
                    display='{} - {}'.format(asset_name, action_lib.name()),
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
        for framing in self._asset.pack.actions.get_all_framings():
            columns.append(dict(
                display=framing,
            ))

        self._col_cache = columns
        return columns

    @classmethod
    def get_framing_cell(self, framing):
        raise NotImplementedError()

    def get_cell(self, row, column):
        action = self._get_action_libs()[row]
        framing_name = self.get_columns()[column]['display']
        if framing_name in action.framings.mapped_names():
            framing = action.framings.get_mapped(framing_name)
            status = framing.asset_actions.status.get()
            if status == 'OOP':
                return dict(display='')
            return self.get_framing_cell(framing)
        else:
            return dict(
                display='',
                bg=None,
                fg=None,
                icon=None,
                oid=None,
            )

    def _get_actions_for_oid(self, oid):
        return ()

    def get_actions(self, *row_column_pairs):
        all_actions = []
        for row, column in row_column_pairs:
            cell = self.get_cell(row, column)
            oid = cell.get('oid')
            if oid is not None:
                all_actions.extend(
                    self._get_actions_for_oid(oid)
                )
        return all_actions


class AssetAnimReport(_AbstractAssetReport):

    def get_config_name(self):
        return self._asset.name()+' Anim'

    @classmethod
    def _get_color(cls, cam_status, anim_status):
        bg = '#008888'
        fg = '#88FFFF'

        if cam_status == anim_status == 'DONE':
            bg = '#008800'
            fg = '#88FF88'
        elif cam_status == anim_status == 'NYS':
            bg = None
            fg = None
        elif 'WIP' in (cam_status, anim_status):
            bg = '#FFDD88'
            fg = '#FF8800'
        elif 'RVW' in (cam_status, anim_status):
            bg = '#FF88DD'
            fg = '#FF0088'

        return bg, fg

    @classmethod
    def get_framing_cell(cls, framing):
        bg = '#880000'
        fg = '#FF8888'
        display = 'Missing'
        icon = ('icons.gui', 'cross-mark-on-a-black-circle-background')

        fexists = framing.exists.get()
        mexists = framing.asset_motion.exists.get()

        if fexists and mexists:
            icon = ('icons.gui', 'correct-symbol')
            cam_status = framing.framing_status.get()
            anim_status = framing.anim_status.get()
            bg, fg = cls._get_color(cam_status, anim_status)
            display = 'Framed {}\nAnimated {}'.format(cam_status, anim_status)

        elif fexists:
            dexists = os.path.exists(framing.asset_motion.item_path.get())
            if dexists:
                # bg = '#008888'
                # fg = '#88FFFF'
                icon = ('icons.gui', 'correct-symbol')
                cam_status = framing.framing_status.get()
                anim_status = framing.anim_status.get()
                bg, fg = cls._get_color(cam_status, anim_status)
                display = 'Framed {}\nDefault Anim {}'.format(cam_status, anim_status)
            else:
                display = 'Framed + NO ANIM'

        elif mexists:
            bg = None
            fg = '#FF8888'
            display = 'NO CAM + Animated {}'.format(framing.anim_status.get())

        else:
            display = 'NO CAM + NO ANIM'


        oid = framing.oid()
        return dict(
            display=display,
            oid=oid,
            bg=bg,
            fg=fg,
            icon=icon,
        )

    def _get_actions_for_oid(self, oid):
        return (
            ('Play Blast', oid+'/render/blast/play'),
            ('Open Anim', oid+'/../../../../anim/scene/maya_edit'),
        )

class AssetRenderReport(_AbstractAssetReport):

    def get_config_name(self):
        return self._asset.name()+' Render'

    @classmethod
    def _error_cell(cls, oid, msg):
        return dict(
            display=msg,
            oid=oid,
            fg='#FF8888',
            bg='#880000',
            icon=('icons.gui', 'cross-mark-on-a-black-circle-background'),
        )

    @classmethod
    def _warn_cell(cls, oid, msg):
        return dict(
            display=msg,
            oid=oid,
            fg='#FFFF88',
            bg='#888800',
            icon=('icons.gui', 'cross-mark-on-a-black-circle-background'),
        )

    @classmethod
    def _ok_cell(cls, oid, msg=''):
        return dict(
            display=msg,
            oid=oid,
            fg='#88FF88',
            bg='#008800',
            icon=('icons.gui', 'correct-symbol'),
        )

    @classmethod
    def get_framing_cell(cls, framing):
        bg = '#008800'
        fg = '#88FF88'
        display = 'Scene, Vrak and Blast exist'
        icon = ('icons.gui', 'correct-symbol')

        oid = framing.oid()

        render = framing.render

        cam_pose = framing.item_path.get()
        asset_motion = framing.asset_motion.item_path.get()
        blast = render.blast.first_frame_filename.get()

        if not os.path.exists(cam_pose):
            return cls._error_cell(oid, 'NO CAM POSE')

        if not os.path.exists(asset_motion):
            return cls._error_cell(oid, 'NO ANIM')

        if not os.path.exists(blast):
            return cls._error_cell(oid, 'NO BLAST')

        asset_motion_mt = os.path.getmtime(asset_motion)
        blast_mt = os.path.getmtime(blast)

        if asset_motion_mt > blast_mt:
            return cls._warn_cell(oid, 'New ANIM')

        cam_pose_mt = os.path.getmtime(cam_pose)
        if cam_pose_mt > blast_mt:
            return cls._warn_cell(oid, 'New CAM')

        return cls._ok_cell(oid)

        s = []
        scene_exists = render.scene.exists.get()
        if not scene_exists:
            icon = ('icons.gui', 'cross-mark-on-a-black-circle-background')
            bg = '#880000'
            fg = '#FF8888'
            s = ['NO Scene !']

        v = []
        vrak_exists = render.stage.exists.get()
        if not vrak_exists:
            icon = ('icons.gui', 'cross-mark-on-a-black-circle-background')
            bg = '#880000'
            fg = '#FF8888'
            v = ['NO Vrak !']

        b = []
        blast_exists = render.blast.exists.get()
        if not blast_exists:
            icon = ('icons.gui', 'cross-mark-on-a-black-circle-background')
            bg = '#880000'
            fg = '#FF8888'
            b = ['NO Blast !']

        info = [] + s + v + b
        if info:
            display = ' - '.join(info)

        return dict(
            display=display,
            oid=oid,
            bg=bg,
            fg=fg,
            icon=icon,
        )

    def _get_actions_for_oid(self, oid):
        return (
            ('Play Blast', oid+'/render/blast/play'),
            ('Open Vrak', oid+'/render/vrak/vrak_edit'),
        )

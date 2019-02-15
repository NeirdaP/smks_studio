
import os, json

from kabaret import flow

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.file.maya import MayaScene
from smks_studio.flow.organ.muster.submit import JobSettingsGroup

from .pack_actions import Actions
from .pack_assets import Assets
from .pack_lightset import LightSet
from .pack_vrak import PackVrak

from .reports import USE_INGRID
if USE_INGRID:
    from .reports.pack_report import PackReport, ShowInGridDialogAction
    from .reports.render_tracking import RenderTrackingGrid

class CamScene(MayaScene):
    pass

class CamConfig(flow.Object):

    render_cam_name = flow.Param('Camera')
    anim_set = flow.Param('all_anim_set')

class CamAsset(flow.Object, FolderMixin):

    scene = flow.Child(CamScene)
    asset_config = flow.Child(CamConfig)


class _ListAction(flow.Action):

    _pack = flow.Parent()
    listing = flow.SessionParam('').ui(editor='textarea')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('')
        return ['List\'em !', 'Close']

    def run(self, button):
        if button == 'Close':
            return
        self.message.set('Listing... please wait...')
        self.listing.set('\n'.join(self.get_list()))
        self.message.set('Listing Finished.')
        return self.get_result(close=False)

class LFCTValue(flow.values.ChoiceValue):

    CHOICES = ['Framing Poses', 'Animation Clips', 'Resolved Animation Clips' ]

    @classmethod
    def default(cls):
        return cls.CHOICES[0]

class ListFramingStuffAction(_ListAction):

    to_list = flow.Param(LFCTValue.default(), LFCTValue)

    OOP = flow.BoolParam(False)
    NYS = flow.BoolParam(True)
    WAIT = flow.BoolParam(True)
    WIP = flow.BoolParam(True)
    RVW = flow.BoolParam(True)
    DONE = flow.BoolParam(True)
    exists_only = flow.BoolParam(False)

    sep = flow.Separator()

    show_separators = flow.BoolParam(True)
    show_status = flow.BoolParam(False)
    show_length = flow.BoolParam(False)
    show_default_motion_source = flow.BoolParam(False)
    show_exists = flow.BoolParam(False)

    def get_list(self):
        to_list = self.to_list.get()

        ok_statuses = set()
        if self.OOP.get():
            ok_statuses.add('OOP')
        if self.NYS.get():
            ok_statuses.add('NYS')
        if self.WAIT.get():
            ok_statuses.add('WAIT')
        if self.WIP.get():
            ok_statuses.add('WIP')
        if self.RVW.get():
            ok_statuses.add('RVW')
        if self.DONE.get():
            ok_statuses.add('DONE')

        exists_only = self.exists_only.get()

        show_separators = self.show_separators.get()
        show_status = self.show_status.get()
        show_length = self.show_length.get()
        show_default_motion_source = self.show_default_motion_source.get()
        show_exists = self.show_exists.get()

        lines = []
        for asset_name in sorted(self._pack.assets.mapped_names()):
            asset = self._pack.assets.get_mapped(asset_name)
            if show_separators:
                lines.append('')
                lines.append('')
                lines.append('#===================== '+asset.name()+' ===============')
                lines.append('#')
            for action_lib_name in sorted(asset.action_libs.mapped_names()):
                action_lib = asset.action_libs.get_mapped(action_lib_name)
                if action_lib.status.get() not in ok_statuses:
                    continue
                if show_separators:
                    lines.append('')
                    lines.append('#--- '+action_lib.name())
                if show_status:
                    lines.append('# status={}'.format(action_lib.status.get()))
                if show_length:
                    lines.append('# length={}'.format(action_lib.length.get()))
                if show_default_motion_source:
                    lines.append('# using framing "{}" as defalut motion source'.format(
                        action_lib.default_motion_source.get())
                    )
                for framing_name in sorted(action_lib.framings.mapped_names()):
                    framing = action_lib.framings.get_mapped(framing_name)
                    if to_list == 'Animation Clips':
                        path = framing.asset_motion.save_path.get()
                        exists = os.path.exists(path)
                    elif to_list == 'Resolved Animation Clips':
                        path = framing.asset_motion.item_path.get()
                        exists = os.path.exists(path)
                    else:
                        path = framing.item_path.get()
                        exists = framing.exists.get()
                    if exists_only and not exists:
                        continue
                    t = path
                    if show_exists:
                        t += exists and ' # EXISTS' or ' # !! MISSING !!'
                    lines.append(t)
        return lines

class MusterBlastAllAction(flow.Action):

    _pack = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Go !']

    def run(self, button):
        pack = self._pack
        for asset in pack.assets.mapped_items():
            for action_lib in asset.action_libs.mapped_items():
                for framing in action_lib.framings.mapped_items():
                    print '#'
                    print '# BLASTING', framing.oid()
                    print '#'
                    framing.render.blast.muster_submit()


class MusterRenderAllAction(flow.Action):

    _pack = flow.Parent()
    job_settings = flow.Child(JobSettingsGroup)

    CANCEL, OK = 'Cancel', 'Vas y gro !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return

        pack = self._pack
        for asset in pack.assets.mapped_items():
            for action_lib in asset.action_libs.mapped_items():
                for framing in action_lib.framings.mapped_items():
                    print '#'
                    print '# Rendering', framing.oid()
                    print '#'
                    submit_render_action = framing.render.render.submit_render
                    submit_render_action.job_settings.pool.set(self.job_settings.pool.get())
                    submit_render_action.job_settings.priority.set(self.job_settings.priority.get())
                    submit_render_action.job_settings.packet_size.set(self.job_settings.packet_size.get())
                    submit_render_action.job_settings.paused.set(self.job_settings.paused.get())
                    framing.render.render.submit_render.run('')

# class DynBlastAllAction(flow.Action):
#
#     _pack = flow.Parent()
#
#     only_missings = flow.BoolParam(True)
#     start_index = flow.IntParam(1)
#     concurent_launches = flow.IntParam(4)
#
#     def needs_dialog(self):
#         return True
#
#     def get_buttons(self):
#         self.message.set('')
#         return ['Blast All Framings for All Actions']
#
#     def run(self, button):
#         only_missing = self.only_missings.get()
#         current = 0
#         first_launch = self.start_index.get()
#         last_launch = first_launch+self.concurent_launches.get()
#
#         pack = self._pack
#         for asset in pack.assets.mapped_items():
#             for action_lib in asset.action_libs.mapped_items():
#                 for framing in action_lib.framings.mapped_items():
#                     current += 1
#                     if current > last_launch:
#                         self.message.set('Max Processed Reach.\nSetting next first_launch...')
#                         self.start_index.set(current-1)
#                         return self.get_result(close=False)
#                     if current < first_launch:
#                         continue
#                     path = framing.render.get_dyn_blast_path()
#                     if only_missing and os.path.exists(path):
#                         current -= 1
#                         continue
#                     if not framing.render.scene.can_maya_build():
#                         print '!!!'
#                         print '!!!'
#                         print '!!! SKIPING DYN BLAST: cannot build', framing.render.oid()
#                         print '!!!'
#                         print '!!!'
#                         current -= 1
#                         continue
#                     framing.render.dyn_blast.submit()
#
#         self.message.set('<font color=orange>Everything Processed</font>')
#         self.start_index.set(1)
#         return self.get_result(close=False)

class UpdateLengthFromMotionClips(flow.Action):

    _pack = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            'This will read the length of studio-library asset animation '
            'and save it to the action-lib length parameter.'
        )
        return ['Go']

    def run(self, button):
        pack = self._pack
        for asset in pack.assets.mapped_items():
            for action_lib in asset.action_libs.mapped_items():
                for framing in action_lib.framings.mapped_items():
                    path = framing.asset_motion.item_path.get()
                    print path
                    if os.path.exists(path):
                        with open(path+'/pose.json', 'r') as fh:
                            data = json.load(fh)
                        length = data['metadata']['endFrame']
                        action_lib.length.set(length)
                        print '     set lenght:', length

class InitializeAllRenderStages(flow.Action):

    ICON = 'vrak'

    _pack = flow.Parent()

    skip_existings = flow.BoolParam(True)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Go']

    def run(self, button):
        skip_existings = self.skip_existings.get()
        pack = self._pack
        for asset in pack.assets.mapped_items():
            for action_lib in asset.action_libs.mapped_items():
                for framing in action_lib.framings.mapped_items():
                    stage = framing.render.stage
                    if skip_existings and stage.exists.get():
                        print '-skiped', stage.oid()
                        continue
                    print 'Initializing', stage.oid()
                    stage.do_initialize(True)

class OutputFolderPresetsAction(flow.Action):

    _value = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            'Select the value to set\n'
            '(A "*" appears when the folder ALREADY EXISTS)'
        )
        return self._value.get_presets()

    def run(self, button):
        self._value.set(button.strip('*'))

class OutputFolderValue(flow.values.Value):

    _pack = flow.Parent()

    presets = flow.Child(OutputFolderPresetsAction)

    def get_presets(self):
        presets = []
        value = self.get()

        # Existing Names:
        path = self._pack.get_output_root_path()
        print '---->', path
        if os.path.isdir(path):
            names = os.listdir(path)
            presets.extend([ n+'*' for n in names ])

        # TODAY
        import datetime
        today = datetime.date.today().strftime('%Y-%m-%d')
        presets.append(today)

        # INC
        post = ''
        pre = value
        while pre and pre[-1].isdigit():
            post = pre[-1]+post
            pre = pre[:-1]
        if post:
            padd = len(post)
            post = int(post)
            post += 1
            post = str(post).zfill(padd)
            presets.append(pre+post)

        return presets

class CreateDeliveryManifestAction(flow.Action):

    _pack = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            '<h3>'
            'This will create a file <i>"delivery_manifest_<Framing>_[BLAST|RGB|OCC].txt"</i> '
            'in the OUT folder. Each file will contain a list of all '
            'the frames to delivery from the current <i>Output Folder</i> '
            '</h3>'
        )
        return ['Go']

    def run(self, button):
        '''
        one seq per cam, with
            all assets for an action, all assets for an action

        '''
        pack = self._pack
        output_folder = pack.output_folder.get().strip()
        out_path = self._pack.get_output_root_path()+'/{}/_delivery'.format(output_folder)
        if not os.path.exists(out_path):
            os.makedirs(out_path)

        all_images = [] # list of ((framing, action, asset), (blast, rgb, occ)

        framing_names = []
        for asset in pack.assets.mapped_items():
            asn = asset.name()
            for action_lib in asset.action_libs.mapped_items():
                if action_lib.status.get() == 'OOP':
                    continue
                an = action_lib.name()
                for framing in action_lib.framings.mapped_items():
                    fn = framing.name()
                    framing_names.append(fn)

                    blasts, rgbs, occs = framing.render.get_layers_frames()

                    for blast, rgb, occ in zip(blasts, rgbs, occs):
                        all_images.append((
                            (fn, an, asn), (blast, rgb, occ)
                        ))

        all_images.sort()
        blast_fh = None
        rgb_fh = None
        occ_fh = None
        last_framing = None
        try:
            for ((f,a,ass), (blast, rgb, occ)) in all_images:
                if f != last_framing:
                    if rgb_fh is not None:
                        rgb_fh.close()
                        occ_fh.close()
                    blast_fh = open(out_path+'/delivery_manifest_{}_BLAST.txt'.format(f), 'w')
                    rgb_fh = open(out_path+'/delivery_manifest_{}_RGB.txt'.format(f), 'w')
                    occ_fh = open(out_path+'/delivery_manifest_{}_OCC.txt'.format(f), 'w')
                    last_framing = f

                blast_fh.write(blast + '\n')
                rgb_fh.write(rgb + '\n')
                occ_fh.write(occ + '\n')
                print rgb
        finally:
            if blast_fh is not None:
                rgb_fh.close()
            if rgb_fh is not None:
                rgb_fh.close()
            if occ_fh is not None:
                occ_fh.close()

class ActionsPack(flow.Object, FolderMixin):

    project = flow.Parent(2)
    output_folder = flow.Param('Prez_01', OutputFolderValue)
    assets = flow.Child(Assets)
    actions = flow.Child(Actions)
    cam = flow.Child(CamAsset)
    lightset = flow.Child(LightSet)
    vrak = flow.Child(PackVrak)

    with flow.group('Tools'):
        list_studiolibrary_files = flow.Child(ListFramingStuffAction)
        init_all_render_stages = flow.Child(InitializeAllRenderStages)
        muster_blast_all = flow.Child(MusterBlastAllAction)
        muster_render_all = flow.Child(MusterRenderAllAction)
        update_length_from_motion_clips = flow.Child(UpdateLengthFromMotionClips)
        create_delivery_manifests = flow.Child(CreateDeliveryManifestAction)
        if USE_INGRID:
            pack_report = flow.Child(PackReport).ui(hidden=True)
            render_tracking = flow.Child(RenderTrackingGrid).ui(hidden=True)
            open_report = flow.Child(ShowInGridDialogAction)

    def _get_path_folder_object(self):
        return self.project

    def get_ingrid_config_oids(self):
        return [
            self.pack_report.oid(),
            self.render_tracking.oid(),
        ]

    def get_output_root_path(self):
        return os.path.join(self.path(), 'OUT')

class AddPackAction(flow.Action):

    _packs = flow.Parent()

    pack_name = flow.Param()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Create Pack']

    def run(self, button):
        self._packs.add(str(self.pack_name.get()).strip())
        self._packs.touch()

class ActionsPacks(flow.Map):

    add_pack = flow.Child(AddPackAction)

    @classmethod
    def mapped_type(cls):
        return ActionsPack


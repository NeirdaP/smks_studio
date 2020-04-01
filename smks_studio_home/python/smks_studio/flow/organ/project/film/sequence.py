import os

# lib import

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap, indexed_relation

# smks_studio.flow.organ imports
from ...file.vrak import VrakStage
from ...file.blender import BlenderScene
from ...file.path import FolderMixin
from ...file.reversion_file import ReversionFile
from ...file.video import QuickTime

from .shot import Shots, PrintShots, RumbaShots
from .layout import Layout, RumbaLayout

from ...utils.flow_utils import SyncWithDiskAction
from ...file.browsing.browser import BABPDPlayer, BABImageType, BABBlenderEdit, BABBlenderContext
from smks_studio.flow.organ.action.edit_action import EditAction

try:
    from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction
except ImportError:
    InGridConfig, ShowInGridDialogAction = flow.Object, flow.Action


class RemoveThisSequenceAction(flow.Action):

    SHOW_IN_PARENT_INLINE = False

    _sequence = flow.Parent()
    _sequences = flow.Parent(2)
    
    confirm = flow.Param('')

    def allow_context(self, context):
        return True

    def get_buttons(self):
        self.confirm.set('')
        self.message.set('NO UNDO!, please confirm by entering "CONFIRM" in the confirm field.')
        return ['Ok', 'Cancel']
        
    def run(self, button):
        if button == 'Cancel':
            return self.get_result(close=True)
        
        if self.confirm.get() != 'CONFIRM':
            self.message.set('Please enter "CONFIRM" in the confirm field!')
            self.confirm.set('')
            return self.get_result(close=False)
        
        if button == 'Ok':
            seqs = self._sequences # store it because the relation will no longer be valid after remove!
            seqs.remove(self._sequence.name())
            seqs.touch()


class SeqVrakStage(VrakStage):
    pass


class SetRangeFromSheetAction(flow.Action):

    _sequence = flow.Parent()
    shots_splitting = flow.SessionParam('').ui(editor="textarea")

    OK_BTN, CANCEL_BTN = "Set", "Cancel"

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Copy the splitting data from the Sheet\nex:\n'P001\t\t10\t100\nP002\t\t101\t200'\n")
        return [self.CANCEL_BTN, self.OK_BTN]

    def split(self, input):
        import logging
        lines = input.split('\n')
        errors = []
        for line in [l.split('\t') for l in lines]:
            line.remove('')
            shot_name, start, end = line
            try:
                shot = self._sequence.shots.get_mapped(shot_name)
                shot.montage.first.set(int(start))
                shot.montage.last.set(int(end))
            except flow.MissingChildError:
                errors.append("No shot for name: %r" % shot_name)
        if errors:
            logging.getLogger("kabaret.organ").error('\n - '.join(["Following errors occurred:"] + errors))

    def run(self, button):
        if button == self.OK_BTN:
            if self.shots_splitting.get():
                self.split(self.shots_splitting.get())
                return self.get_result()
            else:
                self.message.set("<font color='red'>Please enter the splitting data</font>")
                return self.get_result(close=False)


class ExportCastingInfoAction(flow.Action):
    _sequence = flow.Parent()

    export_path = flow.Param('')
    CANCEL, OK = 'Cancel', 'Export'

    def __init__(self, parent, name):
        super(ExportCastingInfoAction, self).__init__(parent, name)
        if not self.export_path.get():
            self.export_path.set(os.path.join(self._sequence.path(), 'casting.csv'))

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Export a sheet listing castings for each shot")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        path = self.export_path.get()
        if os.path.isdir(path):
            path = os.path.join(path, 'casting.csv')
        elif not path.endswith('.csv'):
            path = path + '.csv'
        self._sequence.export_castings_to_csv(path)


class PackReport(InGridConfig):
    _SEP = '----------'

    _pack = flow.Parent()

    COLUMNS = ["ANIM", "BAKE", "LIGHTING", "COMP", "POLISH"]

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
        for shots in self._pack.shots.mapped_items():
            shots_name = shots.name()
            rows.append(
                dict(
                    display=shots_name,
                    oid=shots.oid(),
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
        shots = self.get_rows()[row]['display']
        shots = self._pack.shots.get_mapped(shots)
        column = self.get_columns()[column]['display']

        bg = None
        fg = None
        oid = None
        display = getattr(shots, column.lower()).summary()

        return dict(
            display=display,
            oid=oid,
            bg=bg,
            fg=fg,
        )


class MakeBABBlenderContext(BABBlenderContext):

    _bab_group = flow.Parent(2)

    def load(self):
        import bpy
        import tempfile
        import shutil

        super(MakeBABBlenderContext, self).load()
        try:
            bpy.data.screens
        except AttributeError:
            pass
        else:
            if "Default" in bpy.data.screens:
                for area in bpy.data.screens["Default"].areas:
                    for space in area.spaces:
                        if isinstance(space, bpy.types.SpaceSequenceEditor):
                            space.proxy_render_size = "PROXY_50"

        blender_bab = self._bab_group.blender_bab
        blender_bab.do_add_to_reversion()
        tmp_file = tempfile.NamedTemporaryFile(suffix='.blend', delete=False).name
        bpy.ops.wm.save_as_mainfile(filepath=tmp_file)
        shutil.copyfile(tmp_file, blender_bab.path())
        blender_bab.do_publish("Initialize BAB", True)
        bpy.ops.sequencer.rebuild_proxy()


class SequenceBABBlenderEdit(BABBlenderEdit):

    _sequence = flow.Parent(2)
    _blender_context = flow.Child(MakeBABBlenderContext)
    images = flow.Param(BABImageType.default(), BABImageType)

    def _get_shots_images(self, shot_folder_getter):
        sequence = self._sequence
        bab_shots = []
        for shot in sequence.shots.mapped_items():
            shot_index = shot.montage.index.get()
            images_path = shot_folder_getter(shot)
            if os.path.exists(images_path):
                bab_shots.append((shot_index, shot.montage.first.get(), shot.montage.last.get(), images_path, shot.name()))
        return [x[1:] for x in sorted(bab_shots, key=lambda x: x[0])]

    def get_settings(self):
        return self._sequence.get_settings().image.as_dict()

    def get_images(self, argv):
        images_type = None
        if argv:
            images_type = argv[0]
        if images_type != self.images.ALL:
            shot_folders = [(images_type, self.images.folder_getter(images_type))]
        else:
            shot_folders = self.images.all_folder_getters()

        layout = self._sequence.layout
        yield layout.blast.folder.get_valid_dirname(), layout.montage.first.get(), layout.montage.last.get(), \
              "Layout", 0
        frame_start = layout.montage.first.get()
        for bab_type, shot_folder_getter in shot_folders:
            for start, end, path, name in self._get_shots_images(shot_folder_getter):
                yield path, start, end, "%s %s" % (bab_type, name), start-frame_start

    def _get_edited_object(self):
        return self._sequence.layout.blast.folder

    def _get_edited_path(self, button):
        return self._sequence.layout.blast.folder.get_valid_dirname()

    def _get_blender_arguments(self, button):
        return [self.images.get()]


class MakeMovContext(BABBlenderContext):

    _bab_group = flow.Parent(2)

    def load(self):
        import tempfile
        import logging
        import bpy

        settings = self._bab_action.get_settings()
        self.apply_settings(settings)

        bab_movie = self._bab_group.bab_movie
        bpy.context.scene.render.filepath = bab_movie.filename.get()
        bab_movie.do_add_to_reversion()
        frames_count = bpy.context.scene.frame_end - bpy.context.scene.frame_start
        logging.getLogger('kabaret.blender').info("MakeMov: Exporting %r frames to %r "
                                                  % (frames_count, bpy.context.scene.render.filepath))
        bpy.ops.render.render(animation=True, use_viewport=False)
        logging.getLogger('kabaret.blender').info("MakeMov: %r frames Exported to %r "
                                                  % (frames_count, bpy.context.scene.render.filepath))
        bab_movie.do_publish("Creating BAB Movie", True)


class MakeMovFromBlenderBAB(SequenceBABBlenderEdit):

    _bab_group = flow.Parent()
    _blender_context = flow.Child(MakeMovContext)

    def _get_command_args(self, button):
        from smks_studio.flow.organ.organ_procs.blender import run_worker
        import smks_studio.flow.organ.organ_procs.blender.bab as bab_template
        import shutil

        executable, blender_dir = self.get_blender(button)

        template_directory = os.path.join(blender_dir, "scripts", "startup", "bl_app_templates_system", "SMKS_BAB")
        if os.path.isdir(template_directory):
            shutil.rmtree(template_directory)
        try:
            os.makedirs(os.path.dirname(template_directory))
        except OSError:
            pass

        shutil.copytree(os.path.dirname(bab_template.__file__), template_directory)

        return [executable, self._bab_group.blender_bab.filename.get(), "--debug-python", "--python",
                run_worker.__file__.replace(".pyc", ".py"), "--"] + self._get_blender_arguments(button)


class QuickTimeVideo(ReversionFile):

    ICON = 'quicktime'

    full_path = flow.Computed().ui(hidden=True)
    open = flow.Child(QuickTime)

    def compute_child_value(self, child_value):
        if child_value is self.full_path:
            self.full_path.set(self.path())
        else:
            super(QuickTimeVideo, self).compute_child_value(child_value)

    def path_extension(self):
        return 'mov'


class BABBlenderGroup(SmksObject, FolderMixin):

    make_bab = flow.Child(SequenceBABBlenderEdit).ui(hidden=True)
    blender_bab = flow.Child(BlenderScene)
    make_mov = flow.Child(MakeMovFromBlenderBAB).ui(hidden=True)
    bab_movie = flow.Child(QuickTimeVideo)

    def path_basename(self):
        return "BAB"


class SequenceBABPDPlayer(BABPDPlayer):

    _sequence = flow.Parent()
    images = flow.Param(BABImageType.default(), BABImageType)

    OK = 'Run PDPlayer'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.OK]

    def _get_edited_path(self, button):
        return self._sequence.layout.blast.folder.get_valid_dirname()

    def _get_edited_paths(self, button):
        bab_shots = []
        shot_folder_getter = self.images.folder_getter()
        bab_shots.append((0, self._sequence.layout.blast.folder.get_valid_dirname()))

        for shot in self._sequence.shots.mapped_items():
            shot_index = shot.montage.index.get()
            bab_shots.append((shot_index, shot_folder_getter(shot)))
        return [x[1] for x in sorted(bab_shots, key=lambda x: x[0])]

    def _get_source_info(self, button):
        from collections import OrderedDict
        bab_shots = []
        shot_folders = []
        if self.images.get() != self.images.ALL:
            shot_folders = [self.images.folder_getter()]
        else:
            shot_folders = self.images.all_folder_getters()

        for shot_folder_getter in shot_folders:
            fps = self._sequence.film.settings.image.frame_rate.get()
            layout = self._sequence.layout
            start = layout.montage.first.get()
            info = dict(
                frame_start=0,
                frame_count=layout.montage.nb_frames.get(),
                frame_rate=fps
            )
            bab_shots.append((0, layout.blast.folder.get_valid_dirname(), info))

            for shot in self._sequence.shots.mapped_items():
                info = dict(
                    frame_start=shot.montage.first.get()-1-start,
                    frame_count=shot.montage.nb_frames.get(),
                    frame_rate=fps
                )
                shot_index = shot.montage.index.get()
                bab_shots.append((shot_index, shot_folder_getter(shot), info))
        return OrderedDict((
            (x[1], x[2]) for x in sorted(bab_shots, key=lambda x: x[0])
        ))


class Sequence(SmksObject, FolderMixin):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/sequences"

    ICON = 'sequence'

    film = flow.Parent(2).ui(hidden=True)

    layout = flow.Child(Layout)
    override_stage = flow.Child(SeqVrakStage)
    set_range = flow.Child(SetRangeFromSheetAction)
    shots = flow.Child(Shots)

    pack_report = flow.Child(PackReport).ui(hidden=True)
    open_report = flow.Child(ShowInGridDialogAction)
    export_casting_info = flow.Child(ExportCastingInfoAction)

    index = flow.Param(0).ui(hidden=True)
    remove_sequence = flow.Child(RemoveThisSequenceAction).ui(hidden=True)
    open_bab = flow.Child(SequenceBABPDPlayer)
    blender_bab = flow.Child(BABBlenderGroup)

    def get_ingrid_config_oids(self):
        return [
            self.pack_report.oid()
        ]

    def _sync_with_disk(self, logger, recursive=False):
        self.layout._sync_with_disk(logger, recursive)
        self.shots._sync_with_disk(logger, recursive)

    def export_castings_to_csv(self, path):
        import logging
        import csv

        base, ext = os.path.splitext(path)
        path = base + '_casting_by_shots' + ext
        with open(path, 'wb') as csvfile:
            csv_writer = csv.writer(csvfile, delimiter=';',
                                    quotechar='|', quoting=csv.QUOTE_MINIMAL)
            all_stars = set(item.asset.get().name() for item in self.layout.casting.mapped_items())
            csv_writer.writerow(['Shots/Casting'] + list(all_stars))
            for shot in self.shots.mapped_items():
                shot_casting = set(item.asset.get().name() for item in shot.casting.mapped_items())
                csv_writer.writerow([shot.name()] +
                                    ['x' if star in shot_casting else '' for star in all_stars])
        logging.getLogger('kabaret.smks_studio.sequence').info("CSV exported at %r" % path)

        path = base + '_shots_casting' + ext
        with open(path, 'wb') as csvfile:
            csv_writer = csv.writer(csvfile, delimiter=';',
                                    quotechar='|', quoting=csv.QUOTE_MINIMAL)
            csv_writer.writerow(['Shots', 'Casting'])
            for shot in self.shots.mapped_items():
                csv_writer.writerow([shot.name()] + shot.casting.mapped_names())
        logging.getLogger('kabaret.smks_studio.sequence').info("CSV exported at %r" % path)

    def get_settings(self):
        return self.film.get_settings()


class PrintSequence(Sequence):
    shots = flow.Child(PrintShots)


class RumbaSequence(Sequence):
    layout = indexed_relation(flow.Child(RumbaLayout), 2)
    shots = indexed_relation(flow.Child(RumbaShots), 3)


class CreateSequenceAction(flow.Action):

    ICON = 'add'

    _sequences = flow.Parent()

    sequence_name = flow.Param('S001')

    def allow_context(self, context):
        return True

    def get_buttons(self):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST):
            self.message.set("<font color='orange'><b>Please ask your lead before creating a sequence !</b></orange>")
        return ['Create']
        
    def run(self, button):
        seq_name = str(self.sequence_name.get()) # cannot use unicode in **kwargs :/
        new_seq = self._sequences.add(seq_name)
        project = self.root().project()
        try:
            cam = project.banks.get_default_cam()
        except RuntimeError as e:
            self.message.set("Shot %r created.\n"
                             "<font color='orange'>WARNING: %s</font>" % (seq_name, str(e)))
            cam = None
        else:
            new_seq.layout.casting.add_asset(cam)
            self.message.set('Sequence %r created.' % (seq_name,))
        self._sequences.touch()
        return self.get_result(goto=new_seq.oid(), close=cam is not None)


class Sequences(SmksMap, FolderMixin):

    ICON = 'sequence'
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/sequences"

    film = flow.Parent()

    create_sequence = flow.Child(CreateSequenceAction)
    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Sequence

    def add(self, seq_name, object_type=None):
        sequence = super(Sequences, self).add(seq_name, object_type)
        sequence.index.set(len(self))
        return sequence

    def path_basename(self):
        return ''

    def _sync_with_disk(self, logger, recursive=False):
        import os

        path = self.path()
        folders = [
            name for name in
            os.listdir(path)
            if (
                '.' not in name
                and '-' not in name
                and name != 'bank'
                and os.path.isdir(path+'/'+name)
            )
        ]
        for name in sorted(folders):
            if name not in self.mapped_names():
                logger('Adding Sequence', self.oid(), name)
                self.create_sequence.sequence_name.set(name)
                self.create_sequence.run(None)
            else:
                logger(' skipping creation of', name, '(already exists)')
            if recursive:
                seq = self.get_mapped(name)
                seq._sync_with_disk(logger, recursive)

        logger('Done syncing', self.oid(), '(recursive=%r)'%(recursive,))


class PrintSequences(Sequences):

    @classmethod
    def mapped_type(cls):
        return PrintSequence


class RumbaSequences(Sequences):

    @classmethod
    def mapped_type(cls):
        return RumbaSequence

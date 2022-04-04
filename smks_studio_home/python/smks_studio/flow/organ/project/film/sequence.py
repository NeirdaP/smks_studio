"""
Sequence Module
"""

import os
import logging

# lib import

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap, SmksAction, indexed_relation
from smks_studio.flow.common.file.file import File

from smks_studio.flow.common.user import UserType
from smks_studio.flow.common.user import UserDepartments

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.vrak import VrakStage
from smks_studio.flow.common.file.blender import BlenderBAB
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.action.video import QuickTime

from smks_studio.utils.flow_utils import SyncWithDiskAction
from smks_studio.flow.common.action.images import BABPDPlayer, BABImageType
from smks_studio.flow.common.action.blender import BABBlenderEdit
from smks_studio.flow.common.jobs.local_job import RunJobAction, SingleRunningJobs
from smks_studio.flow.common.jobs.blender_job import BlenderBABJob

from .shot import Shots, PrintShots, RumbaShots, Montage
from .layout import Layout, RumbaLayout
from .layout_split import SplitGroup
from smks_studio.flow.organ.project.casting import Casting


try:
    from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction
except ImportError:
    InGridConfig, ShowInGridDialogAction = flow.Object, flow.Action


class RemoveThisSequenceAction(SmksAction):

    SHOW_IN_PARENT_INLINE = False
    USER_RESTRICTION = UserType.LEAD_ARTIST

    _sequence = flow.Parent()
    _sequences = flow.Parent(2)
    
    confirm = flow.Param('')

    def needs_dialog(self):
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
            try:
                line.remove('')
            except ValueError:
                pass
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
                self.message.set("<font color='#F05656'>Please enter the splitting data</font>")
                return self.get_result(close=False)


class ExportCastingInfoAction(flow.Action):
    ICON = 'report'

    _sequence = flow.Parent()

    export_path = flow.Param('').ui(editor='path', mode='d')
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


class SequenceReport(InGridConfig):
    _SEP = '----------'

    _sequence = flow.Parent()
    departments = flow.Param([], UserDepartments)

    def __init__(self, *args, **kwargs):
        super(SequenceReport, self).__init__(*args, **kwargs)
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
        for shots in self._sequence.shots.mapped_items():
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
        from .shot_task import ShotTask
        columns = []
        shots_ = self._sequence.shots.mapped_names()
        if shots_:
            template = self._sequence.shots.get_mapped(shots_[0])
            for child in template._relations:
                if isinstance(child, flow.Child):
                    if issubclass(child.related_type, ShotTask):
                        task = getattr(template, child.name)
                        ui = child.get_ui(task)
                        for departement in self.departments.get():
                            if departement in task.departments():
                                columns.append(
                                    dict(display=ui.get("label") or task.name().title(),
                                         attribute=task.name())
                                )
                                break
        return columns

    def get_cell(self, row, column):
        shot = self.get_rows()[row]['display']
        asset = self._sequence.shots.get_mapped(shot)
        column = self.get_columns()[column]['attribute']

        bg = None
        fg = None
        oid = None
        display = getattr(asset, column.lower()).get_report()

        return dict(
            display=display,
            oid=oid,
            bg=bg,
            fg=fg,
        )


class OpenSequenceReport(ShowInGridDialogAction):
    """
    Open a grid displaying the status of all shots (It may be slow to display)
    """
    ICON = 'report'

    _sequence = flow.Parent()

    new_inGrid = flow.Param(False).ui(editor='bool', hidden=True)
    departments = flow.Param([], UserDepartments)

    def _fill_ui(self, ui):
        if not ui.get('tooltip'):
            ui['tooltip'] = self.__doc__

    def run(self, button):
        self._sequence.report.departments.set(self.departments.get())
        return super(OpenSequenceReport, self).run(button)


class MakeMovFromBABJob(BlenderBABJob):

    BACKGROUND = False

    _sequence = flow.Parent(3)
    _bab_group = flow.Parent(2)

    def get_blender_exe(self):
        return self._bab_group.blender_bab.blender_edit._get_executable('')

    def get_log_filename(self):
        sequence_path = self._sequence.path()
        log_path = os.path.normpath(
            sequence_path + '/.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_render(self, worker):
        import bpy
        import time

        time.sleep(5)

        bab_movie = self._bab_group.bab_movie
        bpy.context.scene.render.filepath = bab_movie.path()
        bpy.ops.render.render(animation=True, use_viewport=False)
        worker.message("Exported into %r " % bpy.context.scene.render.filepath)
        bab_movie.do_publish("Creating BAB Movie", True)
        worker.set_progress(10, 10, "Export Done")

    def run_job(self, worker):
        import bpy
        import threading

        from smks_studio.flow.common.dcc_scripts.blender import utils

        NB_STEPS = 10

        worker.set_log_filename(self.get_log_filename())
        bab_movie = self._bab_group.bab_movie
        bab_scene = self._bab_group.blender_bab

        bpy.context.scene.render.filepath = bab_movie.filename.get()
        bab_movie.add_to_versioning()
        worker.set_progress(1, NB_STEPS, "Configuration...")

        bpy.ops.wm.open_mainfile(filepath=bab_scene.get_direct_read_path())
        settings = self._bab_group.get_settings()
        utils.apply_settings(settings)
        utils.set_render_settings()

        worker.set_progress(2, NB_STEPS, "Export... (Progression Not Available)")
        worker.message("Exporting from frame %r to frame %r into %r "
                                                  % (bpy.context.scene.frame_start, bpy.context.scene.frame_end,
                                                     bpy.context.scene.render.filepath))

        threading.Thread(target=self.run_render, args=[worker]).start()


class MakeMovFromBABJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return MakeMovFromBABJob

    def create_job(self, show_console=False, force=False):
        self.unlock(5)
        return super(MakeMovFromBABJobs, self).create_job(show_console, force)


class SubmitMakeMovFromBAB(RunJobAction):

    ICON = 'quicktime'

    _bab_group = flow.Parent()

    def _get_jobs(self, button):
        return self._bab_group.make_mov_jobs

    def _configure_job(self, job, button):
        pass


class QuickTimeVideo(File):

    ICON = 'quicktime'

    full_path = flow.Computed().ui(hidden=True)
    open = flow.Child(QuickTime)  # type: QuickTime

    def compute_child_value(self, child_value):
        if child_value is self.full_path:
            self.full_path.set(self.path())
        else:
            super(QuickTimeVideo, self).compute_child_value(child_value)

    def path_extension(self):
        return 'mov'


class OpenBlenderBAB(BABBlenderEdit):

    _bab_group = flow.Parent()

    def _get_edited_object(self):
        return self._bab_group.blender_bab

    def get_settings_dict(self):
        return self._bab_group.get_settings()

    
class MakeBABJob(BlenderBABJob):
    images = flow.Param(BABImageType.default(), BABImageType)

    _sequence = flow.Parent(3)
    _bab_group = flow.Parent(2)

    def get_log_filename(self):
        sequence_path = self._sequence.path()
        log_path = os.path.normpath(
            sequence_path + '/.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def get_blender_exe(self):
        return self._bab_group.blender_bab.blender_edit._get_executable('')

    def _get_shots_images(self, shot_folder_getter):
        sequence = self._sequence
        bab_shots = []
        for shot in sequence.shots.mapped_items():
            shot_index = shot.montage.index.get()
            images_path, metadata = shot_folder_getter(shot)
            if os.path.exists(images_path):
                bab_shots.append((shot_index, shot.montage.first.get(),
                                  shot.montage.last.get(), images_path,
                                  shot.name(), metadata))
            else:
                logging.getLogger("smks_studio.sequence.bab").debug("Cannot find images for %s" % shot)
        return [x[1:] for x in sorted(bab_shots, key=lambda x: x[0])]

    def get_images(self):
        images_type = None
        if self.images.get() != self.images.ALL:
            shot_folders = [(images_type, self.images.folder_getter(images_type))]
        else:
            shot_folders = self.images.all_folder_getters()

        layout = self._sequence.layout
        montage = layout.get_montage()
        yield layout.blast.folder.get_valid_dirname(), montage.first.get(), montage.last.get(), \
              "Layout", 0, dict()
        frame_start = montage.first.get()
        for bab_type, shot_folder_getter in shot_folders:
            for start, end, path, name, metadata in self._get_shots_images(shot_folder_getter):
                yield path, start, end, "%s %s" % (bab_type, name), start-frame_start, metadata

    def set_load_progress(self, message, progression):
        self.set_progress(progression*0.75, 100, message)

    def run_job(self, worker):
        import bpy
        import tempfile
        import shutil

        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        settings = self._bab_group.get_settings()
        blender_utils.apply_settings(settings)

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True
        bpy.context.preferences.system.memory_cache_limit = 12288

        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'
        images = list(self.get_images())
        blender_utils.import_media(images, notify_progress=self.set_load_progress)

        blender_bab = self._bab_group.blender_bab
        blender_bab.add_to_versioning()
        tmp_file = tempfile.NamedTemporaryFile(suffix='.blend', delete=False).name
        blender_utils.save_scene(tmp_file)
        shutil.copyfile(tmp_file, blender_bab.path())
        self.set_progress(80, 100, "Publishing BAB")
        blender_bab.do_publish("Initialize BAB", True)
        self.set_progress(90, 100, "Build proxy...")


class MakeBABJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return MakeBABJob
    
    def create_job(self, show_console=False, force=False):
        self.unlock(5)
        return super(MakeBABJobs, self).create_job(show_console, force)


class SubmitMakeBABJobs(RunJobAction):

    ICON = 'blender'

    _bab_group = flow.Parent()
    images = flow.Param(BABImageType.default(), BABImageType)

    def _get_jobs(self, button):
        return self._bab_group.make_bab_jobs

    def _configure_job(self, job, button):
        job.images.set(self.images.get())


class BABBlenderGroup(SmksObject, FolderMixin):

    ICON = 'blender'

    _sequence = flow.Parent()

    # settings = flow.Child(SettingsGroup)  # type: SettingsGroup
    make_bab = flow.Child(SubmitMakeBABJobs)  # type: SubmitMakeBABJobs
    open_bab = flow.Child(OpenBlenderBAB)  # type: OpenBlenderBAB
    blender_bab = flow.Child(BlenderBAB)  # type: BlenderBAB
    make_mov = flow.Child(SubmitMakeMovFromBAB)  # type: SubmitMakeMovFromBAB
    bab_movie = flow.Child(QuickTimeVideo)  # type: QuickTimeVideo

    with flow.group("Pipe Stuff"):
        make_bab_jobs = flow.Child(MakeBABJobs).ui(hidden=True)
        make_mov_jobs = flow.Child(MakeMovFromBABJobs).ui(hidden=True)

    def path_basename(self):
        return "BAB"

    def get_settings(self):
        return self._sequence.get_settings().image.as_dict()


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
            shot_folders = [(self.images.get(), self.images.folder_getter())]
        else:
            shot_folders = self.images.all_folder_getters()

        for type, shot_folder_getter in shot_folders:
            fps = self._sequence.film.settings.image.frame_rate.get()
            layout = self._sequence.layout
            montage = layout.get_montage()
            start = montage.first.get()
            info = dict(
                frame_start=0,
                frame_count=montage.nb_frames.get(),
                frame_rate=fps
            )
            bab_shots.append((0, layout.blast.folder.get_valid_dirname(), info))

            for shot in self._sequence.shots.mapped_items():
                path, colorspace = shot_folder_getter(shot)
                info = dict(
                    colorspace=colorspace,
                    frame_start=shot.montage.first.get()-1-start,
                    frame_count=shot.montage.nb_frames.get(),
                    frame_rate=fps
                )
                shot_index = shot.montage.index.get()
                bab_shots.append((shot_index, path, info))
        return OrderedDict((
            (x[1], x[2]) for x in sorted(bab_shots, key=lambda x: x[0])
        ))


class SequenceMontage(Montage):

    def get_scene_range(self):
        return int(self.first.get()), int(self.last.get())

    def set_scene_range(self, first, last):
        self.first.set(first)
        self.last.set(last)


class Sequence(SmksObject, FolderMixin):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/sequences"

    ICON = 'sequence'

    film = flow.Parent(2).ui(hidden=True)

    montage = flow.Child(SequenceMontage)  # type: SequenceMontage
    casting = flow.Child(Casting)  # type: Casting
    layout = flow.Child(Layout)  # type: Layout
    split = flow.Child(SplitGroup)  # type: SplitGroup
    shots = flow.Child(Shots).ui(expanded=True, default_height=300)

    with flow.group("Extra Files"):
        override_stage = flow.Child(SeqVrakStage)  # type: SeqVrakStage
        blender_bab = flow.Child(BABBlenderGroup)  # type: BABBlenderGroup

    with flow.group("Seq Actions"):
        set_range = flow.Child(SetRangeFromSheetAction)  # type: SetRangeFromSheetAction
        open_report = flow.Child(OpenSequenceReport)  # type: OpenSequenceReport
        export_casting_info = flow.Child(ExportCastingInfoAction)  # type: ExportCastingInfoAction
        remove_sequence = flow.Child(RemoveThisSequenceAction)  # type: RemoveThisSequenceAction
        open_bab = flow.Child(SequenceBABPDPlayer)  # type: SequenceBABPDPlayer

    report = flow.Child(SequenceReport).ui(hidden=True)
    index = flow.Param(0).ui(hidden=True)

    def get_ingrid_config_oids(self):
        return [
            self.report.oid()
        ]

    def get_casting(self):
        return self.casting

    def get_casting_info(self, base_casting=None):
        '''
        Return a dict of:
             casted_id -> [bank, asset_type, name, index, namespace, for_anim]

        Used by some clients with client.cmds.Projects.call()
        '''
        return self.get_casting().get_anim_casting_info(usable_only=False)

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
            csv_writer = csv.writer(csvfile, delimiter=';', quotechar='|', quoting=csv.QUOTE_MINIMAL)
            csv_writer.writerow(['Shots', 'Casting'])
            for shot in self.shots.mapped_items():
                csv_writer.writerow([shot.name()] + shot.casting.mapped_names())
        logging.getLogger('kabaret.smks_studio.sequence').info("CSV exported at %r" % path)

    def update_bab(self):
        return  # disable it for now, it is not used
        # self.blender_bab.make_bab.images.set(BABImageType.ALL)
        # self.blender_bab.make_bab.run_without_confirm()

    def get_settings(self):
        return self.film.get_settings()


class PrintSequence(Sequence):
    shots = flow.Child(PrintShots)  # type: PrintShots


class RumbaSequence(Sequence):
    layout = indexed_relation(flow.Child(RumbaLayout), 2)
    shots = indexed_relation(flow.Child(RumbaShots), 3).ui(expanded=True)


class CreateSequenceAction(SmksAction):

    ICON = 'add'

    _sequences = flow.Parent()

    sequence_name = flow.Param('S001')

    OK = 'Create'
    DEFAULT_MESSAGE = "Create a new sequence:"

    def get_buttons(self):
        from smks_studio.flow.common.user import UserType
        current_user = self.root().session().cmds.Flow.current_user()

        buttons = super(CreateSequenceAction, self).get_buttons()
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST):
            self.message.set("<font color='orange'><b>Please ask your lead before creating a sequence !</b></orange>")
        return buttons
        
    def run(self, button):
        if button == self.CANCEL:
            return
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
            new_seq.casting.add_asset(cam)
            self.message.set('Sequence %r created.' % (seq_name,))
        self._sequences.touch()
        return self.get_result(goto=new_seq.oid(), close=cam is not None)


class Sequences(SmksMap, FolderMixin):

    ICON = 'sequence'
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/sequences"

    film = flow.Parent()

    create_sequence = flow.Child(CreateSequenceAction)  # type: CreateSequenceAction
    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Sequence

    def add(self, seq_name, object_type=None):
        sequence = super(Sequences, self).add(seq_name, object_type)
        sequence.index.set(len(self))
        return sequence

    def mapped_items(self, page_num=0, page_size=None):
        items = super(Sequences, self).mapped_items(page_num, page_size)
        return sorted(items, key=lambda item:item.index.get())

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
                and name != 'asset'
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

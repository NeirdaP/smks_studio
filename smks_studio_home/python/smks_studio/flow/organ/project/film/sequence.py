"""
Sequence Module
"""

import os
import logging

# lib import

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap, indexed_relation

from smks_studio.flow.common.user import UserDepartments

# smks_studio.flow.organ imports
from ...file.vrak import VrakStage
from ...file.blender import BlenderScene
from ...file.path import FolderMixin
from ...file.reversion_file import ReversionFile
from ...file.video import QuickTime

from .shot import Shots, PrintShots, RumbaShots
from .layout import Layout, RumbaLayout

from ...utils.flow_utils import SyncWithDiskAction
from ...file.browsing.browser import BABPDPlayer, BABImageType
from ...action.blender import BlenderEdit, BABBlenderContext
from smks_studio.flow.organ.jobs.local_job import OrganLocalJob, RunJobAction, SingleRunningJobs
from smks_studio.flow.organ.jobs.blender_job import BlenderJob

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


class MakeMovContext(BABBlenderContext):

    _bab_group = flow.Parent(2)

    def load(self):
        import tempfile
        import logging
        import bpy
        import sys

        sys.stdout.flush()

        bab_movie = self._bab_group.bab_movie
        bpy.context.scene.render.filepath = bab_movie.filename.get()
        bab_movie.do_add_to_reversion()
        logging.getLogger('kabaret.blender').info("MakeMov: Exporting from frame %r to frame %r into %r "
                                                  % (bpy.context.scene.frame_start, bpy.context.scene.frame_end,
                                                     bpy.context.scene.render.filepath))
        bpy.ops.render.render(animation=True, use_viewport=False)
        logging.getLogger('kabaret.blender').info("MakeMov: Exported into %r " % bpy.context.scene.render.filepath)
        bab_movie.do_publish("Creating BAB Movie", True)


class MakeMovFromBlenderBAB(BlenderEdit):

    ICON = 'quicktime'

    _bab_group = flow.Parent()
    _blender_context = flow.Child(MakeMovContext)

    OK = "Make MOV"

    @classmethod
    def watch_process(cls, process):
        import time
        import sys
        import re
        import logging

        start, count = 0, 0
        range_matcher = re.compile(r"MakeMov: Exporting from frame (\d+) to frame (\d+)")
        frame_matcher = re.compile(r"Append frame (\d+)")
        logger = logging.getLogger('kabaret.smks_studio.blender')
        try:
            while process and process.returncode is None:
                time.sleep(0.2)
                line = process.stdout.readline()
                while line:
                    line = line.decode("latin1")
                    if "MakeMov: Exporting" in line:
                        match = range_matcher.search(line)
                        if match:
                            start = float(match.group(1))
                            count = float(match.group(2)) - start
                    if count:
                        match = frame_matcher.match(line)
                        if match:
                            logger.info("Exporting MOV\nprogress:%r" % (100*(float(match.group(1))-start)/count))
                    sys.stdout.write(line)
                    line = process.stdout.readline()
                process.poll()
        except (OSError, IOError, RuntimeError):
            pass

    def allow_context(self, context):
        return self._bab_group.blender_bab.exists.get()

    def _get_edited_object(self):
        return self._bab_group.blender_bab

    def is_batch_mode(self, button):
        return True

    def run(self, button):
        import subprocess
        import threading

        if button == self.CANCEL:
            return
        if self.is_running():
            if button != 'Open another one...':
                self.message.set(self.message.get() + '!!')
                return
        if self._ask_wait and button != self.FORCE:
            return
        command_args = self._get_command_args(button)
        env = self.get_environment_dict(button)

        popen = subprocess.Popen(command_args, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

        if self.TRACK_PROCESS:
            self.popen = popen
        watcher = threading.Thread(target=self.watch_process, args=(self.popen,))
        watcher.start()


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


class OpenBlenderBAB(BlenderEdit):

    _bab_group = flow.Parent()

    def _get_edited_object(self):
        return self._bab_group.blender_bab

    def get_settings_dict(self):
        return self._bab_group.get_settings()

    
class MakeBABJob(BlenderJob):
    images = flow.Param(BABImageType.default(), BABImageType)

    _sequence = flow.Parent(3)
    _bab_group = flow.Parent(2)

    def get_log_filename(self):
        sequence_path = self._sequence.path()
        log_path = os.path.normpath(
            sequence_path + '/.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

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
        yield layout.blast.folder.get_valid_dirname(), layout.montage.first.get(), layout.montage.last.get(), \
              "Layout", 0, dict()
        frame_start = layout.montage.first.get()
        for bab_type, shot_folder_getter in shot_folders:
            for start, end, path, name, metadata in self._get_shots_images(shot_folder_getter):
                yield path, start, end, "%s %s" % (bab_type, name), start-frame_start, metadata

    def set_load_progress(self, message, progression):
        self.set_progress(progression*0.75, 100, message)

    def run_job(self, worker):
        import bpy
        import tempfile
        import shutil

        from smks_studio.flow.organ.organ_procs.blender import utils

        settings = self._bab_group.get_settings()
        utils.apply_settings(settings)

        bpy.context.scene.sequence_editor.use_cache_final = False
        bpy.context.scene.sequence_editor.use_cache_raw = True
        bpy.context.preferences.system.memory_cache_limit = 12288
        proxy_dir = os.path.expanduser("~/Documents/blender/cache/%s" % self.root().project().name())
        try:
            os.makedirs(proxy_dir)
        except OSError:
            pass
        bpy.context.scene.sequence_editor.proxy_storage = 'PROJECT'
        bpy.context.scene.sequence_editor.proxy_dir = proxy_dir
        images = list(self.get_images())
        utils.import_media(images, notify_progress=self.set_load_progress)

        blender_bab = self._bab_group.blender_bab
        blender_bab.do_add_to_reversion()
        tmp_file = tempfile.NamedTemporaryFile(suffix='.blend', delete=False).name
        bpy.ops.wm.save_as_mainfile(filepath=tmp_file)
        shutil.copyfile(tmp_file, blender_bab.path())
        self.set_progress(80, 100, "Publishing BAB")
        blender_bab.do_publish("Initialize BAB", True)
        self.set_progress(85, 100, "BAB Built !")
        self.set_progress(90, 100, "Build proxy...")
        if "Default" in bpy.data.screens:
            for area in bpy.data.screens["Default"].areas:
                for space in area.spaces:
                    if isinstance(space, bpy.types.SpaceSequenceEditor):
                        space.proxy_render_size = "PROXY_50"
        bpy.ops.sequencer.rebuild_proxy()

    def initialize_blender_template(self):
        import smks_studio.flow.organ.organ_procs.blender.bab as bab_template
        import shutil
        blender_dir = os.path.dirname(self._bab_group.open_bab._get_executable(''))

        version_dir = [dir for dir in os.listdir(blender_dir) if dir.startswith('2')][0]

        template_directory = os.path.join(blender_dir, version_dir, "scripts", "startup",
                                          "bl_app_templates_system", "SMKS_BAB")
        if os.path.isdir(template_directory):
            shutil.rmtree(template_directory)
        try:
            os.makedirs(os.path.dirname(template_directory))
        except OSError:
            pass

        shutil.copytree(os.path.dirname(bab_template.__file__), template_directory)
        return "SMKS_BAB"

    def submit(self):
        from smks_studio.flow.organ.jobs.worker import blender_worker
        template = self.initialize_blender_template()

        command_args = [BlenderEdit.get_default_executable(''), '-b', "--debug-python"]
        command_args += ["--app-template", template]
        command_args = command_args + ["--python", blender_worker.__file__.replace(".pyc", ".py"), "--",  self.oid()]

        return self._create_process(command_args)


class MakeBABJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return MakeBABJob
    
    def create_job(self, force=False):
        self.unlock(3)
        return super(MakeBABJobs, self).create_job(force)


class SubmitMakeBABJobs(RunJobAction):

    ICON = 'blender'

    _bab_group = flow.Parent()
    images = flow.Param(BABImageType.default(), BABImageType)

    def _get_jobs(self, button):
        return self._bab_group.make_bab_jobs

    def _configure_job(self, job, button):
        job.images.set(self.images.get())


class BABBlenderGroup(SmksObject, FolderMixin):

    _sequence = flow.Parent()

    make_bab = flow.Child(SubmitMakeBABJobs)
    open_bab = flow.Child(OpenBlenderBAB)
    blender_bab = flow.Child(BlenderScene)
    make_mov = flow.Child(MakeMovFromBlenderBAB).ui(hidden=True)
    bab_movie = flow.Child(QuickTimeVideo)
    
    make_bab_jobs = flow.Child(MakeBABJobs)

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


class Sequence(SmksObject, FolderMixin):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/sequences"

    ICON = 'sequence'

    film = flow.Parent(2).ui(hidden=True)

    layout = flow.Child(Layout)
    override_stage = flow.Child(SeqVrakStage)
    set_range = flow.Child(SetRangeFromSheetAction)
    shots = flow.Child(Shots).ui(expanded=True)

    report = flow.Child(SequenceReport).ui(hidden=True)
    open_report = flow.Child(OpenSequenceReport)
    export_casting_info = flow.Child(ExportCastingInfoAction)

    index = flow.Param(0).ui(hidden=True)
    remove_sequence = flow.Child(RemoveThisSequenceAction).ui(hidden=True)
    open_bab = flow.Child(SequenceBABPDPlayer)
    blender_bab = flow.Child(BABBlenderGroup)

    def get_ingrid_config_oids(self):
        return [
            self.report.oid()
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

    def update_bab(self):
        self.blender_bab.make_bab.images.set(BABImageType.ALL)
        self.blender_bab.make_bab.run("")

    def get_settings(self):
        return self.film.get_settings()


class PrintSequence(Sequence):
    shots = flow.Child(PrintShots)


class RumbaSequence(Sequence):
    layout = indexed_relation(flow.Child(RumbaLayout), 2)
    shots = indexed_relation(flow.Child(RumbaShots), 3).ui(expanded=True)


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

import os

# lib import

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ...file.vrak import VrakStage
from ...file.path import FolderMixin

from .shot import Shots
from .layout import Layout

from ...utils.flow_utils import SyncWithDiskAction
from kabaret.ingrid.flow_objects import InGridConfig, ShowInGridDialogAction
from ...file.browsing.browser import BABPDPlayer
from smks_studio.flow.organ.action.edit_action import EditAction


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


class BABImageType(flow.values.ChoiceValue):

    BLAST, LIGHTING, COMPO, POLISH, ALL = "Blast", "Lighting", "Compo", "Polish", "Maxi Best-Of"
    CHOICES = [BLAST, LIGHTING, COMPO, POLISH, ALL]

    @classmethod
    def default(cls):
        return cls.BLAST

    @staticmethod
    def _is_image(filename):
        return any((filename.endswith(extension) for extension in [".png", ".jpg", ".jpeg", ".exr"]))

    @staticmethod
    def get_images_folder(folder):
        files = os.listdir(folder)
        if not any((BABImageType._is_image(filename) for filename in files)) and "rgba" in files:
            return os.path.join(folder, "rgba")
        return folder

    @staticmethod
    def _blast_folder(shot):
        return shot.anim.blast.folder.get_valid_dirname()

    @staticmethod
    def _lighting_folder(shot):
        if "Render_RGB" in shot.lighting.layers.mapped_names():
            products = shot.lighting.layers.get_mapped("Render_RGB").products()
        else:
            layers = sorted(shot.lighting.layers.mapped_names())
            products = shot.lighting.layers.get_mapped(layers[0]).products()
        for product_name in products:
            if ".rgb" in product_name:
                folder = products[product_name][1]
                return folder
        product_names = list(sorted(products.keys()))
        return products[product_names[0]][1]

    @staticmethod
    def _compo_folder(shot):
        if "Out" in shot.comp.layers.mapped_names():
            folder = shot.comp.layers.get_mapped("Out").get_valid_dirname()
        else:
            folder = shot.comp.layers.mapped_items()[0].get_valid_dirname()
        return BABImageType.get_images_folder(folder)

    @staticmethod
    def _polish_folder(shot):
        return shot.polish.render.get_valid_dirname()

    def folder_getter(self, type=None):
        if type is None or type not in self.CHOICES:
            type = self.get()
        if type == BABImageType.LIGHTING:
            return self._lighting_folder
        if type == BABImageType.COMPO:
            return self._compo_folder
        if type == BABImageType.POLISH:
            return self._polish_folder
        return self._blast_folder

    def all_folder_getters(self):
        return [self.folder_getter(type) for type in self.CHOICES[:-1]]


class SequenceBABBlenderContext(flow.Object):

    _bab_action = flow.Parent()
    IMG_EXT = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png']

    def _get_shots_images(self, shot_folder):
        sequence = self._bab_action._sequence
        bab_shots = []
        for shot in sequence.shots.mapped_items():
            shot_index = shot.montage.index.get()
            bab_shots.append((shot_index, shot.montage.first.get(), shot.montage.last.get(), shot_folder(shot)))
        return [x[1:] for x in sorted(bab_shots, key=lambda x: x[0])]

    @classmethod
    def get_pattern_from_sequence_directory(cls, source_path):
        pattern = ''
        start_number, end_number = -1, -1
        if os.path.isdir(source_path):
            files = os.listdir(source_path)
        elif os.path.isfile(source_path):
            files = [os.path.basename(source_path)]
        else:
            return ""
        for file in files:
            if any((file.endswith(ext) for ext in cls.IMG_EXT)):
                for i in range(len(file)-1, 0, -1):
                    if file[i].isdigit():
                        end_number = start_number = i
                        while file[start_number].isdigit():
                            start_number = start_number - 1
                        break
                if start_number > 0:
                    pattern = file[:start_number+1] + '%' + '0%dd' % (end_number-start_number) + file[end_number+1:]
                break
        return pattern

    def load_sequence(self, seqs, source_path, start, end, name="Seq", position=0):
        import bpy
        if os.path.isfile(source_path):
            directory = os.path.dirname(source_path)
        else:
            directory = source_path
        pattern = self.get_pattern_from_sequence_directory(source_path)
        if not pattern:
            return None
        print(pattern)
        image_seq = seqs.new_image(name=name,
                                   filepath=os.path.abspath(os.path.join(directory, pattern % start)), channel=2,
                                   frame_start=position)
        image_seq.frame_final_duration = 1
        for i in range(start + 1, end + 1):
            image_seq.elements.append(pattern % i)
        image_seq.blend_type = 'ALPHA_OVER'

        return image_seq

    def load(self):
        import sys
        import bpy

        argv = sys.argv
        argv = argv[argv.index("--") + 1:]
        images_type = None
        if argv:
            images_type = argv[0]
        if images_type != self._bab_action.images.ALL:
            shot_folders = [self._bab_action.images.folder_getter(images_type)]
        else:
            shot_folders = self._bab_action.images.all_folder_getters()

        frame_end = bpy.context.scene.frame_end
        frame_start = self._bab_action._sequence.layout.montage.first.get()
        seqs = bpy.context.scene.sequence_editor.sequences

        layout = self._bab_action._sequence.layout
        self.load_sequence(seqs, layout.blast.folder.get_valid_dirname(),
                           layout.montage.first.get(), layout.montage.last.get(), "Layout", 0)

        for shot_folder in shot_folders:
            for start, end, path in self._get_shots_images(shot_folder):
                self.load_sequence(seqs, path, start, end, "%s BAB" % images_type, start-frame_start)
                frame_end = max(frame_end, end)

        bpy.context.scene.frame_end = frame_end - frame_start
        bpy.context.scene.frame_start = 0


class SequenceBABBlender(EditAction):

    ICON = 'blender'

    _sequence = flow.Parent()
    images = flow.Param(BABImageType.default(), BABImageType)

    _blender_context = flow.Child(SequenceBABBlenderContext)

    OK = 'Open BAB'

    @classmethod
    def get_default_executable(cls, button):
        return r"I:\bin\Blender Foundation\Blender\blender.exe"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.OK]

    def _get_edited_object(self):
        return self._sequence.layout.blast.folder

    def _get_edited_path(self, button):
        return self._sequence.layout.blast.folder.get_valid_dirname()

    def _get_context_node(self, button):
        return self._blender_context

    def get_environment_dict(self, button, for_rendering=False):
        import smks_studio
        env = super(SequenceBABBlender, self).get_environment_dict(button, for_rendering)
        env["KABARET_CONTEXT_OID"] = str(self._blender_context.oid())
        env["PYTHONPATH"] = os.path.dirname(os.path.dirname(smks_studio.__file__))
        return env

    def _get_command_args(self, button):
        from smks_studio.flow.organ.organ_procs.blender import run_startup
        import smks_studio.flow.organ.organ_procs.blender.bab as bab_template
        import shutil

        executable = self._get_executable(button)

        blender_dir = os.path.join(os.path.dirname(executable))
        for element in os.listdir(blender_dir):
            if element.startswith("2."):
                blender_dir = os.path.join(blender_dir, element)
                break
        template_directory = os.path.join(blender_dir, "scripts", "startup", "bl_app_templates_system", "SMKS_BAB")
        if os.path.isdir(template_directory):
            shutil.rmtree(template_directory)

        try:
            os.makedirs(os.path.dirname(template_directory))
        except OSError:
            pass

        shutil.copytree(os.path.dirname(bab_template.__file__), template_directory)

        return [executable, "--app-template", "SMKS_BAB", "--python", run_startup.__file__.replace(".pyc", ".py"),
                "--", self.images.get()]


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
        shot_folder = self.images.folder_getter()
        bab_shots.append((0, self._sequence.layout.blast.folder.get_valid_dirname()))

        for shot in self._sequence.shots.mapped_items():
            shot_index = shot.montage.index.get()
            bab_shots.append((shot_index, shot_folder(shot)))
        return [x[1] for x in sorted(bab_shots, key=lambda x: x[0])]

    def _get_source_info(self, button):
        from collections import OrderedDict
        bab_shots = []
        shot_folders = []
        if self.images.get() != self.images.ALL:
            shot_folders = [self.images.folder_getter()]
        else:
            shot_folders = self.images.all_folder_getters()

        for shot_folder in shot_folders:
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
                bab_shots.append((shot_index, shot_folder(shot), info))
        return OrderedDict((
            (x[1], x[2]) for x in sorted(bab_shots, key=lambda x: x[0])
        ))


class Sequence(flow.Object, FolderMixin):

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
    open_blender_bab = flow.Child(SequenceBABBlender)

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


class CreateSequenceAction(flow.Action):

    ICON = 'add'

    _sequences = flow.Parent()

    sequence_name = flow.Param('S001')

    def allow_context(self, context):
        return True

    def get_buttons(self):
        self.message.set('Enter Sequence name and click "Create".')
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


class Sequences(flow.Map, FolderMixin):

    ICON = 'sequence'

    film = flow.Parent()

    create_sequence = flow.Child(CreateSequenceAction)
    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Sequence

    def add(self, seq_name, object_type=Sequence):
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

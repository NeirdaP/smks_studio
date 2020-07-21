import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject, SmksMap

from smks_kabaret.values.choices import FilterChoices, ClearChoices, SelectAllChoices

# smks_studio.flow.organ imports
from ..action.edit_action import ExploreEditAction
from ..file.browsing.browser import FolderBrowser
from ..file.path import FolderMixin
from ..file.afterfx import AfterFXScript, InitializeScriptAction

from ..utils.flow_utils import SyncWithDiskAction

from smks_studio.flow.organ.file.video import ConvertVideo, VideoPlayerChoice
from .settings import Settings

from smks_studio.flow.organ.project.film.shot import Shot
from smks_studio.flow.organ.project.film.shot_task import ShotTask


class ExploreFolderMixinEditAction(ExploreEditAction):
    
    def _get_raw_path(self):
        return self._file.path()


class InitializeCutAction(InitializeScriptAction):
    
    CANCEL, OK, FORCE = 'Cancel', 'Initialize', 'Reset'

    def get_buttons(self):
        if self._file.exists.get():
            self.message.set("<font color='orange'>This file already exists !</font>")
            return [self.CANCEL, self.FORCE]
        return [self.CANCEL, self.OK]

    def run(self, button):
        settings = self.get_settings()
        _inputs = self._task.get_inputs()
        inputs = []
        if _inputs:
            start, end = _inputs[0][2], _inputs[0][3]
            for name, path, i_start, i_end, oid in _inputs:
                start = min(start, i_start)
                end = max(end, i_end)
                inputs.append((name, path, i_start, i_end, i_start))

            settings["duration"] = end + 1

        settings['use_beep'] = True
        self._file.do_init(settings, inputs)


class UpdateCutInputsAction(InitializeScriptAction):

    def allow_context(self, context):
        return self._file.exists.get()

    def get_buttons(self):
        return ['Update']

    def run(self, button):
        self._file.add_inputs(self._task.get_inputs())


class CutComp(AfterFXScript):

    cut = flow.Parent()

    initialize = flow.Child(InitializeCutAction).ui(hidden=True)
    update = flow.Child(UpdateCutInputsAction).ui(hidden=True)

    def path_extension(self):
        return 'aep'
    
    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ext or ''

        cut_name = self.cut.name()
        edit_name = self.cut.edit.name()
        
        return '%s_%s-%s.%s' % (edit_name, cut_name, self.name(), ext)

    def main_comp_name(self):
        edit_name = self.cut.edit.name()
        cut_name = self.cut.name()
        if 'delivery' not in cut_name.lower():
            cut_name += "_Delivery"
        return '%s_%s-Cut' % (edit_name, cut_name)


class CastingChoice(flow.values.MultiChoiceValue):
    _casting = flow.Parent(2)

    STRICT_CHOICES = True

    def __init__(self, parent, name):
        super(CastingChoice, self).__init__(parent, name)
        self._choices = []

    def choices(self):
        try:
            self._choices = self._casting.mapped_names()
        except:
            return ['Error in choice list !']
        return self._choices


class RemoveShotTasksAction(flow.Action):
    ICON = 'delete'

    _casting = flow.Parent()

    assets_to_delete = flow.Param([], CastingChoice)

    confirm_label = flow.Label("Are you sure ?")
    confirm_param = flow.SessionParam(False).ui(editor='bool', label="I know what i'm doing !")

    CANCEL, OK = 'Cancel', 'Remove Them Moda Fucka !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.assets_to_delete.set([])
        self.confirm_param.set(False)
        self.message.set("Select the assets to remove from casting:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button != self.CANCEL:
            if not self.confirm_param.get():
                self.message.set("<font color='orange'>Please confirm the removing.</font>")
                return self.get_result(close=False)
            self._casting.remove_assets(self.assets_to_delete.get_items_names())
            return self.get_result()


class AddShotLightingToCasting(flow.ConnectAction):
    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, Shot) and not o.oid().startswith(self._casting.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s Lighting to %s' % (', '.join(labels), self._casting._cut.name())

    def run(self, objects, urls):
        for o in objects:
            shot_task = None
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, Shot):
                    shot_task = o.lighting
                if shot_task:
                    self._casting.add(shot_task)
        self._casting.touch()


class AddShotAnimToCasting(flow.ConnectAction):
    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, Shot) and not o.oid().startswith(self._casting.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s Anim to %s' % (', '.join(labels), self._casting._cut.name())

    def run(self, objects, urls):
        for o in objects:
            shot_task = None
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, Shot):
                    shot_task = o.anim
                if shot_task:
                    item = self._casting.add(shot_task)
                    item.set_layers(shot_task.products_names())
        self._casting.touch()


class AddShotCompToCasting(flow.ConnectAction):
    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, Shot) and not o.oid().startswith(self._casting.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s Comp to %s' % (', '.join(labels), self._casting._cut.name())

    def run(self, objects, urls):
        for o in objects:
            shot_task = None
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, Shot):
                    shot_task = o.comp
                if shot_task:
                    self._casting.add(shot_task)
        self._casting.touch()


class AddShotAllToCasting(flow.ConnectAction):
    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, Shot) and not o.oid().startswith(self._casting.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s Maxi Best-Of to %s' % (', '.join(labels), self._casting._cut.name())

    def run(self, objects, urls):
        for o in objects:
            if not o.oid().startswith(self._casting.oid()):
                if isinstance(o, Shot):
                    shot_task = o.anim
                    self._casting.add(shot_task)
                    shot_task = o.lighting
                    self._casting.add(shot_task)
                    shot_task = o.comp
                    self._casting.add(shot_task)
        self._casting.touch()


class RemoveShotTaskFromCasting(flow.ConnectAction):
    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        removable_objects = [o for o in objects if isinstance(o, ShotTask) and self._casting.has_asset(o)]
        if not removable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in removable_objects]
        return 'Remove %s from %s' % (', '.join(labels), self._casting.shot.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(o, ShotTask) and self._casting.has_asset(o):
                self._casting.remove_asset(o)
        self._casting.touch()


class AddCastingToCasting(flow.ConnectAction):
    _casting = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects if isinstance(o, LayerCasting)]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add all assets from %s to %s' % (', '.join(labels), self._casting.shot.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(object, LayerCasting):
                self._casting.add_casting(o)
        self._casting.touch()


class ClearCastingAction(flow.Action):

    ICON = 'delete'

    _casting = flow.Parent()

    def get_buttons(self):
        if self._casting.mapped_names():
            self.message.set('BEWARE: NO UNDO!!!')
            return ['Confirm']
        else:
            self.message.set('The LayerCasting is already empty...')
            return ['I know...']

    def run(self, button):
        if button != 'Confirm':
            return
        self._casting.clear()
        self._casting.touch()


class LayerChoices(flow.values.MultiChoiceValue):

    _casting_item = flow.Parent(2)
    clear_selection = flow.Child(ClearChoices)
    select_all = flow.Child(SelectAllChoices)
    filter = flow.Child(FilterChoices).ui(label='Filter...')
    _filter = flow.SessionParam('')

    def __init__(self, parent, name):
        super(LayerChoices, self).__init__(parent, name)
        self._choices = {}

    def clear(self):
        self.set([])
        self._choices = {}

    def choices(self, update=False):
        if not self._choices:
            self._choices.update(self._casting_item.shot_task.get().products(update=update))
        filter = self._filter.get()
        return sorted(key for key in self._choices.keys() if filter in key)

    def set(self, value):
        if self.STRICT_CHOICES:
            if not isinstance(value, list):
                value = [value]
            if not self._choices:
                self._choices.update(self._casting_item.shot_task.get().products())
            for v in value:
                if v not in self._choices:
                    raise ValueError(
                        'Invalid value %r. Should be one of %r' % (v, self._choices))
        super(flow.values.ChoiceValue, self).set(value)

    def get_inputs(self):
        if not self._choices:
            self.choices(update=True)
        return [self._choices[key] for key in self.get()]


class CastingLayerChoices(flow.values.MultiChoiceValue):

    _casting = flow.Parent(2)
    clear_selection = flow.Child(ClearChoices)
    select_all = flow.Child(SelectAllChoices)
    filter = flow.Child(FilterChoices).ui(label='Filter...')
    _filter = flow.SessionParam('')

    def __init__(self, parent, name):
        super(CastingLayerChoices, self).__init__(parent, name)
        self._choices = {}

    def clear(self):
        self.set([])
        self._choices = {}

    def choices(self, update=False):
        names = self._casting.mapped_names()
        if not self._choices and len(names):
            for name in names:
                self._choices.update(self._casting.get_mapped(name).shot_task.get().products(update))
        filter = self._filter.get()
        return sorted(key for key in self._choices.keys() if filter in key)

    def set(self, value):
        if self.STRICT_CHOICES:
            names = self._casting.mapped_names()
            if not isinstance(value, list):
                value = [value]
            if not self._choices:
                self._choices.update(self._casting.get_mapped(names[0]).shot_task.get().products())
            for v in value:
                if v not in self._choices:
                    raise ValueError(
                        'Invalid value %r. Should be one of %r' % (v, self._choices))
        super(flow.values.ChoiceValue, self).set(value)

    def get_inputs(self):
        if not self._choices:
            self.choices(update=True)
        return [self._choices[key] for key in self.get()]


class SetLayersAction(flow.Action):

    _casting = flow.Parent(2)
    _casting_item = flow.Parent()

    layers = flow.Param([], LayerChoices)

    CANCEL, OK = 'Cancel', 'Ok'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if not self.layers.get_inputs():
            self.message.set("<font color='#F05656'>Cannot find layers !</font>")
            return [self.CANCEL]
        self.layers.set(self._casting_item.layers.get())
        self.message.set("Select casted layers:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._casting_item.set_layers(self.layers.get())
        self._casting_item.touch()

        self._casting.touch()


class DisableItem(flow.Action):

    _casting = flow.Parent(2)
    _casting_item = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._casting_item.disabled.set(True)
        self._casting_item.touch()

        self._casting.touch()


class EnableItem(flow.Action):

    _casting = flow.Parent(2)
    _casting_item = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._casting_item.disabled.set(False)
        self._casting_item.touch()

        self._casting.touch()


class LayerCastingItem(SmksObject):

    _casting = flow.Parent()

    shot_task = flow.Connection(ShotTask)

    sequence_name = flow.Param().ui(editable=False)
    shot_name = flow.Param().ui(editable=False)
    department = flow.Param().ui(editable=False)
    layers = flow.OrderedStringSetParam().ui(editable=False)

    disabled = flow.Param(False).ui(editor='bool')

    set_layers_action = flow.Child(SetLayersAction).ui(label="Set Layers")
    disable = flow.Child(DisableItem).ui(hidden=True)
    enable = flow.Child(EnableItem).ui(hidden=True)

    def __init__(self, parent, name):
        super(LayerCastingItem, self).__init__(parent, name)

    def set_shot_task(self, shot_task):
        self.shot_task.set(shot_task)
        self.sequence_name.set(shot_task.shot.sequence.name())
        self.shot_name.set(shot_task.shot.name())
        self.department.set(shot_task.name().title())
        
    def add_layer(self, layer_name):
        self.layers.add(layer_name, 0)

    def add_layers(self, layers_names):
        for layer_name in layers_names:
            self.layers.add(layer_name, 0)

    def set_layers(self, layers_names):
        self.layers.revert_to_default()
        for layer_name in layers_names:
            self.layers.add(layer_name, 0)


class CastingSetLayers(flow.Action):
    _casting = flow.Parent()

    layers = flow.Param([], CastingLayerChoices)

    CANCEL, OK = 'Cancel', 'Set'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        for item in self._casting.mapped_items():
            for layer in self.layers.get():
                products = item.shot_task.get().products_names()
                if layer in products:
                    item.add_layer(layer)
            item.touch()


class LayerCasting(flow.Map):
    ICON = 'casting'

    _cut = flow.Parent()

    _next_id = flow.IntParam(1)

    _add_lighting = flow.Child(AddShotLightingToCasting)
    _add_comp = flow.Child(AddShotCompToCasting)
    _add_anim = flow.Child(AddShotAnimToCasting)
    _add_all = flow.Child(AddShotAllToCasting)
    _remove_asset = flow.Child(RemoveShotTaskFromCasting)
    _add_casting = flow.Child(AddCastingToCasting)

    set_layers = flow.Child(CastingSetLayers)

    remove_assets_action = flow.Child(RemoveShotTasksAction).ui(hidden=True, label='Remove many assets')
    clear_casting = flow.Child(ClearCastingAction).ui(hidden=True)
    force_usable = flow.Param(False).ui(editor='bool')

    @classmethod
    def mapped_type(cls):
        return LayerCastingItem

    def __init__(self, *args, **kwargs):
        super(LayerCasting, self).__init__(*args, **kwargs)

    def columns(self):
        return ['Sequence', 'Shot', 'Dpt', 'Layers', 'Enabled']

    def remove_assets(self, names):
        for name in names:
            self.remove(name)
        self.touch()

    def _fill_row_cells(self, row, item):
        if not item.shot_task.get():
            row['Shot'] = 'INVALID'
            return
        row['Sequence'] = item.sequence_name.get()
        row['Shot'] = item.shot_name.get()
        row['Dpt'] = item.department.get()
        row['Layers'] = ', '.join(item.layers.get())
        row['Enabled'] = ''

    def _fill_row_style(self, style, item, row):
        style['Enabled_icon'] = ('icons.gui', 'checked-white') if not item.disabled.get() else None

    def get_id(self, shot_task):
        return "%s_%s_%s" % (shot_task.shot.sequence.name(), shot_task.shot.name(), shot_task.name())

    def add(self, shot_task, cast_id=None):
        if cast_id is None:
            cast_id = self.get_id(shot_task)

        if not self.has_mapped_name(cast_id):
            casting_item = super(LayerCasting, self).add(cast_id)
        else:
            casting_item = self.get_mapped(cast_id)
        casting_item.set_shot_task(shot_task)
        return casting_item

    def get_inputs(self):
        inputs = []
        for item in self.mapped_items():
            if item.disabled.get():
                continue
            products = item.shot_task.get().products(update=True)
            inputs += [products[layer] for layer in item.layers.get()]
        return inputs

    
class Cut(SmksObject, FolderMixin):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/edith"
    edit = flow.Parent(2).ui(hidden=True)

    # explore = flow.Child(ExploreFolderMixinEditAction)
    layer_casting = flow.Child(LayerCasting)
    comp = flow.Child(CutComp)
    render = flow.Child(FolderBrowser)
    source_files = flow.Child(FolderBrowser)
    sound_files = flow.Child(FolderBrowser)
    
    def _get_path_folder_object(self):
        return self.edit

    def on_validate(self, rvs_file):
        pass

    def _sync_with_disk(self, logger, recursive=False):
        logger('  Not Disk Sync for Cuts...')

    def get_settings(self):
        return self.edit.settings

    def get_duration(self):
        return 100
    
    def get_inputs(self):
        return self.layer_casting.get_inputs()
            


class CreateCutAction(flow.Action):

    _edit = flow.Parent()

    cut_name = flow.Param('Delivery')

    def get_buttons(self):
        self.message.set('Enter Cut name and click "Create".\n(NB: it usually is "Delivery")')
        return ['Create']

    def needs_dialog(self):
        return True

    def run(self, button):
        cut_name = str(self.cut_name.get()) # cannot use unicode in **kwargs :/
        self._edit.add(cut_name)
        self._edit.touch()
        self.message.set('Cut %s/%s created.' % (self._edit.name(), cut_name,))
        return self.get_result()


class Cuts(flow.Map, FolderMixin):

    edit = flow.Parent()
    
    explore = flow.Child(ExploreFolderMixinEditAction)
    create_cut = flow.Child(CreateCutAction)

    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Cut

    def _sync_with_disk(self, logger, recursive=False):
        import os

        path = self.edit.path() # !!! BEWARE: not using self.path() here...
        folders = [
            name for name in
            os.listdir(path)
            if (
                '.' not in name
                and '-' not in name
                and os.path.isdir(path+'/'+name)
            )
        ]
        for name in folders:
            if name not in self.mapped_names():
                logger('Adding Cut', self.oid(), name)
                self.create_cut.cut_name.set(name)
                self.create_cut.run(None)
            else:
                logger(' skipping creation of', name, '(already exists)')
            if recursive:
                cut = self.get_mapped(name)
                cut._sync_with_disk(logger, recursive)

        logger('Done syncing', self.oid(), '(recursive=%r)'%(recursive,))


class ExportDeliveryAction(flow.Action):

    _edit = flow.Parent()

    export_folder = flow.Param("")
    export_name = flow.Param("")

    CANCEL, OK = "Hmmm finally, Don't do that", "Time to Export !"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        import os
        from datetime import datetime

        self.export_folder.set(datetime.now().strftime("Export_%y_%m_%d__%H_%M"))

        if not self.export_name.get():
            frame_rate = self._edit.settings.image.frame_rate.get()
            render_folder = self._edit.render_folder.get_valid_filename()
            try:
                seconds = len([filename for filename in os.listdir(render_folder)
                               if not filename.startswith('.') and not filename.endswith('.db')]) / int(frame_rate)
            except OSError:
                seconds = 0
            mins, seconds = int(seconds / 60), seconds % 60
            self.export_name.set("%s_Master[%sx%s_%02dmin%02ds].mov" % (
                                     self._edit.name(),
                                     self._edit.settings.image.width.get(),
                                     self._edit.settings.image.height.get(),
                                     mins, seconds
                                 ))
        self.message.set("Make a delivery package from:")
        return [self.CANCEL, self.OK]

    def run(self, button):
        import os

        if button == self.CANCEL:
            return

        folder = os.path.join(self._edit.export_folder.path.get(), self.export_folder.get())
        export_path = os.path.join(folder, self.export_name.get())
        frame_rate = self._edit.settings.image.frame_rate.get()

        ConvertVideo.convert_sequences(self._edit.render_folder.get_valid_filename(), frame_rate, export_path,
                                       output_format=self.output_format.get_format(),
                                       output_codec=self.output_codec.get_codec(),
                                       sound_file=self._edit.sound_file.get())
        self._edit.export_folder.touch()


class CutChoice(flow.values.ChoiceValue):
    _edit = flow.Parent(2)

    def choices(self):
        return self._edit.cuts.mapped_names()

    def get_cut(self):
        return self._edit.cuts.get_mapped(self.get())


class OpenLastRender(flow.Action):

    ICON = 'shot'

    cut = flow.Param('Delivery', CutChoice)

    CANCEL, OK = 'Cancel', 'Open'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Choose the cut whose you want to open last render")
        return [self.CANCEL, self.OK]

    def find_last(self):
        from smks_studio.flow.organ.file import file_modification_date
        last_date = 0
        last = ''
        for root, folder, files in os.walk(self.cut.get_cut().render.path.get()):
            for file in files:
                base, ext = os.path.splitext(file)
                if ext not in ('.mp4', '.mov', '.avi', '.png', '.raw'):
                    continue
                file_path = os.path.join(root, file)
                modification_date = file_modification_date(file_path)
                if modification_date > last_date:
                    last = file_path
                    last_date = modification_date
        return last

    def run(self, button):
        if button == self.CANCEL:
            return
        last = self.find_last()
        if last:
            os.startfile(last)
        else:
            raise RuntimeError("Cannot find any render to open :/")


class OpenLastRenderWith(OpenLastRender):

    player = flow.Param(VideoPlayerChoice.get_default(), VideoPlayerChoice)

    def run(self, button):
        import subprocess
        if button == self.CANCEL:
            return
        last = self.find_last()
        if last:
            subprocess.Popen([self.player.get_player(), last])
        else:
            raise RuntimeError("Cannot find any render to open :/")


class Edit(SmksObject, FolderMixin):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/edith"
    ICON = 'supa_prod'

    open_last = flow.Child(OpenLastRender)
    open_last_with = flow.Child(OpenLastRenderWith)
    edith = flow.Parent(2)
    cuts = flow.Child(Cuts)
    settings = flow.Child(Settings)

#    def _get_path_folder_object(self):
#        return self.edith

    def _sync_with_disk(self, logger, recursive=False):
        self.cuts._sync_with_disk(logger, recursive)


class CreateEditAction(flow.Action):

    _edits = flow.Parent()

    edit_name = flow.Param('Edith01')

    def get_buttons(self):
        self.message.set('Enter Edit name and click "Create".\n(NB: it usually is the same name as a Film)')
        return ['Create']

    def needs_dialog(self):
        return True
        
    def run(self, button):
        edit_name = str(self.edit_name.get()) # cannot use unicode in **kwargs :/
        self._edits.add(edit_name)
        self._edits.touch()
        self.message.set('Edit %r created.' % (edit_name,))
        return self.get_result()


class Edith(SmksMap, FolderMixin):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/edith"
    ICON = 'supa_prod'
    
    project = flow.Parent()

    create_edit = flow.Child(CreateEditAction)

    sync_with_disk = flow.Child(SyncWithDiskAction).ui(group='Admin')

    @classmethod
    def mapped_type(cls):
        return Edit
    
    def get_or_create_edit(self, edit_name):
        try:
            edit = self.get_mapped(edit_name)
        except flow.MissingChildError:
            edit = self.add(edit_name)
            self.touch()
        return edit

    def _sync_with_disk(self, logger, recursive=False):
        import os

        path = self.path()
        folders = [
            name for name in
            os.listdir(path)
            if (
                '.' not in name
                and '-' not in name
                and os.path.isdir(path+'/'+name)
            )
        ]
        for name in folders:
            if name not in self.mapped_names():
                logger('Adding Edit', name)
                edit = self.get_or_create_edit(name)
            else:
                logger(' skipping creation of', name, '(already exists)')
                edit = self.get_mapped(name)
            if recursive:
                edit._sync_with_disk(logger, recursive)

        logger('Done syncing', self.oid(), '(recursive=%r)'%(recursive,))

import os

import kabaret.flow as flow
from ..action.afterfx import AfterFXEdit
# smks_studio.flow.organ imports
from ..action.edit_action import ExploreEditAction
from ..file.browsing.browser import FolderBrowser
from ..file.path import FolderMixin
from ..file.reversion_file import ReversionFile, ReversionFolder

from ..utils.flow_utils import SyncWithDiskAction

from smks_studio.flow.organ.file.video import ConvertVideo, ConvertVideoFormat, ConvertVideoCodec
from .settings import Settings

class ExploreFolderMixinEditAction(ExploreEditAction):
    
    def _get_raw_path(self):
        return self._file.path()


class CutComp(ReversionFile):
    
    ICON = 'afterfx'
    
    cut = flow.Parent()

    edit = flow.Child(AfterFXEdit)
        
    def path_extension(self):
        return 'aep'
    
    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        
        
        cut_name = self.cut.name()
        edit_name = self.cut.edit.name()
        
        return '%s_%s-%s%s' % (edit_name, cut_name, self.name(), ext)

    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        dirname = os.path.dirname(dirname)
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

    def list_dependencies(self):
        import subprocess
        import tempfile
        import json
        import logging
        import codecs
        from smks_studio.flow.organ.organ_procs import afterfx

        dependencies = dict()

        js_script_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'list_dependencies.jsx')).replace('\\', '/')
        worker_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'afterfx_worker.jsx')).replace('\\', '/')
        exe_path = self.edit._get_executable('')

        output_path = tempfile.NamedTemporaryFile(delete=False).name
        error_path = tempfile.NamedTemporaryFile(delete=False).name

        paths = [self.path(), js_script_path, output_path.replace('\\', '/'), error_path.replace('\\', '/')]
        args = [exe_path, '-s',
                str("var args=[%s]; $.evalFile('%s');" % (', '.join(["'%s'" % p for p in paths]), worker_path))]
        logging.getLogger('kabaret.smks_studio').info("Exec %s" % ' '.join(args))
        return_code = subprocess.call(args)

        if return_code > 1:
            error_chars = []
            with codecs.open(error_path, encoding='latin-1') as fp:
                while 1:
                    try:
                        char = fp.read(4).encode('utf-8')
                    except UnicodeError:
                        char = '?'
                    if not char:
                        break
                    error_chars.append(char)
                if error_chars:
                    raise RuntimeError("Error while running %s: %s\nAfter Return Code: %d" % (js_script_path, ''.join(error_chars), return_code))

        with codecs.open(output_path, encoding='latin-1') as fp:
            result = json.load(fp)

        for key, value in result.items():
            dependencies[value] = [0]

        return dependencies

    def replace_paths_in_file(self, replacements):
        import subprocess
        import tempfile
        import json
        import logging
        import codecs
        import os
        from smks_studio.flow.organ.organ_procs import afterfx

        js_script_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'replace_dependencies.jsx'))
        exe_path = self.edit._get_executable('')

        output_path = tempfile.NamedTemporaryFile(delete=False).name
        error_path = tempfile.NamedTemporaryFile(delete=False).name

        args = [self.filename.get().replace('\\', '/'), json.dumps(list(replacements[0])), output_path.replace('\\', '/'),
                error_path.replace('\\', '/')]
        args = [exe_path, '-s',
                str("var args=[%s]; $.evalFile('%s');" % (', '.join(["'%s'" % arg for arg in args]), js_script_path.replace('\\', '/')))]
        logging.getLogger('kabaret.smks_studio').info("Exec %s" % ' '.join(args))
        return_code = subprocess.call(args)

        if return_code > 1:
            error_chars = []
            with codecs.open(error_path, encoding='latin-1') as fp:
                while 1:
                    try:
                        char = fp.read(4).encode('utf-8')
                    except UnicodeError:
                        char = '?'
                    if not char:
                        break
                    error_chars.append(char)
                if error_chars:
                    raise RuntimeError("Error while running %s: %s\nAfter Return Code: %d" % (js_script_path, ''.join(error_chars), return_code))
        yield 0, replacements[0]


    
class Cut(flow.Object, FolderMixin):
    
    edit = flow.Parent(2)
    
    explore = flow.Child(ExploreFolderMixinEditAction)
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


class Edit(flow.Object, FolderMixin):
    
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

class Edith(flow.Map, FolderMixin):
    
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

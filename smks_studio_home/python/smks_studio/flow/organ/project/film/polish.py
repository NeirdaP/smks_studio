# lib imports

import os

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ...file.browsing.browser import Browser
from ...file.reversion_file import ReversionFile, ReversionFolder

from .shot_task import ShotTask
from ...event_log import EventLog

from ...action.afterfx import AfterFXEdit


class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    create_new_render_version = flow.Param(True).ui(editor='bool')

class PolishRenderedSequences(Browser):
    
    polish = flow.Parent()
    
    def get_root_path(self):
        return self.polish.render.get_version_path(version='VALID')


class ShowPathAction(flow.Action):
    
    _folder = flow.Parent()
    
    def get_folder_path(self):
        work_path = self._folder.polish.create_new_render_version.get_output_sequence()
        try:
            os.makedirs(os.path.dirname(work_path))
        except OSError:
            pass
        sys_path = work_path.replace('\\WORK\\', '\\SYSTEM\\RVS\\REPO\\')
        return sys_path.rsplit('.', 2)[0]+'.####.png'
    
    def get_buttons(self):
        path = self.get_folder_path()
        self.message.set(path)
        return ['Ok']
        
    def run(self, button):
        pass


class PolishRenderFolder(ReversionFolder):
    
    polish = flow.Parent()
    
    show_path = flow.Child(ShowPathAction)
    
    def path_dirname(self):
        return os.path.join(super(PolishRenderFolder, self).path_dirname(), 'render')
    
    def path_basename(self):
        shot = self.polish.shot
        seq = shot.sequence
        film = seq.film
        
        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name+'_'+seq_name+'_'+shot_name+'-Polish-Render'


class RenderVersion(flow.values.ChoiceValue):

    DEFAULT = '<New Version>'

    _create_action = flow.Parent()

    def choices(self):
        print('--------- FETCH VERSION LIST ----------', self.oid())
        script = self._create_action._polish.script
        versions = script.get_incremental_versions()
        next = script.get_next_version(versions) +' (Will be created)'
        return [next]+versions

    def set_new_version(self):
        self.set(self.choices()[0])

    def get(self):
        v = super(RenderVersion, self).get()
        choices = self.choices()
        if v not in choices:
            v = choices[0]
        return v
    
    def set(self, value):
        choices = self.choices()
        if value not in choices:
            value = choices[0]
        super(RenderVersion, self).set(value)

    def resolve_version(self):
        value = self.get()
        if value == self.DEFAULT:
            value = self.choices()[0]

        if '(' in value:
            return value.split('(',1)[0].strip()

        return value


class CreateNewRenderVersionAction(flow.Action):
    
    SHOW_IN_PARENT_INLINE = False

    _polish = flow.Parent()
    
    version_to_create = flow.Param(RenderVersion.DEFAULT, RenderVersion)
    
    def get_script_path_no_version(self):
        return self._polish.script.filename.get()
    
    def get_output_sequence(self):
        folder = self._polish.render
        first_frame = self._polish.shot.montage.first.get()
        return os.path.join(
            folder.dirname.get(), 
            '%s.%04i.png' % (folder.path_basename(), first_frame)
        )
            
    def run(self, button):
        import smks_studio.flow.organ.organ_procs.utils as utils
        
        import sys
        messager = lambda *x: sys.stderr.write('%s\n' % (' '.join([ str(i) for i in x ]),))
        
        if button == '_force_new_version_':
            self.version_to_create.set_new_version()

        version = self.version_to_create.resolve_version()
        
        script_path = self.get_script_path_no_version()
        utils.set_version_on_version(script_path, to_set=version, on_version='VALID', messager=messager)

        output_sequence = self.get_output_sequence()
        print(output_sequence)
        parent = os.path.dirname(output_sequence)
        dir, base = os.path.split(parent)
        try:
            _version, base = base.split('=')
        except ValueError:
            base = base
        rvs_output = os.path.join(dir, base)
        print('----PREPARING RENDER FOLDER--->', version)
        path = utils.ensure_folder_version_exists(rvs_output, version, messager)
        first_frame = os.path.join(path, os.path.basename(output_sequence))
        with open(first_frame, 'w') as fh:
            fh.write('#\n# Template file name done by Kabaret\n#\n\n')
        self._polish.render.touch()
        self._polish.render.history.touch()
        
    def run_after_script_validation(self):
        self.run('_force_new_version_')


class PolishTaskScript(ReversionFile):

    ICON = 'afterfx'

    polish = flow.Parent()
    edit = flow.Child(AfterFXEdit)

    def path_extension(self):
        return '.aep'
    
    def path_basename(self):
        ext = self.path_extension()
        
        shot = self.polish.shot
        seq = shot.sequence
        film = seq.film
        
        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()
        
        return film_name+'_'+seq_name+'_'+shot_name+'-Polish'+ext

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

        js_script_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'list_dependencies.jsx'))
        exe_path = self.edit._get_executable('')

        output_path = tempfile.NamedTemporaryFile(delete=False).name
        error_path = tempfile.NamedTemporaryFile(delete=False).name

        paths = [self.path().replace('\\', '/'), output_path.replace('\\', '/'), error_path.replace('\\', '/')]
        args = [exe_path, '-s',
                str("var args=[%s]; $.evalFile('%s');" % (', '.join(["'%s'" % p for p in paths]), js_script_path.replace('\\', '/')))]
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



class OpenAEScriptAction(flow.Action):

    ICON = "afterfx"
    SHOW_IN_PARENT_INLINE = True

    _polish_parent = flow.Parent()

    def needs_dialog(self):
        return self._polish_parent.script.edit.needs_dialog()

    def get_buttons(self):
        buttons = self._polish_parent.script.edit.get_buttons()
        self.message.set(self._polish_parent.script.edit.message.get())
        return buttons

    def run(self, button):
        return self._polish_parent.script.edit.run(button)


class Polish(ShotTask):

    open_polish = flow.Child(OpenAEScriptAction).ui(default="True")

    script = flow.Child(PolishTaskScript)
    on_validate_options = flow.Child(OnValidateParams)

    create_new_render_version = flow.Child(CreateNewRenderVersionAction)
    render = flow.Child(PolishRenderFolder).ui(label='Render Folder')
    images = flow.Child(PolishRenderedSequences)

    log = flow.Child(EventLog).ui(hidden=True)

    def on_validate(self, rvs_file):
        if rvs_file == self.script:
            if self.on_validate_options.create_new_render_version.get():
                self.log.add_entry('Validate Polish Script', 'Creating New Render Version')
            else:
                self.log.add_entry('Validate Polish Script', 'New Render Version not requested in on_validate_options, nothing to do...')
                return
            self.create_new_render_version.run_after_script_validation()

    def summary(self):
        return self.script.summary()
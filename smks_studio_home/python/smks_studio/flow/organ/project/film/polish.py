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
        next = script.get_next_version(versions) + ' (Will be created)'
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

    CANCEL, OK, NEW_VERSION = 'Cancel', 'Ok', '_new_version_'
    
    def get_script_path_no_version(self):
        return self._polish.script.filename.get()
            
    def run(self, button):
        if button == self.NEW_VERSION:
            self.version_to_create.set_new_version()

        version = self.version_to_create.resolve_version()
        
        output_folder = self._polish.create_new_render_folder(version)
        self._polish.script.create_render(output_folder)

        self._polish.render.touch()
        self._polish.render.history.touch()


class PolishInputChoices(flow.values.MultiChoiceValue):

    _shot = flow.Parent(4)

    def __init__(self, parent, name):
        super(PolishInputChoices, self).__init__(parent, name)
        self._choices = {}

    def clear(self):
        self.set([])
        self._choices = {}

    def choices(self):
        if not self._choices:
            for layer in self._shot.lighting.layers.mapped_items():
                for name, product in layer.products().items():
                    self._choices[name] = (name, product, product.endswith('.exr') or product.endswith('.png') or product.endswith('.jpg'))
            for layer in self._shot.comp.layers.mapped_items():
                for name, product in layer.products().items():
                    self._choices[name] = (name, product, product.endswith('.exr') or product.endswith('.png') or product.endswith('.jpg'))
        return sorted(self._choices.keys())

    def get_inputs(self):
        print self._choices, self.get()
        return [self._choices[key] for key in self.get()]


class InitializePolishAction(flow.Action):

    _file = flow.Parent()
    _task = flow.Parent(2)
    inputs = flow.Param([], PolishInputChoices)

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.inputs.clear()
        return ['Initialize']

    def get_settings(self):
        image_settings = self._task.get_settings().image
        return dict(
            duration=self._task.get_duration(),
            width=image_settings.width.get(),
            height=image_settings.height.get(),
            frame_rate=image_settings.frame_rate.get(),
            pixel_aspect_ratio=image_settings.pixel_aspect_ratio.get(),
        )

    def run(self, button):
        self._file.do_init(self.get_settings(), self.inputs.get_inputs())


class PolishTaskScript(ReversionFile):

    ICON = 'afterfx'

    _shot = flow.Parent(2)
    polish = flow.Parent()
    edit = flow.Child(AfterFXEdit)
    initialize = flow.Child(InitializePolishAction)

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

    def main_comp_name(self):
        name = self.path_basename().replace(self.path_extension(), '')
        return name + '-Render'

    def local_dependencies_path(self):
        dirname = os.path.dirname(self.local_file.get())
        dirname = os.path.dirname(dirname)
        return os.path.join(os.path.dirname(dirname), "__dependencies__")

    def _handle_error(self, error_path, return_code):
        import logging
        import codecs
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
            logging.getLogger('kabaret.smks_studio').error(''.join(error_chars))
            if return_code > 1:
                raise RuntimeError("\tJS ERROR\n%s\n\n\tJS Return Code\n%d" % (''.join(error_chars), return_code))

    def call_afterfx_worker(self, js_script_path, *args):
        import subprocess
        import tempfile
        import json
        import logging
        import codecs
        from smks_studio.flow.organ.organ_procs import afterfx

        worker_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'afterfx_worker.jsx')).replace('\\', '/')
        exe_path = self.edit._get_executable('')

        output_path = tempfile.NamedTemporaryFile(delete=False).name.replace('\\', '/')
        error_path = tempfile.NamedTemporaryFile(delete=False).name.replace('\\', '/')

        js_script_path = js_script_path.replace('\\', '/')
        paths = [self.path().replace('\\', '/'), js_script_path, output_path, error_path] + list(args)
        args = [exe_path, '-s',
                str("var args=[%s]; $.evalFile('%s');" % (', '.join(["'%s'" % p for p in paths]), worker_path))]
        logging.getLogger('kabaret.smks_studio').info("Exec %s" % ' '.join(args))
        return_code = subprocess.call(args)

        try:
            self._handle_error(error_path, return_code)
        except RuntimeError as e:
            raise RuntimeError("Error while running %s: %s\n" % (js_script_path, e.message))

        with codecs.open(output_path, encoding='latin-1') as fp:
            output = fp.read()
        if output:
            return json.loads(output)
        else:
            return None

    def list_dependencies(self):
        from smks_studio.flow.organ.organ_procs import afterfx

        dependencies = dict()
        js_script_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'list_dependencies.jsx')).replace('\\', '/')

        result = self.call_afterfx_worker(js_script_path)

        for key, value in result.items():
            dependencies[value] = [0]

        return dependencies

    def replace_paths_in_file(self, replacements):
        import json
        import re
        from smks_studio.flow.organ.organ_procs import afterfx

        js_script_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'replace_dependencies.jsx')).replace('\\', '/')
        replacements_parameter = []
        frame_finder = re.compile(r'\d{3}\.')
        for repl in replacements[0]:
            is_seq = os.path.splitext(repl[1])[-1] in ['.exr', '.png', '.jpg'] and (frame_finder.search(repl[1]) is not None)
            replacements_parameter.append((repl[0], repl[1], is_seq))

        self.call_afterfx_worker(js_script_path, json.dumps(replacements_parameter))
        yield 0, replacements[0]

    def do_init(self, settings, inputs):
        """
        :param settings: dict of comp settings ('width', 'height', 'duration', 'frame_rate')
        :param inputs:
        :return:
        """
        import json
        from smks_studio.flow.organ.organ_procs import afterfx

        self.do_add_to_reversion()

        js_script_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'initialize.jsx'))
        self.call_afterfx_worker(js_script_path, self.main_comp_name(), json.dumps(settings), json.dumps(inputs))
        self.edit.run('')

    def create_render(self, output_folder):
        from smks_studio.flow.organ.organ_procs import afterfx

        js_script_path = str(os.path.join(os.path.dirname(afterfx.__file__), 'create_render.jsx'))
        self.call_afterfx_worker(js_script_path, self.main_comp_name(), output_folder.replace('\\', '/'))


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
            self.create_new_render_folder()

    def get_output_sequence(self):
        folder = self.render
        first_frame = self.shot.montage.first.get()
        return os.path.join(
            folder.dirname.get(),
            '%s.%04i.png' % (folder.path_basename(), first_frame)
        )

    def create_new_render_folder(self, version=None):
        import logging

        import smks_studio.flow.organ.organ_procs.utils as utils

        if not version:
            versions = self.script.get_incremental_versions()
            version = self.script.get_next_version(versions)

        logger = logging.getLogger('kabaret.smks_studio.polish')
        utils.set_version_on_version(self.script.path(), to_set=version, on_version='VALID', messager=logger.info)

        output_sequence = self.get_output_sequence()
        parent = os.path.dirname(output_sequence)
        dir, base = os.path.split(parent)
        try:
            _version, base = base.split('=')
        except ValueError:
            base = base
        rvs_output = os.path.join(dir, base)
        path = utils.ensure_folder_version_exists(rvs_output, version, logger.info)
        first_frame = os.path.join(path, os.path.basename(output_sequence))
        with open(first_frame, 'w') as fh:
            fh.write('#\n# Template file name done by Kabaret\n#\n\n')
        return path

    def summary(self):
        return self.script.summary()

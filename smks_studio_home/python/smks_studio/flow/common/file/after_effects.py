# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os
import logging

import kabaret.flow as flow

from .file import PushAction, PullAction, File

from smks_studio.flow.common.action.after_effects import AfterEffectsEdit


class InitializeScriptAction(flow.Action):
    ICON = 'init-file'
    _file = flow.Parent()
    _task = flow.Parent(2)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Initialize']

    def get_settings(self):
        image_settings = self._task.get_settings().image
        color_space = ''
        if image_settings.color_space.active.get():
            color_space = image_settings.color_space.rendering_space.get().split('-', 1)[-1].strip()
        return dict(
            duration=self._task.get_duration(),
            width=image_settings.width.get(),
            height=image_settings.height.get(),
            frame_rate=image_settings.frame_rate.get(),
            color_space=color_space,
            use_beep=False
        )

    def run(self, button):
        self._file.do_init(self.get_settings(), [])


class AfterEffectsScript(File):
    ICON = 'after_effects'

    task = flow.Parent()

    with flow.group('Local Mode'):
        pull_action = flow.Child(PullAction).ui(label="Pull to Local")
        push_action = flow.Child(PushAction).ui(label="Push to Server")

    initialize = flow.Child(InitializeScriptAction).ui(hidden=True)
    edit = flow.Child(AfterEffectsEdit).ui(hidden=True)

    SEQ_MATCHER = None

    def get_edit_action(self):
        return self.edit

    def path_extension(self):
        return 'aep'

    def main_comp_name(self):
        name = self.path_basename().replace(self.path_extension(), '')
        return name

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
                    char = fp.read(4)
                except UnicodeError:
                    char = '?'
                if not char:
                    break
                error_chars.append(char)
        if error_chars:
            try:
                logging.getLogger('kabaret.smks_studio').error(''.join(error_chars))
            except UnicodeError:
                print(''.join(error_chars))
            if return_code > 1:
                raise RuntimeError("\tJS ERROR\n%s\n\n\tJS Return Code\n%d" % (''.join(error_chars), return_code))

    def call_after_effects_worker(self, js_script_path, *args):
        return self.call_after_effects_worker_with_timeout(js_script_path, -1, *args)

    def call_after_effects_worker_with_timeout(self, js_script_path, timeout, *args):
        import subprocess
        import tempfile
        import json
        import shutil
        import logging
        import codecs
        from smks_studio.flow.organ.organ_procs import after_effects
        from smks_studio.utils.process import watch_process

        worker_path =  os.path.abspath(str(os.path.join(os.path.dirname(after_effects.__file__), 'after_effects_worker.jsx')))
        exe_path = self.edit._get_executable('')

        output_path = tempfile.NamedTemporaryFile(prefix='KabaretAfterLog', suffix='.log', delete=False).name.replace('\\', '/')
        error_path = tempfile.NamedTemporaryFile(prefix='KabaretAfterLog', suffix='.log', delete=False).name.replace('\\', '/')
        result_path = tempfile.NamedTemporaryFile(prefix='KabaretAfterResult', suffix='.aep', delete=False).name.replace('\\', '/')

        js_script_path = js_script_path.replace('\\', '/')
        paths = [result_path, js_script_path, output_path, error_path]
        paths = [os.path.abspath(path).replace('\\', '/') for path in paths]
        args = paths + list(args)
        args = ', '.join(["'%s'" % a for a in args])
        args = [exe_path, '-m', '-s', str("var args=[%s]; $.evalFile('%s');" % (args, worker_path.replace('\\', '/')))]
        logging.getLogger('kabaret.smks_studio').debug("Exec %s" % ' '.join(args))

        env = self.edit.get_environment_dict('')

        try:
            return_code = watch_process(subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                         stdin=subprocess.PIPE, env=env),
                                        timeout=timeout)
        except:
            return_code = -1

        shutil.copyfile(result_path, self.path())

        try:
            self._handle_error(error_path, return_code)
        except RuntimeError as e:
            raise RuntimeError("Error while running %s: %s\n" % (js_script_path, str(e)))

        with codecs.open(output_path, encoding='latin-1') as fp:
            output = fp.read()
        if output:
            return json.loads(str(output))
        else:
            return None

    def list_dependencies(self):
        from smks_studio.flow.organ.organ_procs import after_effects

        dependencies = dict()
        js_script_path = str(os.path.join(os.path.dirname(after_effects.__file__), 'list_dependencies.jsx')).replace('\\',
                                                                                                               '/')

        result = self.call_after_effects_worker(js_script_path)

        for key, value in result.items():
            dependencies[value] = [0]

        return dependencies

    def replace_paths_in_file(self, replacements, progress_visitor=None):
        import json
        from smks_studio.flow.common.file import find_frame_range
        from smks_studio.flow.organ.organ_procs import after_effects

        MAX = 25

        js_script_path = str(os.path.join(os.path.dirname(after_effects.__file__), 'replace_dependencies.jsx')).replace('\\',
                                                                                                                  '/')
        replacements_parameter = []

        for repl in replacements[0]:
            base, file, first, last = find_frame_range(repl[1])
            replacements_parameter.append((repl[0], repl[1], first, last))

        i = 0
        end = len(replacements_parameter)
        errors = []
        while replacements_parameter[i:i+MAX]:
            try:
                self.call_after_effects_worker_with_timeout(js_script_path, 2*MAX, json.dumps(replacements_parameter[i:i+MAX]))
            except Exception as e:
                errors.append(e)
            if progress_visitor:
                progress_visitor((100*i)/end, "Processing %s:%r" % (js_script_path, replacements_parameter[i]))
            i = i + MAX
        if errors:
            logging.getLogger('kabaret.smks_studio').error("Errors happened during path update:\n - %s" %
                                                           "\n - ".join((str(e) for e in errors)))

    def do_init(self, settings, inputs):
        """
        :param settings: dict of comp settings ('width', 'height', 'duration', 'frame_rate', 'use_beep')
        :param inputs: list of tuple (name, path, start, end, position)
        :return:
        """
        import json
        from smks_studio.flow.organ.organ_procs import after_effects

        try:
            os.makedirs(self.path_dirname())
        except OSError:
            pass
        with open(self.path(), 'w'):
            pass

        js_script_path = str(os.path.join(os.path.dirname(after_effects.__file__), 'initialize.jsx'))
        timeout = 30+sum(10 if '.exr' in input[0] else 30 for input in inputs)
        self.call_after_effects_worker_with_timeout(js_script_path, timeout,
                                              self.main_comp_name(), json.dumps(settings), json.dumps(inputs))
        self.add_to_versioning()
        self.edit.run('')

    def add_inputs(self, inputs):
        """
        :param inputs: list of tuple (name, path, start, end)
        :return:
        """
        import json
        from smks_studio.flow.organ.organ_procs import after_effects

        self.add_to_versioning()

        js_script_path = str(os.path.join(os.path.dirname(after_effects.__file__), 'import_files.jsx'))
        self.call_after_effects_worker(js_script_path, self.main_comp_name(), json.dumps(inputs))
        self.edit.run('')

    def create_render(self, output_folder):
        from smks_studio.flow.organ.organ_procs import after_effects

        js_script_path = str(os.path.join(os.path.dirname(after_effects.__file__), 'create_render.jsx'))
        self.call_after_effects_worker(js_script_path, self.main_comp_name(), output_folder.replace('\\', '/'))

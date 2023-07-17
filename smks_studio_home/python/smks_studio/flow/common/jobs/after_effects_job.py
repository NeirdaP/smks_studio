# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import logging

from kabaret import flow

from .local_job import PythonLocalJob


class AfterEffectsJob(PythonLocalJob):
    """
    Python job which run After with a JS script. This process uses after_effects_worker.jsx
    which handle some stuff to make the Job work
    (streams out/err, javascript utils, project file management, ...)
    """

    _parent = flow.Parent(3)
    _task = flow.Parent(2)

    def get_environment_namespace(self):
        try:
            return "AfterEffects", self._task.get_environment_namespace()
        except AttributeError:
            return "AfterEffects"

    def get_after_effects_exe(self):
        from ..action.after_effects import AfterEffectsEdit
        env = self.root().project().get_environment(self.get_environment_namespace())

        if isinstance(env, list):
            env = env[0]

        try:
            return env.get_editor()
        except Exception:
            import traceback
            traceback.print_exc()
        return AfterEffectsEdit.get_default_executable('')
    
    def get_job_jsx_script(self):
        """
        Return the javascript file to execute, if the job has to handle a result
        from the script (e.g. the list of created items), the script should print
        in output the value as a json string, it will be loaded and handled by the
        job at the end. For debugging, please print in stderr.
        :return: the js script to execute for the job
        :rtype: str 
        """
        raise NotImplementedError()
    
    def get_script_args(self):
        """
        :return: arguments to send to the job script
        :rtype: list[str] 
        """
        raise NotImplementedError()

    def get_script_timeout(self):
        """
        :return: the delay of the script (in seconds), after this time, the job
        will be killed (it prevent AfterEffects to stay alive so long after the job has been finished)
        :rtype: float
        """
        return 120

    def handle_result(self, result):
        """
        callback called when the job ended
        :param result: outputs returned by AfterEffects
        """
        return

    def _handle_error(self, error_path, return_code):
        """
        :param error_path:
        :param return_code: After Effects always return 1 so do not handle it
        :return:
        """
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
            errors = ''.join(error_chars)
            if any(keyword in errors for keyword in ('ERROR', 'FATAL')):
                logging.getLogger('kabaret.smks_studio').error(errors)
                raise RuntimeError("\tJS ERROR\n%s\n\n\tJS Return Code\n%d" %
                                   (''.join(error_chars), return_code))
            else:
                logging.getLogger('kabaret.smks_studio').warning(errors)

    def run_job(self, worker):
        import subprocess
        import tempfile
        import json
        import codecs

        from smks_studio.flow.common.dcc_scripts import after_effects
        from smks_studio.utils.process import watch_process
        worker.set_log_filename(self.get_log_filename())

        worker_path = os.path.abspath(
            str(os.path.join(os.path.dirname(after_effects.__file__), 'after_effects_worker.jsx')))

        exe_path = self.get_after_effects_exe()
        env = self.get_environment_dict()
        
        output_path = tempfile.NamedTemporaryFile(prefix='KabaretAfterLog', suffix='.log',
                                                  delete=False).name.replace('\\', '/')
        error_path = tempfile.NamedTemporaryFile(prefix='KabaretAfterLog', suffix='.log',
                                                 delete=False).name.replace('\\', '/')
        
        js_script_path = self.get_job_jsx_script().replace('\\', '/')
        
        paths = [js_script_path, output_path, error_path]
        paths = [os.path.abspath(path).replace('\\', '/') for path in paths]
        
        args = paths + list(json.dumps(arg) if isinstance(arg, (dict, list))
                            else arg for arg in self.get_script_args())
        args = ', '.join(["'%s'" % a for a in args])
        args = [exe_path, '-m', '-s',
                str("var args=[%s]; $.evalFile('%s');" % (args, worker_path.replace('\\', '/')))]

        logging.getLogger('kabaret.smks_studio').debug("Exec %s" % ' '.join(args))

        try:
            return_code = watch_process(
                subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 stdin=subprocess.PIPE, env=env),
                timeout=self.get_script_timeout()
            )
        except Exception as e:
            print(e)
            return_code = -1

        try:
            self._handle_error(error_path, return_code)
        except RuntimeError as e:
            raise RuntimeError("Error while running %s: %s\n" % (js_script_path, str(e)))
        
        with codecs.open(output_path, encoding='latin-1') as fp:
            output = fp.read()

        if output:
            print(output)
            output = json.loads(str(output))
        self.handle_result(output)


"""
 .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""

import os
import subprocess


from .edit_action import EditAction


class ResolveEdit(EditAction):

    ICON = 'resolve'

    EDITOR_NAME = 'Resolve'

    @classmethod
    def get_default_executable(cls, button):
        from smks_studio.utils.file import find_program_folder

        exe = find_program_folder(r"Blackmagic Design\DaVinci Resolve\Resolve.exe")
        if not exe:
            raise Exception("Cannot find Resolve !")
        return exe

    def _get_edited_object(self):
        return None

    def allow_context(self, context):
        return True

    def _get_context_node(self, button):
        parent = self._mng.parent
        try:
            context_node = parent.get_resolve_context()
        except:
            import traceback
            context_node = parent
        return context_node

    def get_environment_dict(self, button, for_rendering=False):
        import smks_studio
        from smks_studio.utils.file import copy_folder, REPLACE_IF_EXISTS
        from smks_studio.flow.common.dcc_scripts.resolve.process import startup
        from smks_studio.flow.common.dcc_scripts.resolve import resolve_plugins
        from smks_studio.flow.common.dcc_scripts.resolve.paths import (
            find_resolve_executable, find_resolve_data_directory
        )

        env_dict = super(ResolveEdit, self).get_environment_dict(button, for_rendering)

        resolve_scripts_dir = find_resolve_data_directory(os.path.join("Fusion", "Scripts"), create=True)
        environ = os.environ.copy()

        PYTHONPATHS = environ.get('PYTHONPATH', '').split(';')
        PYTHONPATHS = [path for path in PYTHONPATHS if "Python" not in path] \
                      + [os.path.dirname(smks_studio.__file__)]
        environ['PYTHONPATH'] = ';'.join(PYTHONPATHS)

        script_installed = False
        for python36 in (
            os.path.join(environ["LOCALAPPDATA"], "Programs", "Python", "Python36"),
            os.path.join("C:\\", "Python36")
        ):
            try:
                python_exe = os.path.join(python36, "python")
                print(python_exe)
                subprocess.check_call([python_exe, "--version"])
            except (subprocess.CalledProcessError, FileNotFoundError) as e:
                print("loul", e)
            else:
                environ['PATH'] += ';' + python36

                startup_content = """fu:Execute([[!Py: import %(module)s\n%(module)s.main()\n]])"""\
                                  % {"module": startup.__name__}

                with open(os.path.join(resolve_scripts_dir,
                                       "resolve_startup.scriptlib"), 'w') as fs:
                    fs.write(startup_content)

                repo_plugins_dir = os.path.dirname(resolve_plugins.__file__)
                resolve_plugins_dir = os.path.join(resolve_scripts_dir, "Utility")

                copy_folder(repo_plugins_dir, resolve_plugins_dir, if_exists_behavior=REPLACE_IF_EXISTS,
                            skip_pattern="_*")
                script_installed = True
                break

        if not script_installed:
            self.logger.warning("Cannot find python36 which is expected "
                                "for having kabaret features in Resolve\n"
                                "<b>Please Contact the @support service<b>")

        return env_dict

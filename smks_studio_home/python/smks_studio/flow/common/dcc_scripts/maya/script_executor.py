"""
Utils to run a script with mayapy
This module can be executed as a script, this script is a light worker which initialize
maya and execute the script file passed in command line
Usage:
    >> python -m script_executor my_script [arg1] [arg2] ...
"""
import importlib
import os
import sys
import logging

LOGGER = logging.getLogger('kabaret.smks_studio.maya')


def run_script_with_mayapy(mayapy, script, script_args, working_directory=None, env=None):
    """
    Run mayapy with a light worker which initialize maya context and run the
    given script
    :param mayapy: mayapy executable path
    :param script: python script to run
    :param script_args: script arguments
    """
    import subprocess
    print("Execute {} with {}".format(script, mayapy))
    command_args = [mayapy, "-s", __file__, script] + script_args
    env = env or os.environ.copy()

    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags = subprocess.CREATE_NEW_PROCESS_GROUP
    except (AttributeError, NameError):
        popen = subprocess.Popen(command_args, env=env, cwd=working_directory,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)  # Not windows
    else:
        try:
            popen = subprocess.Popen(command_args, env=env, startupinfo=si, cwd=working_directory,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as e:
            popen = subprocess.Popen(command_args, env=env, cwd=working_directory,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return popen


if __name__ == '__main__':
    try:
        import maya.standalone
        maya.standalone.initialize()  # NB: this must be done before anything else:
    except (ImportError, AttributeError):
        raise Exception('Error Initializing Maya. Do you use mayapy ?')

    # NOTE: if you need pymel in your script, you have to import it as soon as
    # possible because it reset the current scene

    from smks_studio.utils.python.install_env import install_maya_python_environment
    # install python env to get packages to have for running smks_studio
    install_maya_python_environment()
    import six

    script_path = sys.argv[1]

    LOGGER.addHandler(logging.StreamHandler(sys.stdout))
    LOGGER.setLevel(logging.DEBUG)

    exception = None
    return_code = 0
    sys.argv = sys.argv[1:]

    try:
        print("execute", os.path.abspath(script_path))
        if os.path.isfile(script_path):
            spec = importlib.util.spec_from_file_location("__main__", script_path)
            startup = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(startup)
        else:
            script_code = script_path
            six.exec_(
                script_code,
                dict(  # globals
                    __name__="__main__",
                    __file__=script_path,
                    args=sys.argv[1:],
                    sys=sys
                ),
                dict()  # locals
            )
    except SystemExit as e:
        return_code = e.code
    except Exception as e:
        import traceback
        exception = (e, traceback.format_exc())

    try:
        maya.standalone.uninitialize()  # Does not exit in Maya2015
    except AttributeError:
        pass

    if exception:
        sys.stderr.write(exception[1])
        sys.stderr.write(str(exception[0]))
        exit(-1)
    exit(return_code)

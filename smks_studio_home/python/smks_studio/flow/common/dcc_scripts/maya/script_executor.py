"""
Utils to run a script with mayapy
This module can be executed as a script, this script is a light worker which initialize
maya and execute the script file passed in command line
Usage:
    >> python -m script_executor my_script [arg1] [arg2] ...
"""
import os
import sys
import logging

LOGGER = logging.getLogger('kabaret.smks_studio.maya')


def run_script_with_mayapy(mayapy, script, script_args):
    """
    Run mayapy with a light worker which initialize maya context and run the
    given script
    :param mayapy: mayapy executable path
    :param script: python script to run
    :param script_args: script arguments
    """
    import subprocess
    process = subprocess.Popen([mayapy, "-s", __file__, script] + script_args)
    return process


def install_maya_python_environment():

    SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"

    system_python_dir = os.getenv("PYTHONDIR")
    if not system_python_dir or '3' in os.path.basename(system_python_dir):
        system_python_dir = os.getenv("PYTHON2DIR", "__NONE__")
    virtual_env_path = os.path.join(system_python_dir, "maya_env", "Scripts")
    if not os.path.isdir(virtual_env_path):
        print("=" * 20 + "\n\n\tWARNING: Cannot find any python environment\n\n" + "=" * 20)
        return
    activate_this = os.path.join(virtual_env_path, "activate_this.py")
    print("=" * 20 + "\n\n\tINFO: Installation of Python environment: %r\n\n" % activate_this + "=" * 20)
    exec(open(activate_this).read(), {'__file__': activate_this})
    try:
        import smks_studio
    except ImportError:
        sys.path.append(SMKS_PYTHON_PATH)


if __name__ == '__main__':
    try:
        import maya.standalone
        maya.standalone.initialize()  # NB: this must be done before anything else:
    except (ImportError, AttributeError):
        raise Exception('Error Initializing Maya. Do you use mayapy ?')

    # NOTE: if you need pymel in your script, you have to import it as soon as
    # possible because it reset the current scene

    # install python env to get packages to have for running smks_studio
    install_maya_python_environment()
    import six

    script_path = sys.argv[1]

    LOGGER.addHandler(logging.StreamHandler(sys.stdout))
    LOGGER.setLevel(logging.DEBUG)

    exception = None
    return_code = 0
    sys.argv = sys.argv[1:]
    with open(script_path) as fp:
        script_code = fp.read()

    try:
        six.exec_(
            script_code,
            dict(  # globals
                __name__="__main__",
                __file__=script_path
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

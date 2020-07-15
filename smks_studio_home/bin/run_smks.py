import sys
import os


sys.path.append(os.path.join("P:\\DEV", "smks_studio_maya2018", "smks_studio_home", "python"))
sys.path.append(os.path.join("P:\\DEV", "master", "kabaret.script_view", "python"))

if not os.getenv("PYTHONDIR"):
    os.environ['PYTHONDIR'] = r'I:\bin\PythonKBR'
PYTHONDIR = os.path.realpath(os.environ['PYTHONDIR'])


def install():
    import virtualenv
    import shutil
    import subprocess

    smks_env = os.path.join(PYTHONDIR, 'smks_env')
    maya_env = os.path.join(PYTHONDIR, 'maya_env')
    try:
        shutil.rmtree(smks_env)
    except OSError:
        pass
    try:
        shutil.rmtree(maya_env)
    except OSError:
        pass
    process = subprocess.Popen(['cmd', '/C', r'P:\DEV\.PythonSetup.bat'], shell=True)
    print(process.wait())


smks_env = os.path.join(PYTHONDIR, 'smks_env')
if not os.path.isdir(smks_env):
    print("No virtual env found ! Making new one:")
    install()

activate_this = os.path.join(smks_env, 'Scripts', 'activate_this.py')
exec (open(activate_this).read(), {'__file__': activate_this})

import socket  # native lib
python_dir = os.path.realpath(os.path.dirname(os.path.dirname(socket.__file__)))
if PYTHONDIR not in python_dir:
    print("Python path is invalid (%r vs %r) ! Rebuild env:" % (PYTHONDIR, python_dir))
    install()
    exec (open(activate_this).read(), {'__file__': activate_this})

import smks_studio.gui as smks_gui

argv = sys.argv[1:]
smks_gui.run_session(*smks_gui.configuration_from_preset(argv[0] if argv else ''))

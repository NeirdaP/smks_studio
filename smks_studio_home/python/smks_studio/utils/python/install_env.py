from __future__ import print_function

import os
import subprocess

import sys

SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"

DEFAULT_PYTHON_DIR = r"C:\software\PythonKBR"
DEFAULT_PYTHON3_DIR = r"C:\software\Python3KBR"

DEFAULT_SERVER_PYTHON_DIR = r"I:\bin\PythonKBR"
DEFAULT_SERVER_PYTHON3_DIR = r"I:\bin\Python3KBR"

NO_QT_ENV = "maya_env"
QT_ENV = "smks_env"

CORE_ENV = "core_env"
GUI_ENV = "gui_env"
IMAGES_ENV = "images_env"


def get_effective_python_dir():
    """
    Get the effective python dir according to whether the current interpreter
    can execute python3 or not
    """
    import sys
    import os

    if sys.version[0] == '2':
        system_python_dir = os.getenv("PYTHON2DIR")
        if not system_python_dir or not os.path.isdir(system_python_dir):
            system_python_dir = DEFAULT_PYTHON_DIR
            if not os.path.isdir(system_python_dir):
                system_python_dir = DEFAULT_SERVER_PYTHON_DIR
    else:
        system_python_dir = os.getenv("PYTHON3DIR")
        if not system_python_dir or not os.path.isdir(system_python_dir):
            system_python_dir = DEFAULT_PYTHON3_DIR
            if not os.path.isdir(system_python_dir):
                system_python_dir = DEFAULT_SERVER_PYTHON3_DIR
    return system_python_dir


def big_print(title, *args):
    print("=" * 20)
    print("\t" + title, *args)
    print("=" * 20)


def activate_env(activate_script):
    import os
    import sys
    import site
    try:
        import pkg_resources  # get original pkg_resources
        import pkg_resources.extern  # get original pkg_resources
    except ImportError:
        pass

    bin_dir = os.path.abspath(os.path.join(activate_script, "..", ".."))
    # strip away the bin part from the __file__, plus the path separator

    os.environ["VIRTUAL_ENV"] = bin_dir  # virtual env is right above bin directory

    # add the virtual environments libraries to the host python import mechanism
    prev_length = len(sys.path)
    path = os.path.realpath(os.path.join(bin_dir, "Lib", "site-packages"))
    try:
        site.addsitedir(path.decode("utf-8"))
    except AttributeError:
        site.addsitedir(path)
    sys.path[:] = sys.path[prev_length:] + sys.path[0:prev_length]


def install_environment(python_dir, env_name):
    """
    Activate the virtualenv corresponding to env_name
    at supamonks, we have installed two virtualenv
    "smks_env" and "maya_env" which make the current python session able to
    run kabaret/smks_studio. The first also install necessary packages to use Qt.
    :param python_dir: the directory of the python executable, normally, the
    virtualenvs are installed in the same directory
    :param [QT_ENV|NO_QT_ENV] env_name: the virtualenv name to use
    """
    import os
    import sys
    virtual_env_path = os.path.join(python_dir, env_name, "Scripts")
    if not os.path.isdir(virtual_env_path):
        raise RuntimeError("Cannot find python environment for {}".format(virtual_env_path))
    activate_this = os.path.join(virtual_env_path, "activate_this.py")
    big_print("INFO: Installation of Python environment: {}".format(virtual_env_path))

    activate_env(activate_this)

    try:
        import smks_studio
    except ImportError:
        sys.path.append(SMKS_PYTHON_PATH)


def install_python_environment(env_name=QT_ENV):
    import pkg_resources  # to keep the current pkg_resources

    python_dir = get_effective_python_dir()
    try:
        install_environment(python_dir, env_name)
    except RuntimeError as e:
        big_print("WARNING:", e)


def remove_existing_site_packages(filters=None):
    """
    clean the current sys modules to force the packages of virtual env
    :param list[str] filters: list of filters, if some modules contains these words,
    it will not be removed (ex: ["maya"] -> keep Maya2022/lib/site-packages)
    """
    for module in ("gazu", "kabaret", "kabaret.flow_button_pages"):
        try:
            del sys.modules[module]
        except KeyError:
            pass

    if filters is None:
        filters = []
    else:
        filters = [f.lower() for f in filters]

    for existing_path in list(sys.path):
        if any(f in existing_path.lower() for f in filters):
            continue
        if os.path.join("lib", "site-packages") in existing_path.lower():
            sys.path.remove(existing_path)


def install_standalone_python_environment(gui=True):
    """
    load virtual envs to run smks_studio
    :param gui: if True, install PySide2, otherwise qt will not be loaded
    """
    python_dir = get_effective_python_dir()

    remove_existing_site_packages()

    attempt = 0

    while attempt < 3:  # if it does not work, reinstall virtual envs, then retry
        attempt += 1

        try:
            install_environment(python_dir, CORE_ENV)
            install_environment(python_dir, IMAGES_ENV)
            if gui:
                install_environment(python_dir, GUI_ENV)
        except RuntimeError as e:
            big_print("WARNING:", e)

        try:
            import smks_studio.flow.common.project
            import gazu
            import kabaret
            if gui:
                from qtpy import QtWidgets
        except ImportError:
            import smks_studio
            smks_root = os.path.abspath(os.path.join(
                smks_studio.__file__, "..", "..", "..", ".."
            ))
            env = os.environ.copy()
            env["SMKS_STUDIO_ROOT"] = smks_root

            if not os.path.isdir(env.get("PYTHONDIR", "")):
                env["PYTHONDIR"] = os.path.dirname(sys.executable)

            subprocess.check_call([
                os.path.join(smks_root, "install", "install_standalone_env.bat")
            ], shell=True, env=env)
            continue
        break



def install_maya_python_environment():
    """
    load virtual envs to run smks_studio in maya
    it loads packages without PySide cause maya already bring its Qt
    """
    try:
        import shiboken2
        import shibokensupport.typing27 as typing27
    except ImportError:
        typing27 = None
    else:
        # if shiboken is available use it as typing module to avoid two
        # typing modules which involve troubles
        sys.modules["typing"] = typing27
    python_dir = get_effective_python_dir()
    remove_existing_site_packages(["maya", "autodesk"])

    try:
        install_environment(python_dir, CORE_ENV)
    except RuntimeError as e:
        try:
            install_environment(python_dir, NO_QT_ENV)
        except RuntimeError:
            big_print("WARNING:", e)


def install_nuke_python_environment():
    """
    load virtual envs to run smks_studio in nuke
    it loads packages without PySide cause nuke already bring its Qt
    """
    try:
        import shiboken2
        import shibokensupport.typing27 as typing27
    except ImportError:
        typing27 = None
    else:
        # if shiboken is available use it as typing module to avoid two
        # typing modules which involve troubles
        sys.modules["typing"] = typing27
    python_dir = get_effective_python_dir()

    remove_existing_site_packages(["nuke", "thefoundry"])

    try:
        install_environment(python_dir, CORE_ENV)
    except RuntimeError as e:
        try:
            install_environment(python_dir, NO_QT_ENV)
        except RuntimeError:
            big_print("WARNING:", e)


def install_blender_environment():
    """
    load virtual envs to run smks_studio in Blender
    it loads packages without PySide cause blender does not support Qt
    """
    remove_existing_site_packages()

    python_dir = get_effective_python_dir()
    try:
        install_environment(python_dir, CORE_ENV)
    except RuntimeError:
        try:
            install_environment(python_dir, NO_QT_ENV)
        except RuntimeError as e:
            big_print("WARNING:", e)


def install_houdini_python_environment():
    """
    load virtual envs to run smks_studio in Houdini
    it loads packages without PySide cause houdini already bring its Qt
    """
    remove_existing_site_packages()

    python_dir = get_effective_python_dir()
    try:
        install_environment(python_dir, CORE_ENV)
    except RuntimeError:
        try:
            install_environment(python_dir, NO_QT_ENV)
        except RuntimeError as e:
            big_print("WARNING:", e)

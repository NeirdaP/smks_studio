from __future__ import print_function


SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
DEFAULT_PYTHON2_DIR = r"I:\bin\PythonKBR"
DEFAULT_PYTHON3_DIR = r"I:\bin\Python3KBR"

NO_QT_ENV = "maya_env"
QT_ENV = "smks_env"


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
            system_python_dir = DEFAULT_PYTHON2_DIR
    else:
        system_python_dir = os.getenv("PYTHON3DIR")
        if not system_python_dir or not os.path.isdir(system_python_dir):
            system_python_dir = DEFAULT_PYTHON3_DIR
    return system_python_dir


def big_print(title):
    print("=" * 20)
    print()
    print("\t" + title)
    print()
    print("=" * 20)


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
        big_print("WARNING: Cannot find any python environment")
        return
    activate_this = os.path.join(virtual_env_path, "activate_this.py")
    big_print("INFO: Installation of Python environment: {}".format(activate_this))
    exec(open(activate_this).read(), {'__file__': activate_this})
    try:
        import smks_studio
    except ImportError:
        sys.path.append(SMKS_PYTHON_PATH)


def install_python_environment(env_name=QT_ENV):
    python_dir = get_effective_python_dir()
    install_environment(python_dir, env_name)


def install_maya_python_environment():
    python_dir = get_effective_python_dir()
    install_environment(python_dir, NO_QT_ENV)


def install_blender_environment():
    python_dir = get_effective_python_dir()
    install_environment(python_dir, NO_QT_ENV)


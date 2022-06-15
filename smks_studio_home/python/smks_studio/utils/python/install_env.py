from __future__ import print_function


SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
DEFAULT_PYTHON_DIR = r"I:\bin\PythonKBR"
DEFAULT_PYTHON3_DIR = r"I:\bin\Python3KBR"


def install_python_environment():
    import os
    import sys

    python3 = sys.version[0] == '3'

    system_python_dir = os.getenv("PYTHON3DIR" if python3 else "PYTHON2DIR")
    if not system_python_dir or not os.path.isdir(system_python_dir):
        system_python_dir = DEFAULT_PYTHON3_DIR if python3 else DEFAULT_PYTHON_DIR
    virtual_env_path = os.path.join(system_python_dir, "smks_env", "Scripts")
    if not os.path.isdir(virtual_env_path):
        print("=" * 20 +
              "\n\n\tWARNING: Cannot find any python environment in {}\n\n".format(virtual_env_path)
              + "=" * 20)
        return
    activate_this = os.path.join(virtual_env_path, "activate_this.py")
    print("\tPython3: %r\n" % python3)
    print("=" * 20 + "\n\n\tINFO: Installation of Python environment: %r\n\n" % activate_this + "=" * 20)
    exec(open(activate_this).read(), {'__file__': activate_this})
    try:
        import smks_studio
    except ImportError:
        sys.path.append(SMKS_PYTHON_PATH)


def install_maya_python_environment():
    import os
    import sys

    system_python_dir = os.getenv("PYTHONDIR")
    if not system_python_dir or '3' in os.path.basename(system_python_dir):
        system_python_dir = os.getenv("PYTHON2DIR", DEFAULT_PYTHON_DIR)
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


def install_blender_environment():
    import os
    import sys

    system_python_dir = os.getenv("PYTHONDIR")
    if not system_python_dir or '2' in os.path.basename(system_python_dir):
        system_python_dir = os.getenv("PYTHON3DIR", DEFAULT_PYTHON3_DIR)

    virtual_env_path = os.path.join(system_python_dir, "maya_env", "Scripts")
    if not os.path.isdir(virtual_env_path):
        print("=" * 20 +
              "\n\n\tWARNING: Cannot find any python environment ({})\n\n".format(virtual_env_path) +
              "=" * 20)
        return
    activate_this = os.path.join(virtual_env_path, "activate_this.py")
    print("=" * 20 + "\n\n\tINFO: Installation of Python environment: %r\n\n" % activate_this + "=" * 20)
    exec(open(activate_this).read(), {'__file__': activate_this})


def install_houdini_python_environment():
    import os
    import sys
    python_version = sys.version

    if "3" == python_version[0]:
        system_python_dir = os.getenv("PYTHON3DIR", DEFAULT_PYTHON3_DIR)
    else:
        system_python_dir = os.getenv("PYTHON2DIR", DEFAULT_PYTHON_DIR)

    virtual_env_path = os.path.join(system_python_dir, "maya_env", "Scripts")
    if not os.path.isdir(virtual_env_path):
        print("=" * 20 + "\n\n\tWARNING: Cannot find any python environment\n\n" + "=" * 20)
        return
    activate_this = os.path.join(virtual_env_path, "activate_this.py")
    print("=" * 20 + "\n\n\tINFO: Installation of Python environment: %r\n\n" % activate_this + "=" * 20)
    exec(open(activate_this).read(), {'__file__': activate_this})

    os.environ["PYTHONPATH"] = ";".join(sys.path)

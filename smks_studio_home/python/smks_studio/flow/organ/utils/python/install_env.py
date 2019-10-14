from __future__ import print_function


def install_python_environment():
    import os

    system_python_dir = os.getenv("PYTHONDIR", r"I:\bin\PythonKBR")
    virtual_env_path = os.path.join(system_python_dir, "smks_env", "Scripts")
    if os.path.isdir(virtual_env_path):
        activate_this = os.path.join(virtual_env_path, "activate_this.py")
        exec (open(activate_this).read(), {'__file__': activate_this})
    else:
        print("=" * 20 + "\n\n\tWARNING: Cannot find any python environment\n\n" + "=" * 20)


def install_maya_python_environment():
    import os

    system_python_dir = os.getenv("PYTHONDIR")
    if '3' in os.path.basename(system_python_dir):
        system_python_dir = os.getenv("PYTHON2DIR", r"I:\bin\PythonKBR")
    virtual_env_path = os.path.join(system_python_dir, "maya_env", "Scripts")
    if os.path.isdir(virtual_env_path):
        activate_this = os.path.join(virtual_env_path, "activate_this.py")
        print("=" * 20 + "\n\n\tINFO: Installation of Python environment: %r\n\n" % activate_this + "=" * 20)
        exec (open(activate_this).read(), {'__file__': activate_this})
    else:
        print("=" * 20 + "\n\n\tWARNING: Cannot find any python environment\n\n" + "=" * 20)

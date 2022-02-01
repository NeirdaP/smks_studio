import sys
import os

SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
DEFAULT_PYTHON_DIR = r"I:\bin\PythonKBR"
DEFAULT_PYTHON3_DIR = r"I:\bin\Python3KBR"

def install_python_environment():
    import os
    import sys

    system_python_dir = os.getenv("PYTHON3DIR")
    if not system_python_dir or not os.path.isdir(system_python_dir):
        system_python_dir = DEFAULT_PYTHON3_DIR
    virtual_env_path = os.path.join(system_python_dir, "smks_env", "Scripts")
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
"""
# install_python_environment()

[print(path) for path in sys.path]


from PyQt5 import QtWidgets, QtCore
# from smks_studio.utils.file import copy_folder

app = QtWidgets.QApplication(sys.argv)
windows = QtWidgets.QWidget()

windows.resize(100, 100)
windows.move(100, 100)
windows.show()

sys.exit(app.exec_())
time.sleep(5.5)
# copy_folder()
"""

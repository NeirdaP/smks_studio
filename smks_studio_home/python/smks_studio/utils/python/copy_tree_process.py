import sys
import os
import time

SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
DEFAULT_PYTHON_DIR = r"I:\bin\PythonKBR"
DEFAULT_PYTHON3_DIR = r"I:\bin\Python3KBR"

def install_python_environment():
    import os
    import sys

    system_python_dir = os.getenv("PYTHONDIR")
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

if __name__ == '__main__':
    install_python_environment()  # Add python from P:\DEV

    from qtpy import QtWidgets

    import threading
    # from smks_studio.utils.file import copy_folder


    def do_action():
        # setting for loop to set value of progress bar
        for i in range(101):
            # slowing down the loop
            time.sleep(0.05)
            # setting value to progress bar
            progress_bar.setValue(i)
        windows.close()

    app = QtWidgets.QApplication(sys.argv)
    windows = QtWidgets.QWidget()
    progress_bar = QtWidgets.QProgressBar(windows)
    progress_bar.setGeometry(30, 40, 200, 25)
    print(sys.argv[1])
    windows.resize(250, 120)
    windows.setWindowTitle("Copy files progression")
    windows.show()

    threading.Thread(target=do_action).start()

    app.exec_()



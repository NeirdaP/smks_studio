from smks_studio.utils.file import copy_folder, UPDATE_IF_EXISTS
import sys
import os
import time
import threading

def install_python_environment():

    import os
    import sys

    SMKS_PYTHON_PATH = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
    DEFAULT_PYTHON_DIR = r"I:\bin\PythonKBR"
    DEFAULT_PYTHON3_DIR = r"I:\bin\Python3KBR"

    system_python_dir = os.getenv("PYTHONDIR")
    if not system_python_dir or not os.path.isdir(system_python_dir):
        system_python_dir = DEFAULT_PYTHON3_DIR
    virtual_env_path = os.path.join(system_python_dir, "smks_env", "Scripts")
    if not os.path.isdir(virtual_env_path):
        print("=" * 20 + "\n\n\tWARNING: Cannot find any python environment\n\n" + "=" * 20)
        return
    activate_this = os.path.join(virtual_env_path, "activate_this.py")
    # print("=" * 20 + "\n\n\tINFO: Installation of Python environment: %r\n\n" % activate_this + "=" * 20)
    exec(open(activate_this).read(), {'__file__': activate_this})
    try:
        import smks_studio
    except ImportError:
        sys.path.append(SMKS_PYTHON_PATH)


if __name__ == '__main__':

    install_python_environment()

    from qtpy import QtWidgets, QtCore

    copy_info_message = ""
    is_updated = False

    def logger_progress(message):
        global copy_info_message
        global is_updated
        if not message == copy_info_message:
            copy_info_message = str(message)
            is_updated = False

    def do_action():
        # Todo : Use the show event of the windows
        time.sleep(0.1)  # Needed otherwise it will close to fast if there are nothing to pull
        copy_folder(source=sys.argv[1],
                    destination_folder=sys.argv[2],
                    logger=logger_progress,
                    if_exists_behavior=UPDATE_IF_EXISTS)
        windows.close()

    def ui_refresh_function():
        global is_updated
        if not is_updated:
            copy_info.setText(copy_info_message)
            if "progress:" in copy_info_message:
                progress_bar.setValue(int(float(copy_info_message.split("progress:")[1])))
            else:
                progress_bar.setValue(50)
            is_updated = True

    app = QtWidgets.QApplication(sys.argv)
    windows = QtWidgets.QWidget()
    progress_bar = QtWidgets.QProgressBar(windows)
    copy_info = QtWidgets.QTextEdit(windows)
    copy_info.setGeometry(10, 35, 500, 100)
    progress_bar.setGeometry(10, 5, 500, 25)  # x,y,w,h
    progress_bar.setStyleSheet("QProgressBar {margin:0px}")
    windows.resize(520, 150)
    windows.setWindowTitle("Copy progression {}     {}".format(sys.argv[1], sys.argv[2]))
    windows.show()
    ui_refresh = QtCore.QTimer(windows)
    ui_refresh.timeout.connect(ui_refresh_function)
    ui_refresh.start(40)  # 1000/25

    threading.Thread(target=do_action).start()
    ui_refresh_function()

    app.exec_()



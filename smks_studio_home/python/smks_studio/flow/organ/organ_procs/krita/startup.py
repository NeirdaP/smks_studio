from __future__ import print_function
import sys
import os


def load_source_as_module(source, module_name, import_it=True):
    import sys
    try:
        import importlib as imp
        py_3 = True
    except ImportError:
        import imp
        py_3 = False
    if py_3:
        spec = imp.util.spec_from_file_location(module_name, source)
        module = imp.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    else:
        module = imp.load_source(module_name, source)
    if import_it:
        path = os.path.dirname(source)
        if path not in sys.path:
            sys.path.append(path)
        sys.modules[module_name] = module
    return module


def execute(script_file, args, output_path=''):
    from PyQt5.QtWidgets import QMessageBox, QFileDialog, QAction
    from PyQt5.QtGui import QImageReader
    from PyQt5.QtCore import QSize
    import krita

    global Krita

    print("SMKS Krita Startup")
    class SmksKrita(krita.Extension):

        def __init__(self, parent):
            krita.Extension.__init__(self, parent)
            pass

        def setup(self):
            pass

        def exportDocument(self):
            import datetime

            doc = Krita.instance().activeDocument()
            batch_mode = doc.batchmode()
            doc.setBatchmode(True)
            if doc is not None:
                date_suffix = datetime.datetime.now().strftime('%y-%m-%d_%Hh%M')
                destination = output_path+date_suffix
                try:
                    os.makedirs(destination)
                except OSError:
                    pass
                QMessageBox.information(None, "debug", "Destination path: %s" % destination)
                settings = krita.InfoObject()
                for frame in range(doc.fullClipRangeStartTime(), doc.fullClipRangeEndTime()):
                    frame_path = os.path.join(destination, "%s.png" % frame)
                    doc.setCurrentTime(frame)
                    doc.exportImage(frame_path, settings)
            doc.setBatchmode(batch_mode)

        def force_save(self):
            import datetime
            import shutil

            doc = Krita.instance().activeDocument()
            if doc is not None:
                batch_mode = doc.batchmode()
                doc.setBatchmode(True)
                path = doc.fileName()
                with open(path, 'w') as fp:
                    fp.write('\n')
                temp_path = os.path.join(os.path.dirname(path), "_temp_doc_.kra")
                doc.saveAs(temp_path)
                shutil.move(temp_path, path)
                doc.setBatchmode(batch_mode)

        def createActions(self, window):
            app = Krita.instance()

            main_window = app.action('window').parent()
            menu = main_window.menuBar().addMenu('SMKS')

            action = QAction("Export Animation in Kabaret", main_window)
            action.setObjectName("Smks_Animation_Export")
            menu.addAction(action)
            action.triggered.connect(self.exportDocument)

            action = QAction("Ultra Save", main_window)
            action.setObjectName("ultra_save")
            menu.addAction(action)
            action.triggered.connect(self.force_save)
            save_action = app.action('file_save')
            save_action.disconnect()
            save_action.triggered.connect(self.force_save)

    smks_krita = SmksKrita(Krita.instance())
    Krita.instance().addExtension(smks_krita)

    if os.path.isfile(script_file):
        load_source_as_module(script_file, 'user_script').main(smks_krita, args)
    print("----- Ended ------")

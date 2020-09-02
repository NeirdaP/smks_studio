import os
import shutil


def configure_krita_startup(startup_script_file, args, output_path=''):
    from threading import Timer
    from smks_studio.flow.common.file import get_app_data_folder
    from . import startup

    krita_data_path = get_app_data_folder(os.path.join('krita', 'pykrita'))
    if krita_data_path:
        descriptor_file = os.path.join(krita_data_path, 'smks_krita.desktop')
        module_path = os.path.join(krita_data_path, 'smks_krita')
        with open(descriptor_file, 'w') as fp:
            fp.write('\n'.join([
                '[Desktop Entry]',
                'Type=Service',
                'ServiceTypes=Krita/PythonPlugin',
                'X-KDE-Library=smks_krita',
                'X-Python-2-Compatible=true',
                'Name=SmksKrita',
                'Comment=Supamonks Integration'
            ]))

        try:
            os.makedirs(module_path)
        except OSError:
            pass
        shutil.copy(startup.__file__.replace('.pyc', '.py'), module_path)

        with open(os.path.join(module_path, '__init__.py'), 'w') as fp:
            fp.write('\n'.join([
                'import sys',
                'from . import startup',
                'print("STARTUP", %r)' % startup_script_file,
                'startup.execute(%r, %r, %r)' % (startup_script_file, args, output_path)
            ]))

        # Ugly, should not use qtpy in non-gui code but is the best way to format settings
        from qtpy.QtCore import QSettings, QStandardPaths
        configPath = os.path.dirname(os.path.dirname(QStandardPaths.writableLocation(QStandardPaths.DataLocation)))
        kritarc = QSettings(os.path.join(configPath, 'kritarc'), QSettings.IniFormat)
        kritarc.setValue('python/enable_smks_krita', True)

        Timer(50.0, lambda: os.remove(descriptor_file)).start()

import os
import shutil


def configure_krita_startup(startup_script_file, args, output_path=''):
    from threading import Timer
    from smks_studio.flow.organ.file import get_app_data_folder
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
                'startup.execute(%r, %r, %r)' % (startup_script_file, args, output_path)
            ]))
        Timer(50.0, lambda: os.remove(descriptor_file)).start()

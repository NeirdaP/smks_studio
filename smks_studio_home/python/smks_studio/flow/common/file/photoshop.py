# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# lib imports

import os

import kabaret.flow as flow

from smks_studio.flow.common.action.photoshop import PhotoshopEdit
from smks_studio.flow.common.file.file import File


class PhotoshopDocument(File):
    ICON = 'photoshop'

    task = flow.Parent()
    edit = flow.Child(PhotoshopEdit).ui(hidden=True)

    SEQ_MATCHER = None

    def path_extension(self):
        return 'psd'

    def main_comp_name(self):
        name = os.path.basename(self.path_dirname()) + '-' + self.path_basename().replace('.' + self.path_extension(), '')
        return name

    def _handle_error(self, error_path, return_code):
        import logging
        import codecs
        error_chars = []

        with codecs.open(error_path, encoding='latin-1') as fp:
            while 1:
                try:
                    char = fp.read(4).encode('utf-8')
                except UnicodeError:
                    char = '?'
                if not char:
                    break
                error_chars.append(char)
        if error_chars:
            logging.getLogger('kabaret.smks_studio').error(''.join(error_chars))
            if return_code > 1:
                raise RuntimeError("\tJS ERROR\n%s\n\n\tJS Return Code\n%d" % (''.join(error_chars), return_code))

    def configure_photoshop_startup(self, js_script_path, *args):
        from threading import Timer
        import tempfile
        import json
        from smks_studio.flow.organ.organ_procs import photoshop

        smks_startup_file = os.path.abspath(str(os.path.join(os.path.dirname(photoshop.__file__), 'ps_startup.jsx')))

        output_path = tempfile.NamedTemporaryFile(prefix="Out_PS_", delete=False).name.replace('\\', '/')
        error_path = tempfile.NamedTemporaryFile(prefix="Err_PS_", delete=False).name.replace('\\', '/')

        js_script_path = js_script_path.replace('\\', '/')

        data_paths = [os.environ.get("CommonProgramFiles(x86)"), os.environ.get("CommonProgramFiles"),
                      os.environ.get("ProgramData"), os.environ.get("APPDATA")]

        startup_path = ''

        for data_path in data_paths:
            if not data_path:
                continue
            startup_path = os.path.join(data_path, "Adobe", "Startup Scripts CC", "Adobe Photoshop")
            if os.path.isdir(startup_path):
                break

        startup_path = os.path.join(startup_path, "startup.jsx")

        with open(startup_path, 'w') as dst, open(smks_startup_file) as src:
            for i in range(3):  # header
                dst.writelines([src.readline()])
            dst.write(src.read() % dict(document_path=self.path().replace('\\', '/'),
                                        stdout=output_path, stderr=error_path, script_file=js_script_path,
                                        args=json.dumps(args).replace('\\\\', '/')))

        Timer(360.0, lambda: os.remove(startup_path)).start()
        return output_path, error_path

    def do_init(self, settings, inputs, keep_open=False):
        """
        :param settings: dict of comp settings ('width', 'height', 'duration', 'frame_rate', 'background_color')
        :param inputs: list of tuple (name, path, start, end)
        :return:
        """
        import subprocess
        import sys
        from smks_studio.flow.organ.organ_procs import photoshop

        exe = self.edit._get_executable('')
        if not exe:
            raise RuntimeError("Cannot find Photoshop !")

        self.add_to_versioning()

        js_script_path = str(os.path.join(os.path.dirname(photoshop.__file__), 'initialize.jsx'))
        out, err = self.configure_photoshop_startup(js_script_path, self.main_comp_name(),
                                         settings, inputs, keep_open)
        subprocess.check_call([exe])
        sys.stdout.write(open(out).read())
        sys.stderr.write(open(err).read())

    def add_inputs(self, inputs, keep_open=False):
        """
        :param inputs: list of tuple (name, path, start, end)
        :return:
        """
        import subprocess
        import sys
        import os
        from smks_studio.flow.organ.organ_procs import photoshop

        exe = self.edit._get_executable('')
        if not exe:
            raise RuntimeError("Cannot find Photoshop !")
            
        subprocess.Popen([exe])

        print('inputs : ' + str(inputs))

        import photoshop.api as ps
        # Create the document
        app = ps.Application()

        #CBB check if inputs have something inside the photoshop if already layers exists
        project_file = inputs[0][1]
        print('Path : ', project_file)

        docRef = app.load(project_file)
        new_layer_set = app.activeDocument.artLayers.add()
        new_layer_set.name = 'Main'



        '''
        exe = self.edit._get_executable('')
        if not exe:
            raise RuntimeError("Cannot find Photoshop !")
        '''

        '''
        start_ruler_units = ps.preferences.rulerUnits
        ps.preferences.rulerUnits = ps.Units.Pixels
        '''

        '''
        # Create the new document 'Main'
        js_script_path = str(os.path.join(os.path.dirname(photoshop.__file__), 'import_files.jsx'))
        out, err = self.configure_photoshop_startup(js_script_path, inputs, keep_open)
        subprocess.check_call([exe])
        sys.stdout.write(open(out).read())
        sys.stderr.write(open(err).read())
        '''


    def create_render(self, output_folder):
        from smks_studio.flow.organ.organ_procs import photoshop
        js_script_path = str(os.path.join(os.path.dirname(photoshop.__file__), 'create_render.jsx'))
        self.configure_photoshop_startup(js_script_path, self.main_comp_name(), output_folder.replace('\\', '/'))

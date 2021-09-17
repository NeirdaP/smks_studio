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


    def do_init(self, settings, inputs, keep_open=False):
        """
        :param settings: dict of comp settings ('width', 'height', 'duration', 'frame_rate', 'background_color')
        :param inputs: list of tuple (name, path, start, end)
        :return:
        """
        import photoshop.api as ps
        import comtypes

        # Start up Photoshop application
        app = ps.Application()
        start_ruler_units = app.preferences.rulerUnits
        app.preferences.rulerUnits = ps.Units.Pixels
        # We don't want any Photoshop dialogs displayed during automated execution
        app.displayDialogs = ps.DialogModes.DisplayNoDialogs

        exe = self.edit._get_executable('Adobe Photoshop 2020')
        if not exe:
            raise RuntimeError("Cannot find Photoshop !")
        else:

            height = settings['height']
            width = settings['width']

            document = app.documents.add(width, height, 72.0)

            # Create color object of color.
            fillColor = ps.SolidColor()
            fillColor.rgb.red = settings['background_color'][0]
            fillColor.rgb.green = settings['background_color'][1]
            fillColor.rgb.blue = settings['background_color'][2]

            # Add a new layer called Background.
            layer = document.artLayers.add()
            layer.name = "Main"

            # Select the entire layer.
            document.selection.selectAll()

            # Fill the selection with color.
            document.selection.fill(fillColor)

            # Deselect.
            document.selection.deselect()

            if len(inputs) != 0:

                app = ps.Application()

                for i in range(len(inputs)):
                    exr_path = inputs[i][1]
                    exr_name = inputs[i][0]

                    app.load(exr_path)
                    app.ActiveDocument.Selection.SelectAll()
                    app.ActiveDocument.Selection.Copy()
                    app.ActiveDocument.Close()
                    app.ActiveDocument.Paste()
                    app.ActiveDocument.activeLayer.name = exr_name

            # Make sure to set the ruler units prior to creating the document.
            app.preferences.rulerUnits = start_ruler_units

            #Save document in PSD file
            psd_file = self.path_dirname() + '\\' + self.main_comp_name()
            doc = app.activeDocument
            options = ps.PhotoshopSaveOptions()
            layers = doc.artLayers
            doc.saveAs(psd_file, options, True)

            doc.close()

            self.add_to_versioning()

        #QUIT PHOTOSHOP
        # Object reference
        psApp = comtypes.client.CreateObject('Photoshop.Application')
        # Quit command
        psApp.Quit()


    def add_inputs(self, inputs, keep_open=False):
        """
        :param inputs: list of tuple (name, path, start, end)
        :return:
        """
        import photoshop.api as ps
        import comtypes

        # Start up Photoshop application
        app = ps.Application()
        start_ruler_units = app.preferences.rulerUnits
        app.preferences.rulerUnits = ps.Units.Pixels
        exe = self.edit._get_executable('')
        # We don't want any Photoshop dialogs displayed during automated execution
        app.displayDialogs = ps.DialogModes.DisplayNoDialogs

        if not exe:
            raise RuntimeError("Cannot find Photoshop !")
        else:
            if len(inputs) != 0:

                psd_file = self.path_dirname() + '\\' + self.main_comp_name()
                app = ps.Application()
                path_doc = str(psd_file) + ".psd"
                app.open(path_doc)

                #list current layers in the document
                list_layer = []
                for layer_current_doc in app.activeDocument.layers:
                    list_layer.append(layer_current_doc.name)

                for i in range(len(inputs)):
                    exr_path = inputs[i][1]
                    exr_name = inputs[i][0]
                    #print(path_doc)
                    #print(exr_path)
                    #print(exr_name)

                    if exr_name not in list_layer:
                        app.load(exr_path)
                        app.ActiveDocument.Selection.SelectAll()
                        app.ActiveDocument.Selection.Copy()
                        app.ActiveDocument.Close()
                        app.ActiveDocument.Paste()
                        app.ActiveDocument.activeLayer.name = exr_name
                    else:
                        print(exr_name, ' est deja present ds le document photoshop')

        # Save document in PSD file
        psd_file = self.path_dirname() + '\\' + self.main_comp_name()
        doc = app.activeDocument
        options = ps.PhotoshopSaveOptions()
        doc.saveAs(psd_file, options, True)
        doc.close()
        self.add_to_versioning()

        #QUIT PHOTOSHOP
        # Object reference
        psApp = comtypes.client.CreateObject('Photoshop.Application')
        # Quit command
        psApp.Quit()

    def create_render(self, output_folder):
        from smks_studio.flow.organ.organ_procs import photoshop
        js_script_path = str(os.path.join(os.path.dirname(photoshop.__file__), 'create_render.jsx'))
        self.configure_photoshop_startup(js_script_path, self.main_comp_name(), output_folder.replace('\\', '/'))
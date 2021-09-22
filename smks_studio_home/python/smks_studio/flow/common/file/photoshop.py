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
        from photoshop import Session

        with Session() as ps:
            if len(ps.app.documents) < 1:
                height = settings['height']
                width = settings['width']
                docRef = ps.app.Documents.add(width, height, 72.0)

                #Create fill object.
                fillColor = ps.SolidColor()
                fillColor.RGB.Red = settings['background_color'][0]
                fillColor.RGB.Green = settings['background_color'][1]
                fillColor.RGB.Blue = settings['background_color'][2]

                # Add a new layer called Background.
                layer = docRef.ArtLayers.Add()
                layer.Name = "Main"

                # Select the entire layer.
                docRef.selection.selectAll()

                # Fill the selection with color.
                docRef.selection.fill(fillColor)

                # Deselect.
                docRef.selection.deselect()

                #process for 'inputs layers' to add in the photoshop document
                if len(inputs) != 0:

                    for i in range(len(inputs)):
                        exr_path = inputs[i][1]
                        exr_name = inputs[i][0]

                        ps.app.load(exr_path)
                        ps.app.ActiveDocument.Selection.SelectAll()
                        ps.app.ActiveDocument.Selection.Copy()
                        ps.app.ActiveDocument.Close()
                        ps.app.ActiveDocument.Paste()
                        ps.app.ActiveDocument.activeLayer.name = exr_name

                # Save document in PSD file
                psd_file = self.path_dirname() + '\\' + self.main_comp_name()
                doc = ps.app.activeDocument
                options = ps.PhotoshopSaveOptions()
                layers = doc.artLayers
                doc.saveAs(psd_file, options, True)
                self.add_to_versioning()
                if keep_open==False:
                    doc.close()

    def add_inputs(self, inputs, keep_open=False):
        """
        :param inputs: list of tuple (name, path, start, end)
        :return:
        """
        from photoshop import Session
        from os import path

        with Session() as ps:
            # Start up Photoshop application
            start_ruler_units = ps.app.preferences.rulerUnits
            ps.app.preferences.rulerUnits = ps.Units.Pixels

            if len(inputs) != 0:
                psd_file = self.path_dirname() + '\\' + self.main_comp_name()
                path_doc = str(psd_file) + ".psd"

                if path.exists(path_doc):

                    ps.app.open(path_doc)

                    #list current layers in the document
                    list_layer = []
                    for layer_current_doc in ps.app.activeDocument.layers:
                        list_layer.append(layer_current_doc.name)

                    for i in range(len(inputs)):
                        exr_path = inputs[i][1]
                        exr_name = inputs[i][0]

                        if exr_name not in list_layer:
                            ps.app.load(exr_path)
                            ps.app.ActiveDocument.Selection.SelectAll()
                            ps.app.ActiveDocument.Selection.Copy()
                            ps.app.ActiveDocument.Close()
                            ps.app.ActiveDocument.Paste()
                            ps.app.ActiveDocument.activeLayer.name = exr_name
                        else:
                            print(exr_name, ' est deja present ds le document photoshop')

                    # Save document in PSD file
                    psd_file = self.path_dirname() + '\\' + self.main_comp_name()
                    doc = ps.app.activeDocument
                    options = ps.PhotoshopSaveOptions()
                    doc.saveAs(psd_file, options, True)
                    self.add_to_versioning()
                    if keep_open==False:
                        doc.close()
                else:
                    print('path not exist')


    #?? AFTER EFFECT ?? ASK TO STEEVE BEFORE DELETE
    def create_render(self, output_folder):
        from smks_studio.flow.organ.organ_procs import photoshop
        js_script_path = str(os.path.join(os.path.dirname(photoshop.__file__), 'create_render.jsx'))
        self.configure_photoshop_startup(js_script_path, self.main_comp_name(), output_folder.replace('\\', '/'))
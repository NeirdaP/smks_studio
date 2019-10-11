
from __future__ import print_function

import datetime
import os
import json

from kabaret import flow


class ExportAction(flow.Action):

    folder = flow.Param().ui(editor='file_save', folder_only=True)
    filename = flow.Param('$type_$today.json')

    overwrite = flow.BoolParam()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.overwrite.set(False)
        self.message.set(
            'Enter the file to save.\n'
            '(You can use $type and %date in the params)'
        )
        return ['Save JSON file']

    def _get_export_type(self):
        raise NotImplementedError()

    def _get_data_to_save(self):
        raise NotImplementedError()

    def run(self, button):
        data = self._get_data_to_save()

        folder = self.folder.get()
        filename = os.path.join(folder, self.filename.get())

        if not filename.endswith('.json'):
            filename += '.json'

        today = datetime.date.today().strftime('%Y%m%d')
        filename = filename.replace('$today', today)

        export_type = self._get_export_type()
        filename = filename.replace('$type', export_type)

        if not self.overwrite.get() and os.path.exists(filename):
            self.message.set('<font color=red>File %r Exists !!!</font><br>Please check "overwrite" or select another path.' % (filename,))
            return self.get_result(close=False)
        else:
            dir = os.path.dirname(filename)
            if not os.path.isdir(dir):
                print("Creating folder for export: %r" % (dir,))
                os.makedirs(dir)

        with open(filename, 'w') as fh:
            json.dump(data, fh)

        msg = "%s export done in: %r" % (export_type, filename)
        self.message.set(msg)
        print(msg)


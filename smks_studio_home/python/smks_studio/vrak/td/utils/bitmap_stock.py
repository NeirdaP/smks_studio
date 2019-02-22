'''



'''

import os
from shutil import copyfile
import glob


from vrak.entities._base_entities import Geom, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam




class BitmapStock(Geom):
    path = Param('E:/')

    def get_report(self, app):
        report = super(BitmapStock, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report

    def post_cook(self, cook_context):

        bitmap_buffers = cook_context.get_vray().utils.findByType('BitmapBuffer')
        if len(bitmap_buffers) > 0:
            with cook_context.log_section('Copying %s bitmaps...'%(len(bitmap_buffers))):
                try:
                    inc = 1
                    for bitmap in bitmap_buffers:
                        cook_context.log('Copying bitmap %s/%s...'%(inc, len(bitmap_buffers),))
                        bitmap_file = bitmap.get('file')
                        if os.path.exists(bitmap_file):
                            bitmap_map = os.path.split(bitmap_file)
                            copyfile(bitmap_file, os.path.join(self.path, bitmap_map[-1]))
                        elif '<' in bitmap_file:
                            wild = bitmap_file.split('<')[0] + '*' + bitmap_file.split('>')[-1]
                            wild_test = glob.glob(wild)
                            for map in wild_test:
                                bitmap_map = os.path.split(map)
                                copyfile(map, os.path.join(self.path, bitmap_map[-1]))
                        else:
                            cook_context.log('Error on bitmap %s'%(bitmap,))
                        inc += 1
                except Exception, e:
                    print e
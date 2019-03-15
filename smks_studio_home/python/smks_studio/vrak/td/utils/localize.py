'''

Grab all files !

'''

import os
from shutil import copyfile
import glob
import hashlib
import shutil


from vrak.entities._base_entities import Geom, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam




class Localize(Util):

    yetis = BoolParam(True)
    vdbs = BoolParam(True)
    proxies = BoolParam(True)
    bitmaps = BoolParam(True)
    vrscenes = BoolParam(True)

    def get_report(self, app):
        report = super(BitmapStock, self).get_report(app)
        report += '<br>'.join((
            'Grab all files.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report

    def localize(self, cook_context, network_value, hashpath=None):
        # Check computer name to define directory
        # C: for Omar and E: for the others
        if 'OMAR' in os.environ['COMPUTERNAME']:
            cook_context.debug_log('Special recipes for Omar that killer : %r' % os.environ['COMPUTERNAME'])
            local_dir = 'C:/TPS/'
        else:
            local_dir = 'E:/TPS/'
        cook_context.debug_log('Found local dir : %r' % local_dir)

        if hashpath is None:
            local_dir = 'bitmaptemp'
        else:
            local_dir = str(local_dir+hashpath+'/').replace('\\', '/')

        # Looking for directory and create it if needed
        if not os.path.exists(local_dir):
            cook_context.debug_log('Attempting to create dir %s'%local_dir)
            os.makedirs(local_dir)

        network_dir, network_file_value = os.path.split(network_value)
        local_value = os.path.join(local_dir, network_file_value).replace('\\', '/')

        cook_context.debug_log('->Working on file localisation...')
        # cook_context.debug_log('Local file %s' %local_value)
        # cook_context.debug_log('Network file %s' %network_value)
        network_list_path = [network_value]
        if '<' in network_value:
            pattern = network_value.split('<')[0] + '*' + network_value.split('>')[-1]
            network_list_path = glob.glob(pattern)
        elif '04d' in network_file_value:
            pattern = network_value.split('%')[0] + '*' + network_value.split('04d')[-1]
            network_list_path = glob.glob(pattern)
        elif '#' in network_file_value:
            pattern = network_value.split('#')[0] + '*' + network_value.split('#')[-1]
            network_list_path = glob.glob(pattern)

        cook_context.debug_log('Network file list %s'%(network_list_path,))
        for network_file in network_list_path:
            if not os.path.exists(network_file):
                return network_value
            local_file = network_file.replace(network_dir, local_dir).replace('//','/')
            if os.path.exists(local_file) is True:
                cook_context.debug_log('Bitmap already exists, comparing time...')
                local_time = os.path.getctime(local_file)
                network_time = os.path.getctime(network_file)
                cook_context.debug_log('Local time %r Network time %r' % (local_time, network_time))
                if network_time > local_time:
                    cook_context.debug_log('Updating bitmap...')
                    shutil.copyfile(network_file, local_file)
                else:
                    cook_context.debug_log('Same time, setting current local proxy...')
                    cook_context.debug_log('Setting proxy path to %s' % local_file)
            else:
                cook_context.debug_log('Copying file %s to %s' % (network_file, local_file))
                shutil.copyfile(network_file, local_file)
                cook_context.debug_log('Setting bitmap path to %s' % local_file)
        return local_value

    def post_cook(self, cook_context):
        yetis = self.yetis
        vdbs = self.vdbs
        proxies = self.proxies
        bitmaps = self.bitmaps
        vrscenes = self.vrscenes

        allowed = {
            'pgYetiVRay':yetis,
            'PhxShaderCache':vdbs,
            'GeomMeshFile':proxies,
            'BitmapBuffer':bitmaps,
            'VRayScene':vrscenes
        }

        dirstock = 'E:/'
        stockdata = []
        stockfile = 'E:/stock_tmp'

        local_dir = 'C:/TPS/'
        if os.path.exists(local_dir):
            shutil.rmtree(local_dir)

        local_dir = 'E:/TPS/'
        if os.path.exists(local_dir):
            shutil.rmtree(local_dir)

        plugins = cook_context.get_vray().utils.findByName('*')
        for plug in plugins:
            for k, v in allowed.iteritems():
                if v is True and plug.type() in k:
                    print plug.name(), plug.type()
                    print k, v
                    params = cook_context.get_vray().utils.getPluginParams(plug, onlyExisting=True)
                    for param in params:
                        if 'img_dir' == param:
                            continue
                        if 'user_attributes' == param:
                            continue
                        try:
                            value = plug.get(param)
                        except:
                            pass
                        if 'img_file' == param:
                            print plug.name()
                            print plug.get(param)
                            stockfile = local_dir+plug.get(param).split('/')[-1].split('.')[0]
                        else:
                            if isinstance(value, basestring):
                                try:
                                    path_check = False
                                    if value[1] == ':':
                                        path_check = True
                                except Exception, e:
                                    path_check = False
                                if path_check is True:
                                    dirname, filename = os.path.split(value)
                                    dir_exists = os.path.exists(dirname)
                                    file_exists = os.path.exists(value)
                                    if os.path.exists(dirname):
                                        hash_path = hashlib.md5(dirname).hexdigest()
                                        local_path = self.localize(cook_context, value, hash_path)
                                        # print '_____'
                                        # print plug.name()
                                        # print plug.get(param), local_path
                                        stockdata.append(plug.get(param)+' '+local_path)
                                        plug.set(param, local_path)
        with open(stockfile, 'w')as fh:
            fh.write('Stock data from %s\n\n'%(stockfile,))
        with open(stockfile, 'a')as fh:
            for data in stockdata:
                fh.write(data+'\n')


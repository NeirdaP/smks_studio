import os
import glob
import hashlib
import shutil

from six import string_types as basestring

from vrak.entities._base_entities import Util
from vrak.entities._base_entities import BoolParam


class Localize(Util):

    yetis = BoolParam(True)
    vdbs = BoolParam(True)
    proxies = BoolParam(True)
    bitmaps = BoolParam(True)
    vrscenes = BoolParam(True)

    def localize(self, cook_context, network_value, hashpath=None):
        from smks_studio.utils.file import get_user_disk

        # Check computer name to define directory
        # C: for Omar and E: for the others
        local_dir = os.path.join(get_user_disk(), '/TPS/')
        if 'OMAR' in os.environ['COMPUTERNAME']:
            cook_context.debug_log('Special recipes for Omar that killer : %r' % os.environ['COMPUTERNAME'])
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
        from smks_studio.utils.file import get_user_disk

        yetis = self.yetis
        vdbs = self.vdbs
        proxies = self.proxies
        bitmaps = self.bitmaps
        vrscenes = self.vrscenes

        allowed = {
            'pgYetiVRay': yetis,
            'PhxShaderCache': vdbs,
            'GeomMeshFile': proxies,
            'BitmapBuffer': bitmaps,
            'VRayScene': vrscenes
        }
        allowed = set(name for name, value in allowed.items() if value)

        dirstock = get_user_disk()
        stockdata = []
        stockfile = os.path.join(dirstock, '/stock_tmp')

        local_dir = os.path.join(dirstock, '/TPS/')
        if os.path.exists(local_dir):
            shutil.rmtree(local_dir)

        if os.path.exists(local_dir):
            shutil.rmtree(local_dir)

        plugins = cook_context.get_vray().utils.findByName('*')
        for plug in plugins:
            plug_type = plug.type()
            if not any(plug_type in allowed_type for allowed_type in allowed):
                continue
            params = cook_context.get_vray().utils.getPluginParams(plug, onlyExisting=True)
            for param in params:
                if 'img_dir' == param:
                    continue
                if 'user_attributes' == param:
                    continue
                if 'img_file' == param:
                    stockfile = dirstock + plug.get(param).split('/')[-1].split('.')[0]
                else:
                    try:
                        value = plug.get(param)
                    except:
                        continue
                    if isinstance(value, basestring):
                        if not os.path.isabs(value):
                            dirname, filename = os.path.split(value)
                            if os.path.exists(dirname):
                                hash_path = hashlib.md5(dirname).hexdigest()
                                local_path = self.localize(cook_context, value, hash_path)
                                stockdata.append(plug.get(param) + ' ' + local_path)
                                plug.set(param, local_path)
        if stockfile:
            with open(stockfile, 'w')as fh:
                fh.write('Stock data from %s\n\n' % stockfile)
            with open(stockfile, 'a')as fh:
                for data in stockdata:
                    fh.write(data + '\n')


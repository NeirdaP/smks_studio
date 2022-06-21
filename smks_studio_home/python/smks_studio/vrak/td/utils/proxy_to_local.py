import os
import shutil
from vrak.entities._base_entities import Geom, Light, Shader, Util
import hashlib
import glob


class ProxyToLocal(Util):

    def get_report(self, app):
        report = super(ProxyToLocal, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'Copy proxy to local path C:/TPS/proxytemp',
            '',
            '.'
        ))
        return report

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

    def cook(self, cook_context):
        from smks_studio.utils.file import get_user_disk

        # Check computer name to define directory
        # C: for Omar and E: for the others
        local_dir = os.path.join(get_user_disk(), '/TPS/proxytemp')
        if 'OMAR' in os.environ['COMPUTERNAME']:
            cook_context.debug_log('Special recipes for Omar that killer : %r' % os.environ['COMPUTERNAME'])

        cook_context.debug_log('Found local dir : %r' % local_dir)

        # Looking for directory and create it if needed
        if not os.path.exists(local_dir):
            cook_context.debug_log('Attempting to create dir %s'%local_dir)
            os.makedirs(local_dir)

        proxy_list = cook_context.get_vray().utils.findByType('GeomMeshFile')
        for proxy in proxy_list:
            cook_context.debug_log('->Working on proxy : %s' % proxy.name())

            test = True
            if test:
                value = proxy.get('file')
                dirname, filename = os.path.split(value)
                dir_exists = os.path.exists(dirname)
                file_exists = os.path.exists(value)
                if os.path.exists(dirname):
                    hash_path = hashlib.md5(dirname).hexdigest()
                    local_path = self.localize(cook_context, value, hash_path)
                    proxy.set('file', local_path)
                continue


            # network_dir, basename = os.path.split( proxy.get('file') )
            # local_file = os.path.join( local_dir, basename ).replace('\\','/')
            # network_file = os.path.join( network_dir, basename ).replace('\\','/')
            # cook_context.debug_log('Local file : %r, Network file : %r'%(local_file, network_file))
            # if os.path.exists(network_file) is False:
            #     cook_context.debug_log('!!!!  WRONG PROXY PATH IN MAYA SCENE !!!! PROXY NOT FOUND !!!')
            # if os.path.exists(local_file) is True:
            #     cook_context.debug_log('Proxy already exists, comparing time...')
            #     local_time = os.path.getctime(local_file)
            #     network_time = os.path.getctime( network_file )
            #     cook_context.debug_log('Local time %r Network time %r'%(local_time, network_time))
            #     if network_time > local_time:
            #         cook_context.debug_log('Updating proxy...')
            #         shutil.copy2( network_file, local_file)
            #     else:
            #         cook_context.debug_log('Same time, setting current local proxy...')
            #         cook_context.debug_log('Setting proxy path to %s' % local_file)
            #         proxy.set('file', local_file)
            # else:
            #     cook_context.debug_log('Copying file %s to %s'%(network_file, local_file))
            #     shutil.copy2(network_file, local_file)
            #     cook_context.debug_log('Setting proxy path to %s'%local_file)
            #     proxy.set('file', local_file)

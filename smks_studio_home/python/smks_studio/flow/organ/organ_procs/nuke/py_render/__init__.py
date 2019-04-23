'''
    
    Utility package used to render from python 
    (because smedge does not let me config ure job env and can run python jobs but not nuke job)

    The __main__ execution prepares the env and run Nuke to the script where the Write
    node must have a 'beforeRender' callback that will use the env to configure the path and options
    of the write node.
    pfewww!
     
'''
from __future__ import print_function

import sys
import os
import subprocess

from ..env import NukeEnv


def _run(nuke, args, env):
    print('----->>>>>', ' '.join([nuke]+list(args)))
    subprocess.call([nuke]+args, env=env)


def check_cache_path(cache_path):
    '''
    Ensure the cache path exists.
    '''
    if not os.path.exists(cache_path):
        drive, path = os.path.splitdrive(cache_path)
        if os.path.exists(drive):
            try:
                os.makedirs(cache_path)
            except Exception as err:
                print(3*'WARNING\n' + 'CACHE PATH %r cannot be created (error %r)' % (cache_path, err))
                print('We will be using nuke default...')
        else:
            print(3*'WARNING\n' + 'CACHE PATH %r cannot be created (missing drive %r)' % (cache_path, drive))
            print('We will be using nuke default...')
            
    elif not os.path.isdir(cache_path):
        print(3*'WARNING\n'+(
            "This path cant be used for nuke cache, it is not a folder: "
            +repr(cache_path)
        ))
        print('We will be using nuke default...')
        
        
def render(nuke_exe, script_path, supa_write_node, out_sequence, out_file_config_name, first_frame, last_frame=None,
           cont=True, nukex=True, verbose=True, disk_cache_path=None, smks_studio_import_path=None):
    '''
    Launch a subprocess to render the given frame of the given write node in the given nuke script.
    '''
    print('Rendering Nuke:')
    print('nuke_exe [NOT USED]:', nuke_exe)
    print('script_path:', script_path)
    print('supa_write_node:', supa_write_node)
    print('out_sequence', out_sequence)
    print('out_file_config_name', out_file_config_name)
    print('first_frame:', first_frame)
    print('last_frame:', last_frame)
    print('cont:', cont)
    print('nukex:', nukex)
    print('verbose:', verbose)
    print('disk_cache_path:', disk_cache_path)
    print('smks_studio_import_path:', smks_studio_import_path)

    # use smks_studio_import_path to access the official nuke env and reversion3:
    import sys
    sys.path.insert(0, smks_studio_import_path)
    from smks_studio.flow.organ.organ_procs.nuke.env import NukeEnv
    import reversion3.client
    
    if 1:
        # Nuke do not accept script path with a '=' :/ what a twat...
        # We need to resolve the version being rendered:
        try:
            version, base = os.path.basename(script_path).split('=')
        except:
            pass
        else:
            client = reversion3.client.Client(os.environ['USERNAME'])
            client.set_path(script_path)
            revision = client.get_version_revision(version)
            revision_script_path = '%s/%s/%s' % (client.revs_path, revision, client.base)
            print(30*'=')
            print('Resolving revision file for versionned path (fuck nuke an = in script path :/)')
            print('Script path:', script_path)
            print('Client dir:', client.dir)
            print('Client base:', client.base)
            print('Version:', version)
            print('Revision:', revision)
            print('Revision Script path:', revision_script_path)
            print(30*'=')
            script_path = revision_script_path

    args = []
    
    range = '%s' % first_frame #@ReservedAssignment
    if last_frame:
        range += '-%s'%last_frame
        
    if cont: args.append('--cont')
    if verbose: args.append('-V 2')
    args.extend(('-X', supa_write_node))
    if range: args.extend(('-F', range))
    args.extend(('-x', script_path))
        
    if disk_cache_path is not None:
        check_cache_path(disk_cache_path)
    
    envset = NukeEnv(os.environ.copy())
    nuke_exe = envset.find_nuke_exe()
    print(1)
    print(20*'#')
    print('\n# Nuke Render:\n', nuke_exe, args, '\n')
    print(20*'#')
    print()
    env = envset.get_env()
    # this will be used by the beforeRender script of the supa_render_node
    # to configure itself (it call prepare_write_node()):
    env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_SEQUENCE'] = out_sequence
    env['SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_CONFIG_NAME'] = out_file_config_name

    print(2)
    print(20*'#')
    print('\n# Nuke Render:\n', nuke_exe, args, '\n')
    print(20*'#')
    print()

    _run(nuke_exe, args, env)


def set_resolution(write_node, width, height):
    import nuke

    nuke.selectAll()
    nuke.invertSelection()

    if not write_node.inputs():
        raise RuntimeError("Write Node is disconnected")
    input = write_node.input(0)
    if input.Class() == "Reformat":
        reformat = input
    else:
        input.setSelected(True)
        reformat = nuke.createNode("Reformat")
    reformat['type'].setValue("to box")
    reformat['box_width'].setValue(int(width))
    reformat['box_height'].setValue(int(height))
    reformat['box_fixed'].setValue(True)


def prepare_write_node(write_node):
    print('Organ preparing Write Node', write_node.name())

    out_sequence = os.environ.get('SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_SEQUENCE')
    out_sequence = out_sequence.replace('__MUSTERENV_EQUAL__', '=')
    if out_sequence is None:
        raise Exception('Could not configure the write node %r to render, no sequence path found in env :/' % (write_node.name(),))
    
    out_sequence = out_sequence.replace('#', '%04d')
    print('Organ setting output path:', out_sequence)
    write_node['file'].fromUserText(out_sequence)

    width = os.environ.get('SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_WIDTH')
    height = os.environ.get('SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_HEIGHT')
    if width and height:
        print('Organ applying out resolution: %rx%r' % (width, height))
        set_resolution(write_node, width, height)

    from .out_config import OutConfig
    out_config_name = os.environ.get('SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_CONFIG_NAME')
    config = OutConfig.get_config(out_config_name)
    print('Organ applying out config:', config.name)
    config.apply(write_node)


def get_main_script():
    ret = __file__
    if ret.endswith('.pyc'):
        ret = ret[:-1]
    return ret


if __name__ == '__main__':
    # this is called when smedge wants to starts each packet job
    argv = list(sys.argv)
    
    if argv[0] == __file__:
        argv.pop(0)
    
    if len(argv) != 12:
        print('Smedge Nuke Render Error: wrong numbers of argument.')

    # NOTE: check if *argv run well
    render(*argv)

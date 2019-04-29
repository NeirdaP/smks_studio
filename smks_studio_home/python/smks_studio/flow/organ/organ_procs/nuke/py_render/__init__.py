'''
    
    Utility package used to render from python 
    (because smedge does not let me config ure job env and can run python jobs but not nuke job)

    The __main__ execution prepares the env and run Nuke to the script where the Write
    node must have a 'beforeRender' callback that will use the env to configure the path and options
    of the write node.
    pfewww!
     
'''

import os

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
        

def prepare_write_node(write_node):
    print('Organ preparing Write Node', write_node.name())
    
    out_sequence = os.environ.get('SMKS_STUDIO_ORGAN_NUKE_RENDER_OUT_SEQUENCE')
    out_sequence = out_sequence.replace('__MUSTERENV_EQUAL__', '=')
    if out_sequence is None:
        raise Exception('Could not configure the write node %r to render, no sequence path found in env :/' % (write_node.name(),))
    
    out_sequence = out_sequence.replace('#', '%04d')
    print('Organ setting output path:', out_sequence)

    # We have to use this in order to be sure that nuke does its job of
    # updating the format dependant knob list.
    write_node['file'].fromUserText(out_sequence)
    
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

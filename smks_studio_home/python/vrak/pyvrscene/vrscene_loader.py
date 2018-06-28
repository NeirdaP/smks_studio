'''


    To load a vrscene file into a pyvrscene.scene.Scene():
    scene = pyvrscene.vrscene_loaded.load_vrscene(scene_path)

'''

import os
import re
import time

from .scene import Scene
from . import values
from . import plugins

_SAVE_TMP_PY_FILE = True

class ParserPluginDeclaration(object):

    @classmethod
    def resolve_scene(cls, scene):
        for plugin in scene.iter_plugins():
            for name, value in plugin.params():
                if isinstance(value, cls):
                    # This will update the plugin param and remove the ParserPluginDeclaration
                    value.create_plugin_ref(scene, plugin, name)

    def __init__(self, to_plugin_name):
        super(ParserPluginDeclaration, self).__init__()
        self.to_plugin_name = to_plugin_name
        self.to_output = None

    def __getattr__(self, output_name):
        self.to_output = output_name
        return None

    def create_plugin_ref(self, scene, from_plugin, from_param):
        to_plugin = scene[self.to_plugin_name]
        plugin_ref = values.PluginRef(
            from_plugin, from_param,
            to_plugin, self.to_output
        )
        return plugin_ref

def _plugin_convert(vrscene_text, collected_plugin_names):
    plugin_def_re_txt = r'(\w+)\s+(\S+)\s+{([^}]+)}'
    plugin_def_re = re.compile(plugin_def_re_txt, re.MULTILINE)
    def plugin_def_replace(match):
        plugin_type, variable_name, params = match.groups()
        plugin_name = variable_name.replace('_PYVRSCENE_AT_CHAR_', '@')
        plugin_name = plugin_name.replace('_PYVRSCENE_PIPE_CHAR_', '|')
        collected_plugin_names[variable_name] = plugin_name
        return 'scene.add_plugin(%s(%r,%s))'%(plugin_type, plugin_name, params)
    vrscene_text = plugin_def_re.sub(plugin_def_replace, vrscene_text)
    return vrscene_text

def load_vrscene(scene_path):
    '''
    Returns a scene with the content of the given vrscene file.
    '''
    print("Reading VRSCENE", scene_path)
    start_t = time.time()

    # Read the whole content
    with open(scene_path, 'r') as fh:
        vrscene_text = fh.read()

    # Turn the content into pytohn code and gather the plugin names
    vrscene_text = vrscene_text.replace('//', '#')
    vrscene_text = vrscene_text.replace('@', '_PYVRSCENE_AT_CHAR_')
    vrscene_text = vrscene_text.replace('|', '_PYVRSCENE_PIPE_CHAR_')
    vrscene_text = vrscene_text.replace('::', '.')
    vrscene_text = vrscene_text.replace(';', ',')
    plugin_names = {}  
    vrscene_text = _plugin_convert(vrscene_text, plugin_names)

    # Add ParserPluginDeclarations
    lines = ['','# This file was generated to load the vrscene:','# '+scene_path,'', '']
    lines += ['', '']
    lines.extend(
        [ 
        '%s = ParserPluginDeclaration(%r)'%(variable_name, plugin_name) 
        for variable_name, plugin_name in plugin_names.iteritems() ]
    )
    lines += ['', '']
    vrscene_text = '\n'.join(lines)+vrscene_text

    lines = ['','ParserPluginDeclaration.resolve_scene(scene)', '']
    vrscene_text += '\n'.join(lines)

    if _SAVE_TMP_PY_FILE:
        pyvrscene_path = os.path.normpath(
            os.path.join(
                scene_path, '..', '_tmp_'+os.path.splitext(os.path.basename(scene_path))[0]+'.py'
            )
        )
        print('Saving tmp py file:', pyvrscene_path)
        with open(pyvrscene_path, 'w') as fh:
            fh.write(vrscene_text)

    scene = Scene()
    exec_context = {
        'ParserPluginDeclaration': ParserPluginDeclaration,
        'scene':scene,
    }
    for name in dir(plugins):
        exec_context[name] = getattr(plugins, name)
    for name in dir(values):
        exec_context[name] = getattr(values, name)
    eval_start_t = time.time()
    _do_exec(vrscene_text, exec_context, True)

    t = time.time()
    print('Loaded %i plugins in %.02f" (eval time: %.02f")'%(len(scene), t-start_t, t-eval_start_t))
    return scene

def _create_plugin_class(plugin_class_name):
    from ._plugin_wrapper import _VrayPluginWrapper
    code = 'class %s(_VrayPluginWrapper): pass'%(plugin_class_name,)
    ctx = {'_VrayPluginWrapper':_VrayPluginWrapper}
    exec(code, ctx)
    return ctx[plugin_class_name]
    
def _do_exec(vrscene_text, exec_context, allow_missing_plugin_type=False):

    try:
        exec(vrscene_text, exec_context)
    except NameError, err:
        if allow_missing_plugin_type:
            name = str(err)[6:].split("'")[0]
            print('class '+name+'(_VrayPluginWrapper): pass')
            plugin_class = _create_plugin_class(name)
            exec_context[name] = plugin_class
            _do_exec(vrscene_text, exec_context, allow_missing_plugin_type)
        else:
            raise


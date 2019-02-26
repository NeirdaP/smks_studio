from vrak.entities._base_entities import Render, Shader, Param

from vrak.entities.vrak_entities.factory import VRAKRenderFactory, VRAKToolsFactory


class VRSceneObjectBase(object):
    def __init__(self):
        self._plugin = None
    
    def _create_plugin(self, prefix, vray):
        raise NotImplementedError
    
    def plugin(self, prefix, vray):
        if self._plugin is not None:
            return self._plugin
        self._plugin = self._create_plugin(prefix, vray)
        return self._plugin


class VRSceneObjectOutput(VRSceneObjectBase):
    def __init__(self, scene_object, output_name):
        super(VRSceneObjectOutput, self).__init__()
        self.scene_object = scene_object
        self.output_name = output_name
    
    def _create_plugin(self, prefix, vray):
        ref_plugin = self.scene_object.plugin(prefix, vray)
        return ref_plugin.output(self.output_name)


class VRSceneObject(VRSceneObjectBase):

    def __init__(self, scene, plugin_type, plugin_name, **params):
        super(VRSceneObject, self).__init__()
        self.scene = scene
        self.scene._objects[plugin_name] = self

        self.plugin_type = plugin_type
        self.plugin_name = plugin_name
        self._plugin = None
        self._params = {}
        self.set(**params)

    def set(self, **params):
        self._params.update(params)

    def __getitem__(self, output_name):
        return VRSceneObjectOutput(self, output_name)
    
    def _create_plugin(self, prefix, vray):
        
        def to_vray(v):
            if isinstance(v, VRSceneObjectBase):
                v = v.plugin(prefix, vray)
            elif isinstance(v, list):
                v = [ to_vray(i) for i in v ]
            elif isinstance(v, unicode):
                v = str(v) # vray cant handle unicode :/
            return v

        # Convert to vray value so that dependent plugins are created first:
        vray_params = {}
        for k, v in self._params.items():
            vray_params[k] = to_vray(v)
        
        plugin = vray.utils.create(self.plugin_type, prefix+'_'+self.plugin_name)
        for k, v in vray_params.items():
            plugin.set(k, v)
        
        return plugin 


class VRScene(object):
    @classmethod
    def from_script(cls, script):
        context = {
            cls.__name__: cls,
            'VRSceneObject': VRSceneObject,
            'VRSceneObjectOutput':VRSceneObjectOutput,
            'scene': None
        }
        try:
            exec(script, context, context)
        except:
            print('VRScene.from_script Error:')
            import traceback
            traceback.print_exc()
            raise

        scene = context['scene']
        if not scene:
            raise Exception('No scene found in script! (you must define a "scene" variable name)')
        return scene
    
    def __init__(self, vray=None):
        super(VRScene, self).__init__()
        self._objects = {} # plugin name to plugin
        if vray:
            self.vray = vray
        else:
            try:
                import vray
            except ImportError:
                self.vray = None
            else:
                self.vray = vray
    
    def import_plugin(self, vray, plugin):
        try:
            return self[plugin.name()]
        except KeyError:
            pass

        # This registers o in self._objects
        o = VRSceneObject(self, plugin.type(), plugin.name())
        
        def value_to_object(value):
            if isinstance(value, vray.plugin.Plugin):
                value = self.import_plugin(vray, value)
            elif isinstance(value, vray.pluginoutput.PluginOutput):
                ref = self.import_plugin(vray, value.plugin)
                value = ref[value.param]
            elif isinstance(value, list):
                value = [ value_to_object(i) for i in value ]
            return value
        
        params = {}
        for name, value in plugin.params(getValues=True).items():
            params[name] = value_to_object(value)
        o.set(**params)
        return o
    
    def __getitem__(self, name):
        return self._objects[name]
        
    def to_script(self, indent=0):
        def value_to_script(p_value):
            if isinstance(p_value, VRSceneObject):
                p_value_repr = 'scene[%r]'%(p_value.plugin_name,)
            elif isinstance(p_value, VRSceneObjectOutput):
                p_value_repr = 'scene[%r][%r]'%(p_value.scene_object.plugin_name, p_value.output_name)
            elif isinstance(p_value, list):
                # ugly:
                p_value_repr = '['+', '.join(value_to_script(i).strip('"\'') for i in p_value)+']'
            else:
                try:
                    module = p_value.__module__
                except AttributeError:
                    p_value_repr = repr(p_value)
                else:
                    if module.startswith('vray.'):
                        p_value_repr = '%s.%r'%(module, p_value)
                    else:
                        p_value_repr = repr(p_value)
            return p_value_repr
    
        script = []
        istr = indent * '    '
        script += [istr+'scene = %s()'%(self.__class__.__name__,)]
        script += ['']
        script += [istr+'#--- Declaration']
        for name in sorted(self._objects.keys()):
            script += [istr+'VRSceneObject(scene, %r, %r)'%(self._objects[name].plugin_type, name)]
        script += ['']
        script += [istr+'#--- Configuration']
        for name in sorted(self._objects.keys()):
            o = self._objects[name]
            script += [istr+'scene[%r].set('%(name,)]
            for p_name in sorted(o._params.keys()):
                p_value = o._params[p_name]
                p_value_repr = value_to_script(p_value)
                script += [istr+'    %s=%s,'%(p_name, p_value_repr)]
            script += [istr+')']
        script += ['']
        return '\n'.join(script)

class Exporter(Render):
    
    def _print_vray_plugin(self, vray, plugin, indent=0):
        print(indent*'----'+'>'+plugin.name()+'('+plugin.type()+')')
        for k, v in plugin.params(getValues=True).items():
            if isinstance(v, vray.plugin.Plugin):
                print(indent*'    '+'  '+k+': ---->'+v.name())
                self._print_vray_plugin(vray, v, indent+1)
            elif isinstance(v, vray.pluginoutput.PluginOutput):
                print(indent*'    '+'  '+k+': ---->'+v.plugin.name()+'::'+v.param)
                self._print_vray_plugin(vray, v.plugin, indent+1)
            else:
                print(indent*'    '+'  '+k+':'+repr(v))

@VRAKRenderFactory.register
class ExportMaterial(Exporter):
    material_name = Param()
    
    def cook(self, exec_context):
        vray = exec_context.get_vray()

        material_name = str(self.material_name)
        with exec_context.log_section('Exporting Material %r', material_name):
            material = vray.utils.exportMaterial(material_name)
            self._print_vray_plugin(vray, material)
            
        with exec_context.log_section('Converting Material to python script'):
            scene = VRScene()
            scene.import_plugin(vray, material)
            exec_context.log('\n%s', scene.to_script())
                        
@VRAKRenderFactory.register
class ExportTexture(Exporter):
    texture_name = Param()
                    
    def cook(self, exec_context):
        vray = exec_context.get_vray()
        
        texture_name = str(self.texture_name)
        with exec_context.log_section('Exporting Texture %r', texture_name):
            texture = vray.utils.exportTexture(texture_name)
            self._print_vray_plugin(vray, texture)
            
        with exec_context.log_section('Converting Texture to python script'):
            scene = VRScene()
            scene.import_plugin(vray, texture)
            exec_context.log('\n%s', scene.to_script())

@VRAKToolsFactory.register
class PythonShader(Shader):
    scene_script = Param()
    material_name = Param()
    texture_name = Param()
    
    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_scene(self, vray):
        script = self.scene_script
        scene = VRScene.from_script(script)
        return scene
    
    def _get_plugin(self, cook_context, name):
        if self._vrscene is None:
            with cook_context.log_section('Create Python VRay Scene %r', self.eid):
                self._vrscene = self._create_scene(cook_context.get_vray())
        try:
            plugin = self._vrscene[name].plugin(self.eid.replace('/', '__'), cook_context.get_vray())
        except KeyError:
            raise KeyError('Unknown plugin %r in %r'%(name, self.eid))
        return plugin

    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, self.material_name)

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, self.texture_name)

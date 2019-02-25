import os

from slop.app.input import Input

from slop.edk import Entity as _Entity
from slop.edk import Param, ChoiceParam, BoolParam  # used by modules importing this one.

from .value_types import File


def etype(klass):
    klass.etype = klass
    return klass


class FileParam(Param):

    def __init__(self, default=None, enabled=True):
        if default is None or isinstance(default, basestring):
            default = File(default)
        super(FileParam, self).__init__(default, enabled)

    def validate_value(self, value):
        if value is None or isinstance(value, basestring):
            value = File(value)
        return value

@etype
class VRAKEntity(_Entity):

    class ExecContext(_Entity.ExecContext):
        _MAYA = None
        _VRAY = None

        def __init__(self, app):
            super(Executable.ExecContext, self).__init__(app)
            # This is ugly but hey... I'm alone on this one :P
            from ..scene import Scene
            self.scene = Scene.get()
        
        @classmethod
        def get_maya(cls):
            if cls._MAYA is not None:
                return cls._MAYA
            
            try:
                import maya
            except ImportError:
                import traceback
                traceback.print_exc()
                raise Exception('You must be in Maya to access the maya package')
            else:
                cls._MAYA = maya
                import maya.cmds
                import maya.mel
                
            return maya
        
        @classmethod
        def get_vray(cls):
            if cls._VRAY is not None:
                return cls._VRAY
            
            try:
                import vray
                import vray.utils
                import vray.transform
            except ImportError:
                import traceback
                traceback.print_exc()
                raise Exception('You must be in Maya to use this.')
            else:
                cls._VRAY = vray
                
            return vray

        def build_all_entities(self):
            '''
            Ensure all entities are built.
            '''
            import time
            start_t = time.time()
    
            print('Building All SLOP Entities')
            self.app.session().stage().scene().build_all_entities()
            print('SLOP Entities built in %s seconds'%(time.time()-start_t,))
            
            
    def __init__(self, eid, **param_values):
        super(VRAKEntity, self).__init__(eid, **param_values)
        # FIXEME: this should not be needed anymore: (we should use the slop scene directly to
        # access the entities, and the exec_context to access methods)
        self._scene = None

    @classmethod
    def maya_exec_name(cls, method):
        try:
            import maya.cmds
        except ImportError:
            pass
        else:
            cls.exec_name(method)
        return method

    def _after_scene_set(self):
        '''
        Called after the entity is correctly registered in the scene (self._scene is not None anymore)
        '''
        pass
    
    def get_entity_from_path(self, app, path):
        if path.startswith('.'):
            path = os.path.normpath(self.eid+'/'+path).replace('\\', '/')
        return app.session().stage().scene().get(path, auto_create=False).entity()

    def forget(self):
        super(VRAKEntity, self).forget() # you never know...
        if self._scene is not None:
            self._scene.forget_entity(self.eid)
  
    def get_report(self, app):
        ret = super(VRAKEntity, self).get_report(app)
        ret += '<b>etype:</b> %s<br>'%(self.etype.__name__,)
        return ret

    def _get_id_for_pattern(self):
        chunks = self.eid.split('/')
        for chunk in chunks:
            if chunk.startswith('id') and chunk[2:].isdigit():
                return chunk
        return 'id*'
                
    def _get_patterns(self, string):
        '''
        Returns a list of string usable as wildcard patterns.
        '''
        # nb: we MUST cast to str because vray.utils does not support unicode :/
        patterns = str(string).strip()

        if '<id>' in patterns:
            #TODO: ain't that obsolet???
            asset_id = self._get_id_for_pattern()
            patterns = patterns.replace('<id>', asset_id)
        
        
        return [ i.strip() for i in patterns.split(' ') ]

#    def _get_asset_patterns(self, asset_name, ids, shape_patterns):
#        '''
#        Returns a list of strings usable as wildcard patterns matching
#        asset shapes.
#        Arguments:
#            asset_name:      The name of the asset (no WildCard here!)
#            ids:             A sting showing an it, an int, or a list of those.
#                             If possible, the given value will be evaluated first.
#            shape_patterns:  One or more space separated wildcard patterns matching
#                             the shape inside the asset.
#        '''
#        try:
#            ids = [ id for id in ids.evaluated() ]
#        except:
#            ids = [ids]
#        patterns = []
#        shape_patterns = self._get_patterns(shape_patterns)
#        for id in ids:
#            for shape_pattern in shape_patterns:
#                patterns.append('*__'+asset_name+'_For_Cooked_id'+str(id)+'__'+shape_pattern+'@node')
#        return patterns
        
    def pre_cook(self, cook_context):
        pass
    
    def cook(self, cook_context):
        pass
    
    def post_cook(self, cook_context):
        pass
            
        
@etype
class Geom(VRAKEntity):
    pass

@etype
class Light(VRAKEntity):

    def apply_gizmo_before_render(self, cook_context):
        try:
            self._gizmo.pre_cook(cook_context)
        except AttributeError:
            pass
        raise NotImplementedError

@etype
class Gizmo(VRAKEntity):
    pass


class TargetingEntity(object):

    def __init__(self):
        super(TargetingEntity, self).__init__()

    def create_selector(self, exec_context):
        with exec_context.log_section('Creating Selector'):
            app = exec_context.app
            path = self.eid  # should be in VRAKEntity

            inputs = Input('Create Selector')
            inputs.add_field('Selector patterns', 'str', '*')
            inputs.add_button('Create and Connect', 1)
            inputs.add_button('Cancel', 0)
            inputs = exec_context.get_inputs(inputs)
            if not inputs.result:
                return
            targets = inputs.get_value('Selector patterns')
            parent_path, name = path.rsplit('/', 1)

            # Create the ShaderAssign and the Selector:
            assigner = self._create_selector(app, path, targets)

            # Connect the shader with the ShaderAssign
            app.cmds.ctrl.opinions.refresh(assigner, [path, assigner])
            app.cmds.ctrl.scenes.refresh(assigner, [path, assigner])

    def _create_selector(self, app, path, targets):
        """
        Create and return a new Assigner or Selector into path and targeting targets
        """
        raise NotImplementedError()


class EntityWithTargets(TargetingEntity):

    def _create_selector(self, app, path, targets):
        parent_path, name = self.eid.rsplit('/', 1)
        selector_path = '/'.join((path, name + 'Selector'))
        app.cmds.item.change_kind(selector_path, [], None, 'Selector_V2')
        app.cmds.item.set_properties(selector_path, [], patterns=targets)
        app.cmds.item.set_properties(self.eid, [],
                                     targets='@./' + os.path.relpath(selector_path, self.eid).replace('\\', '/'))
        return selector_path


@etype
class Shader(VRAKEntity, TargetingEntity):

    def get_texture_plugin(self):
        return 'PLUGIN???'

    @VRAKEntity.exec_name
    def create_shading(self, exec_context):
        self.create_selector(exec_context)

    def _create_selector(self, app, path, targets):
        parent_path, name = self.eid.rsplit('/', 1)
        if path == self.eid:
            path = parent_path
        assigner = '/'.join((path, name + 'Assign'))
        selector_path = '/'.join((assigner, name + 'Selector'))
        app.cmds.item.change_kind(assigner, [], None, 'ShaderAssign')
        app.cmds.item.change_kind(selector_path, [], None, 'Selector_V2')
        app.cmds.item.set_properties(selector_path, [], patterns=targets)
        app.cmds.item.set_properties(assigner, [],
                                     targets='@./' + os.path.relpath(selector_path, assigner).replace('\\', '/'),
                                     shader=os.path.relpath(self.eid, assigner).replace('\\', '/'))
        return assigner


class GeomWithTargets(Geom, EntityWithTargets):

    @VRAKEntity.exec_name
    def create_selector(self, exec_context):
        super(GeomWithTargets, self).create_selector(exec_context)

@etype
class Settings(VRAKEntity):
    pass

@etype
class Executable(VRAKEntity):
    pass

    
@etype
class Render(Executable):
    
    def _get_camera(self):
        return "" # Empty string will use the default camera (which does not always work...)
    
    def _configure_and_launch_maya_render(self, exec_context, run_render=True):
        maya = exec_context.get_maya()
        h = maya.cmds.getAttr("defaultResolution.height")
        w = maya.cmds.getAttr("defaultResolution.width")

        print("--> CONFIGURE VRAY")
        try:
            vray_settings_nodes = maya.cmds.ls(type='VRaySettingsNode')
            if vray_settings_nodes:
                name = sorted(vray_settings_nodes)[-1]
            else:
                name = maya.cmds.createNode('VRaySettingsNode', name='vraySettings')
                maya.cmds.setAttr("defaultRenderGlobals.ren", 'vray', type='string')
                maya.cmds.setAttr(name+".height", h)
                maya.cmds.setAttr(name+".width", w)

            maya.cmds.setAttr(
                name+'.postTranslatePython', 
                'import vrak.scene; vrak.scene.Scene.get().cook(%r)'%(self.eid,), 
                type='string'
            )
            # Update ui can be done in mel: scrollField -edit -text "blabla" vrayPostTranslatePythonCallbackControl;
            # or in python:
            #if control( "vrayPostTranslatePythonCallbackControl", query=True, ex = True):
            #    scrollField("vrayPostTranslatePythonCallbackControl", edit = True, text = toAdd)

        except Exception as err:
            raise Exception('Error while configuring maya for entity execution:\n%s\n\n(Did you set VRAY as Renderer?)'%(err,))

        else:
            render_params = self.get_user_params()
            print ("--> CONFIGURE RENDER", render_params)
            if render_params.get('USE_VRAY_FRAME_BUFFER', False):
                print ('USING VRAY FRAME BUFFER')
                maya.cmds.setAttr(name+'.vfbOn', 1)
            if render_params.get('CONVERT_TO_SRGB', False):
                print('USING sRGB ON')
                maya.cmds.setAttr(name+'.sRGBOn', 1)
            if render_params.get('USE_YETI', False):
                print('Using Yeti')
                try:
                    maya.cmds.loadPlugin('pgYetiMaya.mll')
                    maya.cmds.loadPlugin('pgYetiVRayMaya.mll')
                    maya.mel.eval('source pgYeti;')
                except Exception as e:
                    print e
                maya.mel.eval('pgYetiVRayPreRender')
                #maya.mel.eval('pgYetiMentalRayPreRender')
            #Max add glm prerender
            if render_params.get('USE_GLM', False):
                print 'Using Golaem'
                try:
                    maya.cmds.loadPlugin('glmCrowd.mll')
                except Exception, e:
                    print e
                maya.mel.eval('glmRenderCallback("PreRender")')

            default_lighting = render_params.get('DEFAULT_LIGHTING', None)
            if default_lighting is not None:
                print('USING DEFAULT_LIGHTING:', default_lighting)
                maya.cmds.setAttr(name+'.globopt_light_doDefaultLights', default_lighting and 1 or 0)
        
        if run_render:
            #maya.mel.eval('RenderIntoNewWindow')
            camera = self._get_camera()
            if camera:
                cmd = 'renderWindowRenderCamera("render", "", "%s")'%(self._get_camera(),)
            else:
                cmd = 'RenderIntoNewWindow'
            #print '----MEL EVAL:', cmd
            maya.mel.eval(cmd)

    @Executable.exec_name
    def install(self, exec_context):
        exec_context.log('Installing VRAK Render for entity %r.', self.eid)
        exec_context.build_all_entities()
        self._configure_and_launch_maya_render(exec_context, run_render=False)
        
    @Executable.exec_name
    def render(self, exec_context):
        exec_context.log('Initializing Execution for entity %r.', self.eid)
        exec_context.build_all_entities()
        self._configure_and_launch_maya_render(exec_context)
    
    def get_report(self, app):
        report = super(Render, self).get_report(app)
        doc = '''
Magic Extra Parameters you can use on the Renderers:
    USE_VRAY_FRAME_BUFFER: force vray settings "Use V-Ray VFB" if True
    CONVERT_TO_SRGB: force vray settings "Convert image to sRGB for RenderView" if True
    DEFAULT_LIGHTING : if set, forces the vray settings 'Default lights' 
    USE_YETI : if set to true, yeti will work. 
    '''

        report += '<pre>'+doc+'</pre>'
        return report
      
@etype
class Util(VRAKEntity):
    pass


class UtilWithTargets(Util, EntityWithTargets):

    @VRAKEntity.exec_name
    def create_selector(self, exec_context):
        super(UtilWithTargets, self).create_selector(exec_context)

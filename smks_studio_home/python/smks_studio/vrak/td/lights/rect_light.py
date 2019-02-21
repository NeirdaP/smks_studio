'''



'''

from vrak.entities._base_entities import Light, Param
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector

from vrak.entities.vrak_entities.gizmo import TransformGizmo
from vrak.entities.vrak_entities.shadnet.bitmap_tex import SN_BitmapTex
from vrak.entities.vrak_entities.shadnet._sn_entity import VRScene
from .lights import vrakRecLightAttrDict

class RectLightGizmo(TransformGizmo):

    def _create_maya_gizmo(self, exec_context, gizmo_name):
        maya = exec_context.get_maya()

        # Fuck maya: shadingNode command has a "name" arg but maya does not use it...
        name = maya.cmds.shadingNode('VRayLightRectShape', name=gizmo_name, asLight=True)
        if name != gizmo_name:
            # this would not set the requested name if not free, and would not complain :'(
            # but we are sure the gizmo does not exists so... fuck maya!
            maya.cmds.rename(name, gizmo_name)

    def get_gizmo_name(self, exec_context):
        gizmo_name = self._maya_gizmo_name()
        return gizmo_name

    def apply_from_maya(self, exec_context):
        gizmo_name = self._maya_gizmo_name()
        self._ensure_exists_in_maya(exec_context, gizmo_name)

        maya = exec_context.get_maya()
        try:
            maya_matrix = maya.cmds.xform(gizmo_name, q=True, m=True, ws=True)
        except ValueError:
            raise Exception('Fuck maya, could not run "maya.cmds.xform(%r)"' % (gizmo_name,))

        vrak_transform = self.maya_matrix_to_vrak_transform(maya_matrix)
        self._apply_to_entity(exec_context, **{self.param_name: vrak_transform})
        return gizmo_name

class TD_RectLight(Light):
    affectDiffuse = Param(1)
    affectReflections = Param(1)
    affectSpecular = Param(1)
    bumped_below_surface_check = Param(1)
    causticMult = Param(1.0)
    causticSubdivs = Param(1000)
    channels = Param([])
    channels_diffuse = Param([])
    channels_raw = Param([])
    channels_specular = Param([])
    color = Param(AColor(1.000000, 1.000000, 1.000000, 1.000000))
    color_tex = Param(None)
    cutoffThreshold = Param(0.0010000000474974513)
    diffuseMult = Param(1.0)
    diffuse_contribution = Param(1.0)
    directional = Param(0.0)
    doubleSided = Param(0)
    enabled = Param(True)
    ignoreLightNormals = Param(1)
    intensity = Param(30.0)
    intensity_tex = Param(None)
    invisible = Param(0)
    lightPortal = Param(0)
    noDecay = Param(0)
    nsamples = Param(1)
    objectID = Param(0)
    photonSubdivs = Param(500)
    # rect_tex = Param(Color(1.000000, 1.000000, 1.000000))
    shadowBias = Param(0.019999999552965164)
    shadowColor = Param(AColor(0.000000, 0.000000, 0.000000, 1.000000))
    shadowColor_tex = Param(None)
    shadows = Param(1)
    specular_contribution = Param(1.0)
    storeWithIrradianceMap = Param(0)
    subdivs = Param(8)
    tex_adaptive = Param(1.0)
    tex_resolution = Param(512)
    transform = Param(Transform(Matrix(Vector(1.000000, 0.000000, -0.000000), Vector(-0.000000, 0.620765, -0.783997), Vector(0.000000, 0.783997, 0.620765)), Vector(0.000000, 2.622717, 0.000000)))
    u_size = Param(1.0)
    units = Param(0)
    use_global_light_level = Param(None)
    use_rect_tex = Param(0)
    v_size = Param(1.0)
    filename = Param(None)

    def __init__(self, eid, **param_values):
        super(TD_RectLight, self).__init__(eid, **param_values)
        self._gizmo = RectLightGizmo(self)

    def _apply_params_from_maya(self, exec_context, gizmo_name):        #from maya to vrak
        import maya.cmds
        light_maya = maya.cmds.ls('*%s*'%(gizmo_name,))
        if len(light_maya) > 0:
            for vparam, mparam in vrakRecLightAttrDict.iteritems():
                value = maya.cmds.getAttr(light_maya[0] + '.' + mparam)
                if vparam in ("color", "shadowColor"):
                    value = AColor(Color(*value[0]), 1.0)
                self._gizmo._apply_to_entity(exec_context, **{vparam: value})


    def _apply_params_to_maya(self, exec_context, gizmo_name):          #from vrak to maya
        import maya.cmds
        light_maya = self._gizmo.get_gizmo_name(exec_context)
        vrakparams = self.get_params()
        for vparam , mparam in vrakRecLightAttrDict.items():
            vrk = vrakparams.get(str(vparam),None)
            if vparam in ("color", "shadowColor"):
                #print 'value raw to vray :', vrk.to_vray()
                rgb = vrk.to_vray().color
                red = rgb.r
                green = rgb.g
                blue = rgb.b
                # print dir(rgb)
                #print 'rgb = %f %f %f alpha = %f' % (red, green, blue, alpha)
                print (str(light_maya) + '.' + mparam, red, green, blue)
                maya.cmds.setAttr(str(light_maya) + '.' + mparam, red, green, blue, type="double3")

            else :
                maya.cmds.setAttr(str(light_maya) + '.' + mparam, vrk)
                print "param applied"





            # print light_maya
            # print vrkvalue
            # print '%s.%s'%(light_maya,mparam), vrkvalue
            # if mparam in ("color", "shadowColor"):
            #     vrkvalue = AColor(Color(*vrkvalue[0]), 1.0)
            #maya.cmds.setAttr(str(light_maya) + '.' + mparam, vrkvalue)

            """print vparam
            print mparam
            print vrkparam
            print vrkvalue"""
            """value = maya.cmds.setAttr(light_maya[0] + '.' + mparam)
            if vparam in ("color", "shadowColor"):
                value = AColor(Color(*value[0]), 1.0)
            self._gizmo._apply_to_entity(exec_context, **{vparam: value})"""
        #for param_name, param_value in self.get_params().iteritems():


    @Light.exec_name
    def Show_Gizmo(self, exec_context):
        gizmo_name = self._gizmo.apply_to_maya(exec_context)
        self._apply_params_to_maya(exec_context, gizmo_name)


    @Light.exec_name
    def Apply_Gizmo(self, exec_context):
        gizmo_name = self._gizmo.apply_from_maya(exec_context)
        self._apply_params_from_maya(exec_context, gizmo_name)

    def pre_cook(self, exec_context):
        self._gizmo.pre_cook(exec_context)
        self._vrscene = None
        self._material = None
        self._texture = None

    def cook(self, cook_context):
        vray = cook_context.get_vray()
        self._vrscene = VRScene()
        self._vrscene.vray = vray
        self._vrscene.cook_context = cook_context

        name = 'VRAK_LightRectangle_'+self.eid.replace('/', '_')
        light_plugin = vray.utils.create('LightRectangle', name)
        for name, value in self.iter_params():
            try:
                value = value.to_vray()
            except AttributeError:
                pass
            cook_context.debug_log('setting %s: %r', name, value)
            if name == 'filename' and isinstance(value, basestring):
                cook_context.log('%s :%s'%(name, value))
                name = 'rect_tex'
                uv = [1,1]
                bitmap = SN_BitmapTex.create_plugin(self._vrscene, 'Default_light_bitmap', value.replace('\\', '/'), uv, 0.454, None)
                value = vray.utils.create('TexAColorOp', self.eid+'/Default_light_op')
                value.set('color_a', bitmap.plugin(self.eid, vray))
                cook_context.log('%s :%s :%s'%(name, value, bitmap.plugin(self.eid, vray)))
                light_plugin.set('use_rect_tex', 1)

            light_plugin.set(name, value)

        # We must delete the default lighting since we added one light:
        defaultLighting_list = vray.utils.findByName('defaultLighting')
        if defaultLighting_list:
            for plugin in defaultLighting_list:
                vray.utils.delete(plugin)

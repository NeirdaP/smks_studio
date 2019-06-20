
from ..._base_entities import Geom, Param, ChoiceParam
from ..factory import VRAKYetiFactory

from ...value_types import AColor, Color, Transform, Matrix, Vector

from slop.app.input import FormInput

@VRAKYetiFactory.register
class YetiFurCache(Geom):
        
    cache_path = Param()

    density = Param(1)
    length = Param(1)
    width = Param(1)
    viewport_density = Param(.1)
    #verbosity = Param(1)
    #threads = Param(0)
    #imageSearchPath = Param('')
    
    user_attribute = Param('')
    
    def __init__(self, eid, **param_values):
        super(Geom, self).__init__(eid, **param_values)
        self._SHAPE_NAMES_CACHE = None
        self._SHAPE_NAMES_CACHE_PATH = None

    def _get_pluing_name_base(self):
        return str(self.eid.replace('/', '_')) # str it to avoid unicodes from eid
    
    def get_geom_name(self):
        return self._get_pluing_name_base()+'@geometry3'
    
    def get_node_name(self):
        return self._get_pluing_name_base()+'@node'
    
    def _create_yeti(self, exec_context):
        yeti = exec_context.get_vray().utils.create('pgYetiVRay', self.get_geom_name())
        yeti.set('file', str(self.cache_path))
        yeti.set('density', self.density)
        yeti.set('length', self.length)
        yeti.set('width', self.width)
        #yeti.set('sampleGenerator=ListFloat();)
        #yeti.set('verbosity', self.verbosity)
        #yeti.set('threads', self.threads)
        #yeti.set('imageSearchPath', self.imageSearchPath)
        return yeti

    def _create_node(self, yeti, exec_context):
        node = exec_context.get_vray().utils.create('Node', self.get_node_name())
        node.set('geometry', yeti)
        node.set(
            'transform', 
            Transform(Matrix(Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1)), Vector(0, 0, 0)).to_vray()
        )
        if self.user_attribute:
            node.set('user_attributes', str(self.user_attribute))
        return node

    def pre_cook(self, exec_context):
        yeti = self._create_yeti(exec_context)
        node = self._create_node(yeti, exec_context)
        
    @Geom.exec_name
    def Load_to_maya(self, exec_context):
        maya = exec_context.get_maya()
        
        yeti_grp = 'VRAK_FUR'
        if not maya.cmds.objExists(yeti_grp):
            yeti_grp = maya.cmds.group(name=yeti_grp, w=True, em=True)
        
        my_grp = self.user_attribute or self.eid.replace('/', '_')
        final_name = 'VRAK_FUR|'+my_grp+'|'+self.eid.rsplit('/', 1)[-1]
        if not maya.cmds.objExists(final_name):
            if not maya.cmds.objExists(yeti_grp+'|'+my_grp):
                my_grp = maya.cmds.group(name=my_grp, p=yeti_grp, em=True)
            
            maya.cmds.loadPlugin('pgYetiMaya.mll')
            maya.cmds.loadPlugin('pgYetiVRayMaya.mll')
            try:
                maya.mel.eval('source pgYeti;')
            except:
                pass # there is ALWAYS an exception here :/
            
            yeti_name = self.eid.rsplit('/', 1)[-1]
            yeti_shape = maya.mel.eval('pgYetiCreate()')
            yeti_tr = maya.cmds.listRelatives(yeti_shape, parent=True, fullPath=True)[0]
            final_name = maya.cmds.rename(yeti_tr, yeti_name)
            final_name = maya.cmds.parent(final_name, my_grp)[0]
            final_name = maya.cmds.ls(final_name, l=True)[0]
            
        shape_name = final_name+'|'+final_name.rsplit('|', 1)[-1]+'Shape'
        maya.cmds.setAttr(shape_name+'.fileMode', 1)

        yeti_cache = self.cache_path
        maya.cmds.setAttr(shape_name+'.cacheFileName', yeti_cache, type='string')
        
        user_attr = self.user_attribute
        maya.cmds.vray('addAttributesFromGroup', final_name, 'vray_user_attributes', 1)
        maya.cmds.setAttr('%s.vrayUserAttributes'%(final_name,), user_attr, type="string")

        maya.cmds.setAttr(shape_name+'.renderDensity', self.density)
        maya.cmds.setAttr(shape_name+'.renderWidth', self.width)
        maya.cmds.setAttr(shape_name+'.renderLength', self.length)
        maya.cmds.setAttr(shape_name+'.viewportDensity', self.viewport_density)


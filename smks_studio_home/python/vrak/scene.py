'''


'''
import contextlib
from collections import defaultdict
import fnmatch

from .entities import _base_entities


#class XX_CookContext(objectslib):
#    def __init__(self, scene, vray, maya_cmds):
#        self._log_indent_len = 0
#        
#        self.scene = scene
#        self.vray = vray
#        self.maya_cmds = maya_cmds
#        
#    @contextlib.contextmanager
#    def log_section(self, section_title, *format):
#        self.log('#--- %s', section_title%format)
#        self._log_indent_len += 1
#        try:
#            yield
#        finally:
#            self._log_indent_len -= 1
#    
#    def log(self, text, *format):
#        print self._log_indent_len*'    ', text%format
        
def reset():
    '''
    You must call this before creating a new scene instance.
    (the scene is a singleton)
    '''
    Scene._THE_SCENE = None
    
class Scene(object):
    _THE_SCENE = None
    
    @classmethod
    def get(cls):
        '''
        Return the vrak scene (singleton), creating it if 
        needed.
        '''
        if cls._THE_SCENE is None:
            raise Exception("No VRAK Scene initialized yet")
            #cls._THE_SCENE = cls()
        return cls._THE_SCENE
    
    class EntityError(ValueError):
        pass
    
    class EntityIDAlreadyUsed(EntityError):
        def __init__(self, eid):
            super(Scene.EntityIDAlreadyUsed, self).__init__(
                'An entity with id %r already exists in the scene.'%(
                    eid
                )
            )
    
    class UnknownEntity(EntityError):
        def __init__(self, eid):
            super(Scene.UnknownEntity, self).__init__(
                'Could not find an entity with id %r'%(
                    eid
                )
            )
            
    class UnknownTypedEntity(EntityError):
        def __init__(self, etype, eid):
            super(Scene.UnknownTypedEntity, self).__init__(
                'Could not find a %r entity with id %r'%(
                    etype.__name__, eid
                )
            )
    
    class WrongEntityType(EntityError):
        def __init__(self, etype, eid, current_etype):
            super(Scene.WrongEntityType, self).__init__(
                'The entity with id %r is a %r, not a %r'%(
                    eid, current_etype.__name__, etype.__name__
                )
            )
            
    def __init__(self, app):
        if self.__class__._THE_SCENE is not None:
            raise Exception("A VRAK Scene already exists!")
        
        self._app = app
        
        self._entities = defaultdict(dict)
        self._eid_to_etype = {}
        self.gizmos = set()

        self.__class__._THE_SCENE = self
        
    def add_entity(self, entity):#type_name, name, params):
        if entity.eid in self._eid_to_etype:
            raise Exception('A entity %r already exists in the scene.'%(entity.eid,))
        if entity._scene is not None:
            raise Exception('The entity %r is already bound to the scene %r'%(entity, entity._scene))
        entity._scene = self
        self._eid_to_etype[entity.eid] = entity.etype
        self._entities[entity.etype][entity.eid] = entity
        #print '#--------- ADDED VRAK ENTITY', entity.eid, entity
        entity._after_scene_set()
        
    def get_typed_entity(self, etype, eid):
        try:
            return self._entities[etype][eid]
        except KeyError:
            try:
                current_type = self._eid_to_etype[eid]
            except:
                raise self.UnknownTypedEntity(etype, eid)
            else:
                raise self.WrongEntityType(etype, eid, current_type)
    
    def get_entity(self, eid):
        try:
            etype = self._eid_to_etype[eid]
        except KeyError:
            raise self.UnknownEntity(eid)
        return self._entities[etype][eid]
    
    def get_typed_entities(self, eid_filters, etype_filters=None):
        '''
        Returns a dict of dicts like:
            { etype: {eid: entity, eid: entity}, etype: ....}
            
        The eid_filters argument may be a filter string or a list of or'ed filter string.
        A filter string may be a path: it allows every entity under this path, or 
        a pattern that must match the entity path (eid).
        
        The etype_filters argument must be None or a list of pattern matching
        the __name__ of the entity etype.
        '''
        #print '==============================1'
        #print 'I', eid_filters
        #print 'T', etype_filters
        if eid_filters:
            if isinstance(eid_filters, basestring):
                eid_filters = [ i.strip() for i in eid_filters.split(' ') ]
            # Expand the groups in eid_filters
            must_expand = True
            while must_expand:
                must_expand = False
                for filter in list(eid_filters):
                    if filter.startswith('@'):
                        must_expand = True # in case a group is in the expanded path list
                        eid_filters.remove(filter)
                        group_name = filter[1:]
                        try:
                            item = self._app.session().stage().scene().get(group_name, auto_create=False)
                        except KeyError:
                            raise Exception(
                                'Could not resolve group ref %r in vrak.scene.get_typed_entities(%r, %r)'%(
                                    group_name, eid_filters, etype_filters
                                )
                            )
                        group = item.entity()
                        try:
                            getter = group.get_entities
                            if not callable(getter):
                                raise AttributeError
                        except AttributeError:
                            raise Exception(
                                'The ref %r does not point to a entity with a get_entities() method in vrak.scene.get_typed_entities(%r, %r)'%(
                                    group_name, eid_filters, etype_filters
                                )
                            )
                        eid_filters.extend([ e.eid for e in group.get_entities() ])
                
        #print '==============================2'
        #print 'I', eid_filters
        #print 'T', etype_filters
        entities = self._app.session().stage().scene().get_entities(eid_filters)
        
        if etype_filters is None:
            etype_filters = []
        elif isinstance(etype_filters, basestring):
            etype_filters = [etype_filters]
            
        ret = {}
        for entity in entities:
            if not isinstance(entity, _base_entities.VRAKEntity):
                #print 'get_typed_entities: SKIPPING NOT VRAK ENTITY', entity
                continue
            skip = False
            for etype_filter in etype_filters:
                if not fnmatch.fnmatch(entity.etype.__name__, etype_filter):
                    #print 'get_typed_entities: SKIPPING MATCHING ENTITY TYPE', entity.etype.__name__, etype_filter
                    skip = True
                    break
            if skip:
                continue
            try:
                ents = ret[entity.etype]
            except KeyError:
                ents = {}
                ret[entity.etype] = ents
            ents[entity.eid] = entity
        return ret
        
#    def XX_get_entity_from_path(self, path, relative_to_entity=None):
#        session = get_session()
#        if session is None:
#            raise RuntimeError('Could not find a SLOP Session.')
#        if relative_to_entity is not None and path.startswith('.'):
#                path = os.path.normpath(relative_to_entity.eid+'/'+path).replace('\\', '/')
#        return session.stage().scene().get(path, auto_create=False).entity()
        
    def forget_entity(self, eid):
        '''
        Remove the entity with the given eid from the 
        scene.
        '''
        try:
            etype = self._eid_to_etype[eid]
        except KeyError:
            raise self.UnknownEntity(eid)
        del self._eid_to_etype[eid]
        entity = self._entities[etype][eid]
        del self._entities[etype][eid]
        entity._scene = None
        #print '#--------- FORGOT VRAK ENTITY', eid, entity
    
#    def XX_sync(self):
#        '''
#        Ensure all entities are built.
#        '''
#        import time
#        start_t = time.time()
#        
#        print 'Building Slop Entities'
#        session = get_session()
#        if session is None:
#            raise RuntimeError('Could not find a SLOP Session.')
#        session.stage().scene().build_all_entities()
#        print 'Slop Entities built in %s seconds'%(time.time()-start_t,)

#    def XX_get_render_eids(self):
#        self.sync()
#        return sorted(self._entities[_base_entities.Render].keys())

    def ZZ_add_directional_light(self, name, **params):
        self._add_ent('directionalLight', name, params)

    def ZZ_add_cube(self, name, **params):
        self._add_ent('cube', name, params)

    def ZZ__set_params(self, plugin, **params):
        for k, v in params.iteritems():
            plugin.set(k, v)

    def ZZ_create_gizmo(self, name):
        ent_type = self._name_to_type.get(name)
        if ent_type is None:
            raise Exception('Unknown entity %r'%(name,))

        if ent_type == 'directionalLight':
            if name in self.gizmos and maya.cmds.ls(name):
                print('Updating Existing Gizmos')
            else:
                print('Creating gizmo for %r'%(name,))
                if not maya.cmds.ls(name):
                    default_name = maya.cmds.shadingNode('directionalLight', asLight=True)
                    if default_name != name:
                        final_name = maya.cmds.rename(default_name, name)
                        if final_name != name:
                            # name already in use, gizmo exists but not found by ls() ?!?
                            maya.cmds.delete(final_name)
                            return

                self.gizmos.add(name)

            # Configure Gizmo with current parameters
            params = self._entities[ent_type][name].get_params()
            color = params['color']
            maya.cmds.setAttr(name+".colorR", color.get(0))
            maya.cmds.setAttr(name+".colorG", color.get(1))
            maya.cmds.setAttr(name+".colorB", color.get(2))
            maya.cmds.setAttr(name+'.intensity', params.get('intensity', 1.0))
            t = params['transform']
            m = vr_tr_to_m4(t)
            maya.cmds.xform(name, m=m)

        else:
            if name in self.gizmos and maya.cmds.ls(name):
                print('Updating Existing Gizmos')
            else:
                print('Creating gizmo for %r'%(name,))
                if not maya.cmds.ls(name):
                    default_name, crap = maya.cmds.sphere()
                    if default_name != name:
                        print('renaming gizmo', default_name,  'to', name)
                        final_name = maya.cmds.rename(default_name, name)
                        if final_name != name:
                            # name already in use, gizmo exists but not found by ls() ?!?
                            maya.cmds.delete(final_name)
                            return
                self.gizmos.add(name)

            # Configure Gizmo with current parameters
            params = self._entities[ent_type][name]
            t = params['transform']
            m = vr_tr_to_m4(t)
            maya.cmds.xform(name, m=m)

    def ZZ_apply_gizmo_from_maya(self, name):
        if name not in self.gizmos:
            print('No gizmos registered for %r'%(name,))
            return

        if not maya.cmds.ls(name):
            print('Gizmo not found (deleted?)')
            self.gizmos.remove(name)
            return

        ent_type = self._name_to_type.get(name)
        if ent_type is None:
            raise Exception('Unknown entity %r'%(name,))

        if ent_type == 'directionalLight':
            print('Reading directionalLight gizmo for %r'%(name,))
            params = {}
            params['color'] = (
                maya.cmds.getAttr(name+'.colorR'),
                maya.cmds.getAttr(name+'.colorG'),
                maya.cmds.getAttr(name+'.colorB'),
            )
            params['intensity'] = maya.cmds.getAttr(name+'.intensity')
            m = maya.cmds.xform(name, q=True, m=True, ws=True )
            t = m4_to_vr_tr(m)
            params['transform'] = t

        else:
            print('Reading Default gizmo for %r'%(name,))
            params = {}
            m = maya.cmds.xform(name, q=True, m=True, ws=True )
            t = m4_to_vr_tr(m)
            params['transform'] = t

        print('---- Updating Ent:')
        print(self._entities[ent_type][name])
        print('---- To:')
        print(params)
        self._entities[ent_type][name].update(params)

    def ZZ_apply_gizmo_from_vray(self, name):
        ent_type = self._name_to_type[name]

        if ent_type == 'directionalLight':
            plugins = findByName(name+'Shape')
            if not plugins:
                print('    Gizmo not found, removing it.')
                self.gizmos.remove(name)
                return
            print('    Update Scene directionalLight %r from vray plugin.'%(name,))

            pnames = ('color', 'intensity', 'transform')
            params = plugins[0].params(getValues=True)
            params = [ (pname, params[pname]) for pname in pnames ]

        else:
            plugins = findByName(name+'Shape@node')
            if not plugins:
                print('    Gizmo not found, removing it.')
                self.gizmos.remove(name)
                return
            print('    Update Scene Ent %r from vray plugin.'%(name,))

            params = {'transform': plugins[0].get('transform')}

        print('-----> got from vray:')
        for p in params:
            print(p, '->', params[p])
        self._entities[ent_type][name].update(params)

    def cook(self, render_eid=None):
        render = self.get_entity(render_eid)
        render.execute(self._app, 'cook')


def print_m4(m4):
    m4 = [ ('%7.4f'%i) for i in m4]
    print(m4[:4])
    print(m4[4:8])
    print(m4[8:12])
    print(m4[12:16])

def print_vr_tr(tr):
    print(tr.m)
    print(tr.offs)

def m4_to_vr_tr(m):
    if 0:
        return Transform(
            Matrix(
                Vector(m[0], m[4], m[8]),
                Vector(m[1], m[5], m[9]),
                Vector(m[2], m[6], m[10]),
            ),
            Vector(m[12], m[13], m[14]),
        )
    return Transform(
        Matrix(
            Vector(m[0], m[1], m[2]),
            Vector(m[4], m[5], m[6]),
            Vector(m[8], m[9], m[10]),
        ),
        Vector(m[12], m[13], m[14]),
    )

def vr_tr_to_m4(t):
    m = t.m
    v = t.offs

    matrix = [
         m[0][0], m[0][1], m[0][2], 0.0,
         m[1][0], m[1][1], m[1][2], 0.0,
         m[2][0], m[2][1], m[2][2], 0.0,
        ]+[v.x, v.y, v.z, 1.0]

    return matrix

    matrix = [
         m[0][0], m[1][0], m[2][0], 0.0,
         m[0][1], m[1][1], m[2][1], 0.0,
         m[0][2], m[1][2], m[2][2], 0.0,
        ]+[v.x, v.y, v.z, 1.0]
    return matrix

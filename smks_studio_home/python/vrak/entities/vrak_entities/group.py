'''


'''
from collections import defaultdict

from .._base_entities import VRAKEntity, etype
from .._base_entities import Param, ChoiceParam, BoolParam

from .factory import VRAKToolsFactory

@VRAKToolsFactory.register
@etype
class Group(VRAKEntity):
    '''
    Defines a group containing all the entities set in the 'entities' param.
    The param may contain None or a coma separated list of:
        pattern:        the path of the entity (its id) must match the pattern.
        path:           the entity must be under this path.
        @group_path:    the entities of the given Group.
        None:           all the entities in the scene are selected
    
    The 'etype_filters' parameter can restrict the type of entities contained by the Group.
    As for the 'entities' param, its may contains None or a coma separated list of: 
        None:       All etype are accepted
        pattern:    The etype string representation must match the pattern
    (You can find out the etype of an entity by reading its report)
    
    Additionally to the entities selected by the 'entities' param, all Groups 
    under the group affect it.
    The sub-groups 'composition_mode' defines how it content affects the parent Group:
        Add:       the result is the union of the two groups.
        Remove:    the entities in the group are excluded from the parent group entities. 
    '''
    entities = Param(None)
    etype_filters = Param(None)
    
    composition_mode = ChoiceParam(['Remove', 'Add'], 'Add')
    
    def compose_to(self, entities):
        local_entities = self._get_entities()
        if self.composition_mode == 'Add':
            for ent in local_entities:
                if ent not in entities:
                    # Avoid duplicated, but keep order:
                    entities.extend(local_entities)
        else:
            for ent in local_entities:
                try:
                    entities.remove(ent)
                except ValueError:
                    pass
        
    def _get_entities(self):
        '''
        Returns a list of all entities directly selected by this group.
        ''' 
        entities = self.entities
        if not entities:
            return []
        typed_ent_lists = self._scene.get_typed_entities(entities, self.etype_filters)
        ret = []
        for etype, path_to_ent in typed_ent_lists.iteritems():
            for ent in path_to_ent.values():
                # Avoid duplicated, but keep order:
                if ent not in ret:
                    ret.append(ent)
        return ret
    
    def get_entities(self): 
        '''
        Returns a list of all entities directly or indirectly selected by this group.
        ''' 
        entities = self._get_entities()

        typed_ent_lists = self._scene.get_typed_entities(self.eid, [self.etype.__name__])
        for etype, path_to_ent in typed_ent_lists.iteritems():
            for group in path_to_ent.values():
                group.compose_to(entities)
        return entities

    def get_report(self, app):
        ret = super(Group, self).get_report(app)

        entities = self.get_entities()
        ret += '<h2>%d Entities in this Group:</h2><ul>\n'%(len(entities),)
        
        group_by_etype = defaultdict(dict)
        for ent in entities:
            group_by_etype[ent.etype][ent.eid] = ent
        for etype, entities in group_by_etype.items():
            ret += '<li>%s: <ul>%s</ul></li>'%(etype.__name__, '\n'.join([ '<li>%s</li>'%(i,) for i in sorted(entities.keys()) ]))
        ret += '</ul>\n' 
        return ret

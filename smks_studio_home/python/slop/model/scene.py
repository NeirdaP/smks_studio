'''



'''

import os
import fnmatch

from . import visitors

class Item(object):

    def __init__(self, scene, path):
        self._scene = scene

        parent_path, name = os.path.split(path)
        if name:
            self._parent = scene.get(parent_path)
        else:
            self._parent = None

        self._path = path
        self._name = name
        self._children = {}

        self._selected_variants_cache = {} # no sure it's useful...
        self._used_opinions = []
        self._opinions = []

        self._variant_to_metadata_opinions = {}
        self._metadata = None
        
        self._variant_to_property_opinions = {}
        self._properties = None

        if self._parent is not None:
            self._parent._add_child(self)

        self._scene._add_item(self)

        self._entity = None
        
    def _add_child(self, item):
        path = item.path()
        if path in self._children:
            raise Exception('Child %r already known.'%(path,))

        self._children[path] = item

    def scene(self):
        return self._scene

    def is_root(self):
        return self._parent is None
        
    def path(self):
        return self._path

    def name(self):
        return self._name

    def children_paths(self):
        return sorted(self._children.keys())

    def add_opinion(self, variant_infos, strength, opinion):
        '''
        The variant_infos must be the list of the path and variants containing
        this opinion.
        Something like:
            (
                (item_path, variant_set_name), variant_name),
                (item_path, variant_set_name), variant_name),
                ...
            )

        '''
        if opinion.is_metadata():
            self._add_metadata_opinion(variant_infos, strength, opinion)
        else:
            self._add_property_opinion(variant_infos, strength, opinion)
        
        opinion.add_affected_item(self)
        self._opinions.append((strength, opinion))
            
    def _add_metadata_opinion(self, variant_infos, strength, opinion):
        try:
            l = self._variant_to_metadata_opinions[variant_infos]
        except KeyError:
            l = [(strength, opinion)]
            self._variant_to_metadata_opinions[variant_infos] = l
        else:
            l.append((strength, opinion))

    def _get_selected_variant_at(self, path, variant_set_name):
        try:
            return self._selected_variants_cache[(path, variant_set_name)]
        except KeyError:
            item = self._scene.get(path)
            selected = item.get_selected_variant(variant_set_name)
            self._selected_variants_cache[(path, variant_set_name)] = selected
            return selected
        
    def metadata(self):
        if self._metadata is None:
            self._metadata = {}
            to_apply = []
            #variants = self.get_selected_variant_path()
            for variant_infos, strengthened_opinions in self._variant_to_metadata_opinions.iteritems():
                skiped = False
                if variant_infos:
                    for (path, set_name), name in variant_infos:
                        selected = self._get_selected_variant_at(path, set_name)
                        if selected != name:
                            # Not the variant containing this opinion
                            skiped = True
                            break
                if skiped:
                    continue
                to_apply.extend(strengthened_opinions)
                
            for _strength, opinion in sorted(to_apply):
                opinion.apply_on(self._metadata)
                self._used_opinions.append(opinion)
                    
        return self._metadata

    def _add_property_opinion(self, variant_infos, strength, opinion):
        try:
            l = self._variant_to_property_opinions[variant_infos]
        except KeyError:
            l = [(strength, opinion)]
            self._variant_to_property_opinions[variant_infos] = l
        else:
            l.append((strength, opinion))
        
    def properties(self):
        if self._properties is None:
            self._properties = {}
            to_apply = []
            #variants = self.get_selected_variant_path()
            for variant_infos, strengthened_opinions in self._variant_to_property_opinions.iteritems():
                skiped = False
                if variant_infos:
                    for (path, set_name), name in variant_infos:
                        selected = self._get_selected_variant_at(path, set_name)
                        if selected != name:
                            # Not the variant containing this opinion
                            skiped = True
                            break
                if skiped:
                    continue
                to_apply.extend(strengthened_opinions)

            for _strength, opinion in sorted(to_apply):
                opinion.apply_on(self._properties)
                self._used_opinions.append(opinion)

        return self._properties
    
    def opinions_count(self):
        return len(self._opinions)
    
    def get_opinions(self, branch=False, used_only=True):
        opinions = [ o for _, o in self._opinions if not used_only or self.is_opinion_used(o) ]
        if branch:
            for item in self._children.values():
                opinions.extend(item.get_opinions(True))
        return opinions
        
    def get_opinion(self, index):
        return self._opinions[index][1]
    
    def is_opinion_used(self, opinion):
        if self._properties is None:
            self.properties() # to be sure to have self._user_opinions filled!
        if self._metadata is None:
            self.metadata() # to be sure to have self._user_opinions filled!
        return opinion in self._used_opinions
    
    def get_opinion_variant_infos(self, opinion):
        for variant_infos, strengthened_opinions in self._variant_to_property_opinions.iteritems():
            if opinion in [ o for s, o in strengthened_opinions]:
                return variant_infos
        for variant_infos, strengthened_opinions in self._variant_to_metadata_opinions.iteritems():
            if opinion in [ o for s, o in strengthened_opinions]:
                return variant_infos
    
    def is_branch_active(self):
        if self._parent and not self._parent.is_branch_active():
            return False
        return self.is_active()
    
    def is_active(self):
        return self.metadata().get('active', True)
    
    def set_active(self, b):
        self._scene._stage.set_active(self.path(), b)
        self._scene.refresh()
    
    def kind(self):
        return self.metadata().get('kind')
    
    def set_kind(self, kind):
        # We must resolve the kind to an actual kind (add version numbed if needed)
        # so we use the factory to create the entity and ask her its real kind.
        # this is not optimal and should be dealt with in a better way in futur slop versions.
        
        entity = self._scene._stage.session().create_entity(
            kind, self.path(), self.properties()
        )
        kind, type = entity.get_kind_and_type()
        self._scene._stage.set_kind(self.path(), kind)
        
        # this will reset all entities:
        self._scene.refresh()
        
    def set_properties(self, **data):
        self._scene._stage.set(self.path(), **data)
        self._scene.refresh()
    
    def get_variant_set_choices(self):
        # Ensure properties are loaded:
        self.properties()
        ret = {}
        for _strength, opinion in self._opinions:
            ret.update(opinion.get_variant_set_choices())
        return ret
    
    def get_selected_variants(self):
        ret = {}
        metadata = None
        for _strength, opinion in self._opinions:
            choices = opinion.get_variant_set_choices()
            if not choices:
                continue
            variant_set_name = choices.keys()[0]
            if metadata is None:
                metadata = self.metadata()
            selected = metadata.get('variant:'+variant_set_name)
            if selected is None:
                selected = opinion.default_choice()
            ret[variant_set_name] = selected
        return ret 
        
    def get_selected_variant(self, variant_set_name):
        # Try metadata first:
        metadata = self.metadata()
        selected = metadata.get('variant:'+variant_set_name)
        if selected is not None:
            return selected
        
        for _strength, opinion in self._opinions:
            choices = opinion.get_variant_set_choices()
            if not choices or variant_set_name not in choices:
                continue
            return opinion.default_choice()
        return None
    
    def select_variants(self, variant_set_name_to_choice_name):
        self._scene._stage.select_variants(self.path(), **variant_set_name_to_choice_name)
        self._scene.refresh()
    
    def get_notes(self):
        '''
        Returns a list of dicts like:
        [ {'source': <filename>, 'short_source': <str>, 'text':<note_content>}, ... ]
        '''
        return self.metadata().get('_NOTES_', [])
 
    def add_note(self, note):
        self._scene._stage.add_note(self.path(), note)
        # this will reset all entities:
        self._scene.refresh()

    def entity(self):
        if self._entity is None and self.kind() is not None:
            self._entity = self._scene.create_entity_for(self)
        return self._entity
    
    def can_exec(self, exec_name):
        if not self.is_branch_active():
            return False
        ent = self.entity()
        if ent is None:
            return False
        return exec_name in ent.exec_names()
        
    def forget_entity(self):
        if self._entity is not None:
            self._entity.forget()
            self._entity = None
            
class Scene(object):

    def __init__(self, stage):
        self._stage = stage
        self._items = {}
        
    def stage(self):
        return self._stage
    
    def get(self, item_path, auto_create=True):
        try:
            item = self._items[item_path]
        except KeyError:
            if not auto_create:
                raise
            item = self._create_item(item_path)
        return item

    def all_paths(self):
        return sorted(self._items.keys())
    
    def _create_item(self, path):
        return Item(self, path)

    def _add_item(self, item):
        path = item.path()
        if path in self._items:
            raise Exception('Item %r already known.'%(path,))

        self._items[path] = item
        
    def refresh(self):
        import time
        t = time.time()
        
        self.forget_all_entities()
        self._items = {}
        self._stage.clear_affected_items()
        
        v = visitors.GetPathsOpinions(self)
        v.run()                
        print('Scene refresh time:', time.time()-t)

    def create_entity_for(self, item):
        #print '###--- CREATE ENT FOR', item.path(), item.kind(), item.path(), item.properties()
        
        # We finally not apply this filter
        # (the ui needs to show the entity to be useful, and 
        # the build_all_entities() method will forget the 
        # entities in un-active branches.)
        if 0 and not item.is_branch_active():
            return None
        
        kind = item.kind()
        ret = self._stage.session().create_entity(
            kind, item.path(), item.properties()
        )
        #print '###--- USING ENT:', ret
        return ret
    
    def pprint(self):
        print("Scene Content:")
        for path in sorted(self._items.keys()):
            item = self._items[path]
            print(path, item.properties(), item.metadata())

    def forget_entity(self, path):
        if path in self._items:
            self._items[path].forget_entity()
            print "Forgotten"
        else:
            print "NOPE!"

    def forget_all_entities(self):
        for item in self._items.itervalues():
            item.forget_entity()
    
    def get_entities(self, filters):
        '''
        Returns all entities matching the given id filters.

        The filters argument may be a filter string or a list of or'ed filter string.
        A filter string may be a path: it allows the entity with this path and 
        every entity under it, or a pattern that must match the item_id.
        '''
        if not filters:
            filters = None
            match= lambda(path): True
        else:
            if isinstance(filters, basestring):
                filters = [filters]
            patterns = []
            if filters:
                for filter in filters:
                    if not '*' in filter and not '?' in filter:
                        patterns.append(filter.strip().rstrip('/')+'/*')
                    patterns.append(filter)
                
                def match(path, patterns=patterns):
                    for pat in patterns:
                        if fnmatch.fnmatch(path, pat):
                            return True
                    return False

        ret = []
        for path, item in self._items.iteritems():
            if not match(path):
                continue
            if not item.is_branch_active():
                continue
            # requesting will create it if needed:
            ret.append(item.entity())
        
        return ret    
            
    def build_all_entities(self):
        print "ITEMS: %r" % self._items.keys()
        for item in self._items.itervalues():
            if not item.is_branch_active():
                item.forget_entity()
            else:
                # requesting will create it if needed:
                item.entity()
    
    def iteritems(self):
        return self._items.iteritems()
    
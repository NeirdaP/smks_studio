'''



'''

from . import opinions


class _Visitor(object):
    def __init__(self, scene, active_only=True):
        super(_Visitor, self).__init__()
        self.scene = scene
        self.active_only = active_only
        self.verbose = False
        
        self.reset()
        
    def _(self, *args):
        if self.verbose:
            print(' '.join([ str(i) for i in args ]))

    def reset(self):
        pass
    
    def run(self):
        raise NotImplementedError
    

class GetPathsOpinions(_Visitor):
    
    def reset(self):
        self.ppath = []
        self.pvariants = ()
        self.variant_set_to_item = {}
        self.smart_opinion_and_variant_infos = []
        self.strength = 0
        
    def run(self):
        #self.verbose = True
        
        self._('#---- COLLECT PATHS FOR STAGE', self.scene._stage)
        self.reset()
        
        self._visit(self.scene._stage)
        
        self._distribute_smart_opinions()
        
    def _visit(self, opinion):
        self.strength += 1
        
        parent_path = ''
        if self.ppath:
            parent_path = '/'.join([ i for i in self.ppath if i ])

        item_path = opinion.path()
        if item_path:
            item_path = parent_path and '/'.join((parent_path, item_path)) or item_path

        variant = None

        if opinion.is_smart():
            self._add_smart_opinion(item_path, self.pvariants, opinion)
        else:
            item = self.get_item(item_path) # Creates item and all its parents if needed
            
            if isinstance(opinion, opinions.VariantSet):
                # It is a variant set, we store it to later use:
                self.variant_set_to_item[opinion] = item
            
            item.add_opinion(self.pvariants, self.strength, opinion)
            
            variant_infos = opinion.get_variant_infos()
            if variant_infos:
                variant_set_opinion, variant_name = variant_infos
                variant_set_path = self.variant_set_to_item[variant_set_opinion].path()
                variant = ((variant_set_path, variant_set_opinion.name()), variant_name)
                self.pvariants = self.pvariants +(variant,)
            
        self.ppath += [opinion.path()]
        for opinion in opinion.iter_opinions():
            self._visit(opinion)
            
        self.ppath.pop()
        if variant is not None:
            self.pvariants = self.pvariants[:-1]
        
    def get_item(self, path):
        return self.scene.get(path)
    
    def _add_smart_opinion(self, full_path, variant_infos, opinion):
        self.smart_opinion_and_variant_infos.append((full_path, self.strength, opinion, variant_infos))
        
    def _distribute_smart_opinions(self):
        paths = self.scene.all_paths()
        for full_path, strength, smart_opinion, variant_infos in self.smart_opinion_and_variant_infos:
            for item_path in smart_opinion.affected_paths(full_path, paths):
                self.get_item(item_path).add_opinion(variant_infos, strength, smart_opinion)


    
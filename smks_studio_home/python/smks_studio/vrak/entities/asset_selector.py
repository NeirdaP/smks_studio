'''


'''

from vrak.entities.vrak_entities import Param, ChoiceParam
from vrak.entities.vrak_entities.selectors import Selector, Selector_V2

from .factories import SmksVrakEntityFactory

@SmksVrakEntityFactory.register
class AssetSelector(Selector):

    asset_name = flow.Param('')
    ids = flow.Param('*')
    shape_patterns = flow.Param('')
    composition_mode = ChoiceParam(['Remove', 'Add'], 'Add')
    _use_cache = flow.Param(False)
    
    def _get_plugin_patterns(self):
        return self._get_asset_patterns()

    def _get_asset_patterns(self):
        '''
        Returns a list of strings usable as wildcard patterns matching
        asset shapes.
        Arguments:
            asset_name:      The name of the asset (no WildCard here!)
            ids:             A string showing an integer, or a list of integers.
                             If possible, the given value will be evaluated first.
            shape_patterns:  One or more space separated wildcard patterns matching
                             the shape inside the asset.
        '''
        ids = self.ids
        if not isinstance(ids, (list, tuple)):
            # The ids value may be a expression or something like that:
            try:
                ids = [ id for id in ids.evaluated() ] 
            except:
                ids = [ids]
        patterns = []
        shape_patterns = self._get_patterns(self.shape_patterns)
        asset_name = self.asset_name
        for id in ids:
            for shape_pattern in shape_patterns:
                patterns.append('*__'+asset_name+'_For_Cooked_id'+str(id)+'__'+shape_pattern)
        return patterns

@SmksVrakEntityFactory.register
class AssetSelector_V2(Selector_V2):

    asset_name = flow.Param('')
    ids = flow.Param('*')
    shape_patterns = flow.Param('')
    
    def _build_local_patterns(self):
        return self._get_asset_patterns()

    def _get_asset_patterns(self):
        '''
        Returns a list of strings usable as wildcard patterns matching
        asset shapes.
        Arguments:
            asset_name:      The name of the asset (no WildCard here!)
            ids:             A string showing an integer, or a list of integers.
                             If possible, the given value will be evaluated first.
            shape_patterns:  One or more space separated wildcard patterns matching
                             the shape inside the asset.
        '''
        ids = self.ids
        if not isinstance(ids, (list, tuple)):
            # The ids value may be a expression or something like that:
            try:
                ids = [ id for id in ids.evaluated() ] 
            except:
                ids = [ids]
        patterns = []
        shape_patterns = self._get_patterns(self.shape_patterns)
        asset_name = self.asset_name
        for id in ids:
            for shape_pattern in shape_patterns:
                patterns.append('*__'+asset_name+'_For_Cooked_id'+str(id)+'__'+shape_pattern)
        return 'or'.join(patterns)
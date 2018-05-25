'''



'''

raise Exception('OBSOLETE MODULE '+__name__)

from slop.app.input import Input

from vrak.ctrl.maya_utils import get_maya_cmds, get_maya_mel


def _get_vrak_from_named_config(config):
    print '   lookup vrak file', config
    return None

def shade_selected(slop, input=None):
    '''
    Finds out the asset owning the selected shape in maya and creates 
    items in the corresponding Shad-Render stage
    
    '''
    import smks_maya.dag #@UnresolvedImport from SupaMaya dev project
    import smks_maya.sceneio.ref #@UnresolvedImport from SupaMaya dev project
        
    cmds = get_maya_cmds()
    
    paths = cmds.ls(sl=True, l=True)
    
    root_path_to_vrak = {}
    for path in paths:
        print 'Shade Selected:', path
        if path.startswith(smks_maya.dag.root.LAYOUT):
            root_path = None
        else:
            root_path = '|'.join(path.split('|', 8)[:-1])
        print '  root path', root_path
        
        try:
            vrak = root_path_to_vrak[root_path]
        except KeyError:
            # We must remove the cooked namespath in order for the CastAsset
            # to recognize the asset :/
            cast_path = '|'.join([ name.split(':', 1)[-1] for name in root_path.split('|') ])
            print '  looking for source asset for path:', cast_path
            cast_asset = smks_maya.sceneio.ref.CastAsset.from_ref(cast_path)
            named_config = {
                'Bank': cast_asset.Bank,
                'AssetType': cast_asset.AssetType,
                'AssetFamily': cast_asset.AssetFamily,
                'Asset': cast_asset.Asset,
                'variation': cast_asset.variation,
                'index': cast_asset.index,                
            }
            vrak = _get_vrak_from_named_config(named_config)
            root_path_to_vrak[root_path] = vrak
        
        print 'Target Vrak', vrak 

    
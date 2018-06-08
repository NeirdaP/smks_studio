


from . import factories

def get_factories():
    # import module defining entities so that they are registered in the factory:
    # NB: this must be done before instantiating the factory.
    #OBSOLETE: from . import asset_selector
    from . import smedge_submit
    from . import scene_list
    from . import mipmapper
    
    smks_factory = factories.SmksVrakEntityFactory()
    project_factory = factories.ProjectVrakEntityFactory()
    
    return [smks_factory, project_factory]
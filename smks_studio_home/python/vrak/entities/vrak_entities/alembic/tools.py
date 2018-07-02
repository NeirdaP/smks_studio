'''


'''


def get_alembic():
    '''
    Returns the alembic package if available
    Returns our python alembic wrapper is in the opt dev project (P:\DEV\Releases\SupaOpt\current\Maya\Maya2012\python)
       
    '''
    try:
        import supaLembic       #@UnusedImport
    except ImportError:
        return None
    
    import supaLembic.Abc       #@UnresolvedImport @UnusedImport
    import supaLembic.AbcGeom   #@UnresolvedImport @UnusedImport
    
    return supaLembic

def get_imath():
    '''
    Returns the imath package if available
    '''
    supaLembic = get_alembic()
    if supaLembic is None:
        return None
    
    from supaLembic import imath #@UnresolvedImport
    return imath

def get_shape_names(abc_path, print_func=None):
    if print_func is None:
        def print_func(*args):
            print(' '.join([ str(i) for i in args ]))
    
    alembic = get_alembic()
    if alembic is None:
        print_func('Could not load alembic module.')
        return []
    
    print_func('Reading Alembic Archive %r'%(abc_path,))
    
    try:
        iarch = alembic.Abc.IArchive(str(abc_path)) # unicode not accepted :/
    except Exception as err:
        import traceback
        traceback.print_exc()
        print_func('Error while loading the alembic archive %r: %s'%(abc_path, err))
        return []
    
    #print "Read", iarch.getName()

    def collect_meshes(o, collected):
        if alembic.AbcGeom.IPolyMesh.matches(o.getMetaData()):
            collected.append(o)
        for c in o.children:
            collect_meshes(c, collected)

    meshes = []
    top = iarch.getTop()
    collect_meshes(top, meshes)

    return [ str(o) for o in meshes ]

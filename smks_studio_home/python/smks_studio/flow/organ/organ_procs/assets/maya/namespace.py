
import contextlib

import maya.cmds #@UnresolvedImport

from . import ent

def set_path_namespace(path, new_namespace):
    '''
    Change the namespace of the given path.
    '''
    chunks = path.split('|')
    ret = []
    for chunk in chunks:
        this = chunk
        if chunk:
            this = this.rsplit(':',1)[-1]
            this = new_namespace+':'+this
        ret.append(this)
    return '|'.join(ret)

def set_current(namespace):
    '''
    Change the current namespace, creating one if needed.
    '''
    if namespace == ':':
        maya.cmds.namespace(set=":")
        return 
    
    namespace_chunks = namespace.split(':')
    if namespace_chunks[0] == '':
        maya.cmds.namespace(set=":")
        namespace_chunks.pop(0)
    
    for ns in namespace_chunks:
        sub_ns = maya.cmds.namespaceInfo(listOnlyNamespaces=True)
        if sub_ns is None or ns not in [nsl.split(':')[-1] for nsl in sub_ns]:
            new_ns = maya.cmds.namespace(add=ns)
            if new_ns.split(':')[-1] != ns:
                # I dont know why but sometimes Maya absolutely wants
                # to suffix the namespace :( 
                # Relaunching seams to fix it.
                raise Exception(
                    "Sorry Bro', but Maya sucks and this will not work "
                    "until you restart maya :/ "
                    "(cannot create namespace %r, maya gives %r...)"%(ns, new_ns)
                )
        maya.cmds.namespace(set=ns)

@contextlib.contextmanager
def context(namespace):
    '''
    Sets the current namespace to ns, creating it if needed.
    The maya.cmds package must be available.
    
    This is a context manager and must be used like:
        with dag.namespace.context(":PROPS:SH"):
            do_something()
            
    The previous namespace will be restored at the end of the
    with statement scope.
    
    The context is untouched if namespace is None.
    '''
    restore_namespace = ':'+maya.cmds.namespaceInfo(currentNamespace=True)
        
    if namespace is not None:
        set_current(namespace)
    
    # yield to start the context
    try:
        yield
    finally:
        # restore previous context
        maya.cmds.namespace(set=restore_namespace)

def exists(namespace):
    '''
    Returns True if the given /!\ABSOLUTE/!\ namespace exists.
    (A ':' is prepended if not present.)
    '''
    if not namespace.startswith(':'):
        namespace = ':%s'%namespace
    with context(':'):
        ret = namespace in maya.cmds.namespaceInfo(recurse=True, listNamespace=True, absoluteName=True)
    return ret

def dependency_nodes(namespace):
    '''
    Return all list of dependancy nodes in the given namespace.
    If the namespace does not exist, an empty list is returned.
    (The given namespace must start with ':')
    '''
    if not exists(namespace):
        return []
    with context(namespace):
        paths = maya.cmds.namespaceInfo(listOnlyDependencyNodes=True)
        if paths is None:
            # Fucking maya returns None instead of empty lists >:(
            paths = []
        ret = [ ent.Ent(p) for p in paths ]
    return ret

def prune(namespace):
    '''
    Prunes the given /!\ABSOLUTE/!\ namespace:
        remove all leaf namespaces that are empty.
    (A ':' is prepended if not present.)
    '''
    if not namespace.startswith(':'):
        namespace = ':%s'%namespace
        
    while namespace:
        try:
            maya.cmds.namespace(removeNamespace=namespace)
            if ':' not in namespace:
                return
            namespace = namespace.rsplit(':', 1)[0]
        except RuntimeError:
            return

def prune_all():
    system_ns = set([':shared', ':UI'])
    with context(':'):
        all_namespaces = maya.cmds.namespaceInfo(
            recurse=True, listOnlyNamespaces=True, absoluteName=True
        )
        len_cmp = lambda a,b: cmp(len(a), len(b))
        all_namespaces.sort(cmp=len_cmp, reverse=True)
        #print all_namespaces
        for ns in all_namespaces:
            if ns in system_ns:
                continue
            with context(ns):
                if maya.cmds.namespaceInfo(listNamespace=True) is None:
                    #print '########## REMOVE NS', ns
                    # removing the current namespace is allowed, but
                    # the current namespace becomes ':'
                    print 'Removing namespace', ns
                    maya.cmds.namespace(removeNamespace=ns)
            
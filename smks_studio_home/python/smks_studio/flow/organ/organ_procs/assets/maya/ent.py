
class Error(Exception):
    pass


class Ent(str):
    '''
    Represents a maya dag or attribute path.
    
        grp = Ent.selected()[0]
        loc = grp+'_left
        cam = loc | 'CamLeft'
        maya.cmds.getAttr( cam.visiblity )
    
    The instances are really subclasses of string so you can
    use them against the maya commands:
    
        maya.cmds.ls(cam, long=True)
    
    Note that the method and attributes prevail on the maya attribute
    representation. This means:
        cam.long
    is the 'long' method of Ent, not an Ent('CamLeft.long')
        cam.startswith
    is the 'startswith' method of the string, not an Ent('CamLeft.startswith')
    
    To create such Ent, you must use the __call__ method:
        cam('startswith)
    
    Also, maya path for attribute starting with '_' must be constructed
    whith the __call__ method.
    
    '''
    _SEP = '|'
    @classmethod
    def selected(cls, long=True):
        import maya.cmds as cmds
        return [cls(path) for path in cmds.ls(sl=True, long=True)]
    
    def __new__(cls, name):
        if isinstance(name, cls):
            return name
        ent = str.__new__(cls, name.__str__())
        return ent

    def __getattribute__(self, name):
        try:
            return super(Ent,self).__getattribute__(name)
        except AttributeError:
            if name.startswith('_'):
                raise
            return self.__class__('.'.join((self, name)))

    def __getitem__(self, i):
        return self.names()[i]
    
    def __getslice__(self, i,j):
        return self.names()[i:j]
    
    def __call__(self, name):
        return getattr(self, name)

    def __or__(self, name):
        if name == '..':
            return self.parent()
        return self.__class__(self._SEP.join((self, name)))

    def __ror__(self, parent):
        if self == '..':
            return self.__class__(parent).parent()
        return self.__class__(self._SEP.join((parent, self)))

    def __add__(self, suffix):
        return self.__class__('%s%s' % (self, suffix))

    def parent(self):
        if '|' not in self:
            return self.__class__('')
        return self.__class__(self._SEP.join(self.names()[:-1]))
    
    def names(self):
        return [ self.__class__(name) for name in self.split(self._SEP) ]
    
    def long(self):
        import maya.cmds  # @UnresolvedImport
        if self.startswith(self._SEP):
            return self
        return self.__class__(maya.cmds.ls(str(self), long=True)[0])

    def exists(self):
        import maya.cmds  # @UnresolvedImport
        return maya.cmds.objExists(self)

    def is_group(self):
        import maya.cmds  # @UnresolvedImport
        return(
            maya.cmds.nodeType(self) == 'transform'
            and
            maya.cmds.listRelatives(self, shapes=True) is None
        )
    
    def has_children(self):
        import maya.cmds  # @UnresolvedImport
        return maya.cmds.listRelatives(self, children=True) is not None
    
    def iter_children(self, fullPath=True):
        import maya.cmds  # @UnresolvedImport
        children = maya.cmds.listRelatives(self, children=True, fullPath=fullPath)
        if children is None:
            return
        for c in children:
            yield self.__class__(c)
    
    def namespace(self):
        '''
        Returns the namespace of this Ent.
        '''
        try:
            ns, _name = self[-1].rsplit(':', 1)
        except ValueError:
            return ''
        return ns
    
    def set_namespace(self, namespace):
        '''
        Returns a new Ent with the given namespace set on each name
        of this path.
        '''
        #print 'SET NAMESPACE %r on %r' % (namespace, self)
        ret = []
        for name in self.names():
            #print '   ', name
            this = name
            if name:
                this = this.rsplit(':',1)[-1]
                this = namespace and namespace+':'+this or this
                #print '   ->', this
            ret.append(this)
        return self.__class__(self._SEP.join(ret))

Ent.WORLD = Ent('')

def get_all_parents(path_list):
    """
    Returns a list of all the parents seen the 
    given path list, excluding the given paths.
    
    The return list will have duplicates if some
    of the given paths have a common parent.
    
    NB: You need to know if you want to use this
    on short names or long names!!!
    """
    sep = Ent._SEP
    parent = lambda x: x.rsplit(sep, 1)[0]
    ret = [ parent(p) for p in path_list if sep in p ]
    ret = [ p for p in ret if p ]
    if ret:
        ret.extend(get_all_parents(ret))
    return ret

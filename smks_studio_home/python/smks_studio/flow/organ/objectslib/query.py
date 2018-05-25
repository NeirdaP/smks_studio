'''

    kabaret.flow.query: a set of functions to query data from a Object
    
'''

import fnmatch as fnmatch
import time

from kabaret.flow2.relations import Connection
from kabaret.flow2.map import Map

class _Visitor(object):
    
    def __init__(self, root, max_depth=-1):
        super(_Visitor, self).__init__()
        self._root = root
        self.max_depth = max_depth
        self.skip_hidden = True
        self.skip_protected = True
        self.verbose = False
        self.visit_base_types = False
        
    def init(self):
        pass
    
    def conclude(self):
        pass
    
    def run(self):
        self.init()
        parent_oids = [self._root.oid().split('/')]
        self._visit(self._root.__class__, self._root.name(), 0, parent_oids)
        return self.conclude()
    
    def _visit(self, object_type, relation_name, depth, parent_oids):
        if self.max_depth > 0 and depth > self.max_depth:
            return True
        
        if self.verbose:
            print(depth*'  ', '%s: %s' % (relation_name, object_type.__name__))

        if self.enter(object_type, relation_name, parent_oids):
            return True

        if issubclass(object_type, Map):
            mapped_type = object_type.mapped_type()
            mapped_relation_name = '$('+mapped_type.__name__+')s'
            next_parent_oids = [ parent_oid+[mapped_relation_name] for parent_oid in parent_oids ]
            if self._visit(object_type.mapped_type(), None, depth+1, next_parent_oids):
                return True 

        for relation in object_type._relations:
            if self.skip_protected and relation.name.startswith('_'):
                continue
            if self.skip_hidden and relation.is_hidden():
                continue
            
            related_type = relation.related_type
            if related_type is None:
                continue
            
            if isinstance(relation, Connection):
                continue
            
            next_parent_oids = [ parent_oid+[relation.name] for parent_oid in parent_oids ]
            if self._visit(related_type, relation.name, depth+1, next_parent_oids):
                return True
                            
        return self.leave(object_type, relation_name, parent_oids)
    
    def enter(self, object_type, relation_name, parent_oids):
        '''Return True to stop the visit'''
        return False
    
    def leave(self, object_type, relation_name, parent_oids):
        '''Return True to stop the visit'''
        return False

class _CollectTypes(_Visitor):
    
    def init(self):
        self.types = set()
    
    def enter(self, object_type, relation_name, parent_oids):
        if object_type in self.types:
            return
        for type in object_type.__mro__:
            self.types.add(type)
    
    def conclude(self):
        return self.types

class _CollectPathPatterns(_Visitor):
    
    def __init__(self, type_name, name_pattern, root, max_depth=-1):
        super(_CollectPathPatterns, self).__init__(root, max_depth)
        self.type_name = type_name
        self.name_pattern = name_pattern
        
    def init(self):
        self.path_patterns = [] # list of path (as list of names)
    
    def on_match(self, relation_names, parent_oids):
        for parent_oid in parent_oids:
            self.path_patterns.append(parent_oid)

    def enter(self, object_type, relation_name, parent_oids):

        match = False
        if relation_name is None or not self.name_pattern or fnmatch.fnmatch(relation_name, self.name_pattern):
            if self.type_name is None:
                match = True
            else:
                for type in object_type.__mro__:
                    if type.__name__ == self.type_name:
                        match = True
                        break
        if match:
            self.on_match([relation_name], parent_oids)
                                            
    def conclude(self):
        return self.path_patterns
    
def list_type_names(under_object):
    v = _CollectTypes(under_object)
    v.verbose = False
    types = v.run()
    type_names = sorted([ T.__name__ for T in types ])    
    return type_names

def collect_path_patterns(under_object, type_name=None, name_pattern=None):
    v = _CollectPathPatterns(type_name=type_name, name_pattern=name_pattern, root=under_object, max_depth=-1)
    v.verbose = False
    path_patterns = v.run()    
    return path_patterns

def _get_mapped_names(under_object, relative_oid):
    key = '/'.join(relative_oid)+'/_items'
    #print('K', key)
    try:
        return under_object._mng.value_store.get(key)
    except KeyError:
        # Might happen for objectslib using alternative value store
        # those are not searchable since it would require to instantiate them to
        # access their value store instance 
        # FIXME: This is wrong, Object._create_value_store is a classmethod and the _mng could
        # return an instance of the value store when provided with a relative path...
        # --> Yes, but MemoryValueStore would be empty anyway so why should we care getting one???
        return []

def expand_path_patterns(under_object, path_patterns, name_pattern=None):
    import re
    tok_re = re.compile(r'\$\([^)]+\)\w')
    
    mapped_cache = {}
    def get_mapped_names(map_oid):
        k = '/'.join(map_oid)
        try:
            return mapped_cache[k]
        except KeyError:
            names = _get_mapped_names(under_object, map_oid)
            mapped_cache[k] = names
            return names
        
    expanded = []
    for path_pattern in path_patterns:
        parent_oids = []
        for name in path_pattern:
            match = tok_re.match(name)
            if match is not None:
                new_parent_oids = []
                for parent_oid in parent_oids:
                    mapped_names = get_mapped_names(parent_oid)
                    for mapped_name in mapped_names:
                        new_parent_oids.append(parent_oid+[mapped_name])
                if not new_parent_oids:
                    # if no parent found any mapped name, we must stop processing the path
                    # and cancel the part we already processed
                    parent_oids = []
                    break#continue 
                parent_oids = new_parent_oids
            else:
                if parent_oids:
                    parent_oids = [ i+[name] for i in parent_oids]
                else:
                    parent_oids = [[name]]
        #print('EXPANDED add\n  ', parent_oids)
        expanded.extend(parent_oids)
    
    mapped_cache.clear()
    if not name_pattern:
        return expanded
    return [ i for i in expanded if fnmatch.fnmatch(i[-1], name_pattern) ]

def _get_object(under_object, oid):
    try:
        return under_object._mng.get_object('/'.join(oid))
    except:
        return None

def select_objects(under_object, oids, where_expression=None):
    matched = []
    failed_ids = []
    failed_expressions = []
    if not where_expression:
        matched = [ _get_object(under_object, oid) for oid in oids ]
    else:
        for oid in oids:
            object = _get_object(under_object, oid)
            if object is None:
                failed_ids += [oid]
                continue
            try:
                if eval(where_expression, {'this':object}):
                    matched.append(object)
            except Exception as err:
                failed_expressions += [(oid, err)]

    return matched, failed_ids, failed_expressions

def _eval_object_expression(object, expression):
    namespace = dict(this=object)
    result = None
    failed = None
    try:
        result = eval(expression, namespace)
    except Exception as err:
        failed = (object, err)
    return result, failed

def get_as_unics(under_object, objects, unic_expression=None, sort=False):
    unics = set()
    fails = []
    if not unic_expression:
        if sort:
            return sorted(objects), fails
        else:
            return list(objects), fails
    else:
        for object in objects:
            as_object, fail = _eval_object_expression(object, unic_expression)
            if fail is None:
                unics.add(as_object)
            else:
                fails.append(fail)
                
        if sort:
            return sorted(unics), fails
        else:
            return list(unics), fails

class _Namespace(dict):
    
    def __init__(self, *args, **kwargs):
        super(_Namespace, self).__init__(*args, **kwargs)
        self.KEYS = []
        
    def __setitem__(self, name, value):
        self.KEYS.append(name)
        super(_Namespace, self).__setitem__(name, value)

class _Dummy(object):
    def __call__(self, *args, **kwargs):
        return self
    def __getattr__(self, name):
        return self
    def __add__(self, v):
        return
    def __radd__(self, v):
        return
    def __sub__(self, v):
        return
    def __rsub__(self, v):
        return
    def __mul__(self, v):
        return
    def __rmul__(self, v):
        return
    def __div__(self, v):
        return
    def __rdiv__(self, v):
        return
    def __len__(self):
        return 1

def _get_column_names(select_expression):
    dummy = _Dummy()
    namespace = _Namespace(this=dummy)
    try:
        exec(select_expression, namespace)
    except Exception as err:
        import traceback
        traceback.print_exc()
        print('ERROR GETTING COLUMN NAMES:', err)
        return []
    names = namespace.KEYS
    return names

def _select_values(object, select_expression, column_names):
    namespace = dict(this=object)
    exec(select_expression, namespace)
    ret = {}
    for column_name in column_names:
        ret[column_name] = namespace.get(column_name, None)
    return ret

def select_table(objects, select_expression, sort_by=None):
    table = []
    column_names = _get_column_names(select_expression)
    failed_select_expressions = []
    for object in objects:
        try:
            row = (object.oid(), _select_values(object, select_expression, column_names))
        except Exception as err:
            failed_select_expressions += [(object, err)]
            row = (object.oid(), dict([ (cn, None) for cn in column_names ]))
        else:
            table.append(row)

    if sort_by:
        if sort_by not in column_names:
            sort_by = column_names[0]
        my_cmp = lambda a, b, c=sort_by: cmp(a[1][c], b[1][c])
        table.sort(cmp=my_cmp)

    return table, column_names, failed_select_expressions

def query_table(
        under_object,
        select_expression,
        type_name,
        name_pattern=None,
        where_expression=None,
        unic_expression=None,
        sort_by=None,
        verbose=False,
        progress=None
    ):
    if progress is None:
        if verbose:
            def progress(step, nb_step, msg):
                print('[%i/%i] %s')%(step, nb_step, msg,)
        else:
            progress = lambda step, nb_step, msg: None
            
    if verbose:
        print('Querying Table under', under_object.oid())
        print('  select_expression: %r' % (select_expression,))
        print('  type_name: %r' % (type_name,))
        print('  name_pattern: %r' % (name_pattern,))
        print('  where_expression: %r' % (where_expression,))
        print('  unic_expression: %r' % (unic_expression,))
        print('  sort_by: %r' % (sort_by,))
    
    NB_STEPS = 6
    STEP = 0
    t0 = time.time()
    
    STEP += 1
    progress(STEP, NB_STEPS, 'Collecting Path Patterns...')
    
    path_patterns = collect_path_patterns(under_object, type_name=type_name, name_pattern=name_pattern)
    if verbose:
        print('Path Patterns:')
        for pp in path_patterns:
            print('  ', pp)

    STEP += 1
    progress(STEP, NB_STEPS, 'Resolving Object IDs...')
    
    oids = expand_path_patterns(under_object, path_patterns, name_pattern=name_pattern)
    if verbose:
        print('Oids:')
        for oid in oids:
            print('  ', '/'.join(oid))

    STEP += 1
    progress(STEP, NB_STEPS, 'Fetching matching Objects...')

    objects, failed_ids, failed_expressions = select_objects(under_object, oids, where_expression=where_expression)
    if verbose:
        print('Failed Ids:')
        for failed_id in failed_ids:
            print('  ', failed_id)
        print('Failed where expressions:')
        for failed_expression in failed_expressions:
            print('  ', failed_expression)
        print('Matches:')
        for object in objects:
            print('  ', object.oid())
        
    STEP += 1
    progress(STEP, NB_STEPS, 'Resolving Unique...')

    unics, fails = get_as_unics(under_object, objects, unic_expression, sort=(sort_by is None))
    if verbose:
        print('Failed unic expressions:')
        for object, error in fails:
            print('  %s: %s' % (object.oid(), error))
        print('Unics:')
        for unic in unics:
            print('  ', unic.oid())

    STEP += 1
    progress(STEP, NB_STEPS, 'Fetching Columns...')

    table, column_names, fails = select_table(unics, select_expression, sort_by)
    if verbose:
        print('Failed select expressions:')
        for object, error in fails:
            print('  %s: %r' % (object.oid(), error))
        print('Table:')
        for oid, columns in table:
            print('-')
            for column_name in column_names:
                print('  %s=%r' % (column_name, columns[column_name]))

    STEP += 1
    progress(STEP, NB_STEPS, 'Done is %.2f seconds' % (time.time()-t0))

    return table, column_names




def TEST(under_object):
    print('#### TEST UNDER', under_object.oid(), '####')

    select_expression = 'name = this.name()\npath=this.oid()'
    type_name = 'CastingItem'
    name_pattern = None
    where_expression = None
    unic_expression = 'this.asset.get()'
    sort_by = None
        
    table, column_names = query_table(
        under_object, 
        select_expression, 
        type_name, 
        name_pattern, 
        where_expression, 
        unic_expression, 
        sort_by,
        verbose=False
    )
    print('Table:')
    for oid, columns in table:
        print('-')
        for column_name in column_names:
            print('  %s=%r' % (column_name, columns[column_name]))

            
    
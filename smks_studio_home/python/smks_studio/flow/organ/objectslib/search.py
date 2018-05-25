# import importlib
from imp import reload
# import lib

import kabaret.flow2 as flow

# smks_studio.flow.organ imports
from . import query
reload(query)


class CompleteTypeNameAction(flow.Action):

    _value = flow.Parent()
    
    def get_buttons(self):
        v = self._value.get()
        if not v:
            self.message.set('Please enter a Type name to complete...')
            return ['Cancel']
        else:
            matches = self._value.get_completed_type_names(v)

        if not matches:
            self.message.set('Nothing matches %r' % (v,))
            return ['Cancel']
        else:
            return matches[:20]
            
    def run(self, button):
        if ' ' not in button:
            self._value.set(button)

class FromTypeValue(flow.values.Value):
    
    _query_config = flow.Parent()

    complete = flow.Child(CompleteTypeNameAction)

    def __init__(self, *args, **kwargs):
        super(FromTypeValue, self).__init__(*args, **kwargs)
        self._type_names = None
    
    def _fetch_type_names(self):
        query_root = self._query_config._query.get_query_root()
        self._type_names = query.list_type_names(query_root)
            
    def get_completed_type_names(self, type_name_begin):
        if self._type_names is None:
            self._fetch_type_names()
            
        lower_type_name_begin = type_name_begin.lower()
        matches = [ i for i  in self._type_names if i.lower().startswith(lower_type_name_begin) ]
        return matches
    

class QueryConfig(flow.Object):
    
    _query = flow.Parent()
    
    query_select = flow.Param('name = this.name()\npath = this.oid()').ui(
        label='Select'
    ).editor(
        'textarea', editable=True
    )
    query_from = flow.Param('Task', FromTypeValue).ui(label='From')
    query_with_name = flow.Param('').ui(label='With Name')
    query_as = flow.Param('').ui(label='As')
    query_where = flow.Param('this.name().startswith("a")').ui(label='Where')
    query_sort_by = flow.Param('path').ui(label='Sorted By')
    query_verbose = flow.Param(False).ui(label='Versbose').editor('bool')
    
    def TEST(self):
        import smks_studio.flow.organ.objectslib.query as smks_studio_query
        reload(smks_studio_query.flow.query)
        smks_studio_query.flow.query.query_table(
            self._query.get_query_root(), 
            select_expression=self.query_select.get(), 
            type_name=self.query_from.get(), 
            name_pattern=self.query_with_name.get(), 
            where_expression=self.query_where.get(), 
            unic_expression=self.query_as.get(), 
            sort_by=self.query_sort_by.get(), 
            verbose=True
        )
        

class GotoQueryConfigAction(flow.Action):
    
    _result = flow.Parent()
    
    def needs_dialog(self):
        return True
    
    def run(self, button):
        return self.get_result(goto=self._result._query.config.oid())
    
class QueryResult(flow.Map):
    
    _query = flow.Parent()
    
    edit_query = flow.Child(GotoQueryConfigAction)
    
    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()

    def __init__(self, *args, **kwargs):
        super(QueryResult, self).__init__(*args, **kwargs)
        self._column_names = ['No', 'Search', 'Done', 'Yet']
        self._rows = []
        
    def set_table(self, table, column_names):
        self._rows = table
        self._column_names = column_names
        self.touch()
        
    def columns(self):
        '''
        Returns the list of columns name.
        Subclasses may reimplement this and rows() to provide inline informations
        about the children.

        Default is to return ['Name'] which will contain the mapped objectslib name in rows()
        '''
        return self._column_names

    def rows(self):
        return self._rows

    def row_icons(self):
        return len(self._rows)*[None]

    def do_refresh(self):
        table, column_names = self._query.get_table()
        self.set_table(table, column_names)
        self.touch()

class RefreshQueryAction(flow.Action):
    
    _query = flow.Parent()

    def needs_dialog(self):
        return True
    
    def run(self, button):
        self._query.result.do_refresh()
        return self.get_result(goto=self._query.oid())

class Query(flow.Object):
    
    _search_group = flow.Parent(2)
    
    config = flow.Child(QueryConfig).ui(hidden=True)
    refresh = flow.Child(RefreshQueryAction)
    result = flow.Child(QueryResult)
    status = flow.Param('').ui(editable=False)
    
    def get_query_root(self):
        return self._search_group._query_root
    
    def get_table(self):
        config = self.config
        table, column_names = query.query_table(
            under_object=self.get_query_root(), 
            select_expression=config.query_select.get(), 
            type_name=config.query_from.get(), 
            name_pattern=config.query_with_name.get(), 
            where_expression=config.query_where.get(), 
            unic_expression=config.query_as.get(), 
            sort_by=config.query_sort_by.get(), 
            verbose=config.query_verbose.get() and True or False,
            progress=self._set_progress,
        )
        return table, column_names
    
    def _set_progress(self, step, nb_step, msg):
        self.status.set('[%i/%i] %s' % (step, nb_step, msg,))
        
class CreateQueryAction(flow.Action):

    _queries = flow.Parent()
    
    query_name = flow.Param()
    
    def get_buttons(self):
        self.message.set('Select a preset to create.\n(The query name is optional)')
        return self._queries._group.get_preset_names()
    
    def run(self, button):
        name = self.query_name.get()
        if not name:
            name = button
        name = str(name).strip()
        query = self._queries.add(name)
        self._queries._group.apply_preset(button, query)
        self._queries.touch()
        
        return self.get_result(goto=query.oid())
    
class DeleteQueryAction(flow.Action):
    
    _queries = flow.Parent()
    
    confirm = flow.Param(False).editor('bool')
    
    def get_buttons(self):
        self.message.set('Click on the query you want to remove.')
        return self._queries.mapped_names() or [':/ nothing to delete here :/']
    
    def run(self, button):
        if ':/' in button:
            return
        
        if not self.confirm.get():
            self.message.set('Please check the confirm box !')
            return self.get_result(close=False)
        
        self._queries.remove(button)
        self._queries.touch()
        self.confirm.set(False)
        return self.get_result(goto=self._queries._group.oid())
        
class Queries(flow.Map):
    
    _group = flow.Parent()
    
    create_query = flow.Child(CreateQueryAction)
    delete_query = flow.Child(DeleteQueryAction)
    
    @classmethod
    def mapped_type(cls):
        return Query
    
class SearchGroup(flow.Object):
    
    _PRESETS = {
        'Tasks': dict(
            query_select='name = this.name()\npath = this.oid()',
            query_from='Task',
            query_sort_by='path',
        ),
        'Planning': dict(
            query_select='\n'.join((
                'name = this.name()',
                'path = this.oid()',
                'start = this.start_date.get()', 
                'end = this.end_date.get()',
            )),
            query_from='Planning',
            query_sort_by='start',
        ),
    }
    
    _query_root = flow.Parent()
    
    queries = flow.Child(Queries)

    def get_preset_names(self):
        return sorted(self._PRESETS.keys())+['Default']
    
    def apply_preset(self, preset_name, query):
        query.status.set('Applying Preset "%s"' % (preset_name,))
        config = query.config
        preset = self._PRESETS.get(preset_name, {})
        
        try:
            config.query_select.set(preset['query_select'])
        except KeyError:
            pass
        
        try:
            config.query_from.set(preset['query_from'])
        except KeyError:
            pass
        
        try:
            config.query_with_name.set(preset['query_with_name'])
        except KeyError:
            pass
        
        try:
            config.query_where.set(preset['query_where'])
        except KeyError:
            pass
        
        try:
            config.query_as.set(preset['query_as'])
        except KeyError:
            pass
        
        try:
            config.query_sort_by.set(preset['query_sort_by'])
        except KeyError:
            pass
        
        try:
            config.query_verbose.set(preset['query_verbose'] and True or False)
        except KeyError:
            pass

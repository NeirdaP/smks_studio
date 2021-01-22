'''
'''

# lib imports
import time
import datetime

import kabaret.flow as flow

# kabaret.flow.objects imports

# smks_studio.flow.organ imports


class LogEntry(flow.Object):
    
    timestamp = flow.Param().ui(editable=False).ui(editor='timestamp')
    date = flow.Computed()
    event = flow.Param().ui(editable=False)
    details = flow.Param().ui(editable=False).ui(editor='textarea')
    
    def compute_child_value(self, child_value):
        if child_value == self.date:
            date = datetime.datetime.fromtimestamp(self.timestamp.get()).strftime('%Y/%m/%d %Hh%M')
            self.date.set(date)

class PageData(flow.Object):
    
    _map = flow.Parent()
    
    page_size = flow.Param(10)
    current_page = flow.Param(0)
    show_all = flow.Param(False).ui(editor='bool')
    
    @classmethod
    def _create_value_store(cls, parent, name):
        return flow.MemoryValueStore()
    
    def first_page(self):
        self.current_page.set(0)
        self._map.touch()
        
    def next_page(self):
        self.current_page.set(self.current_page.get()+1)
        self._map.touch()
        
    def previous_page(self):
        self.current_page.set(max(0, self.current_page.get()-1))
        self._map.touch()
    
    def toggle_show_all(self):
        self.show_all.set(not self.show_all.get())
        self._map.touch()
        
    def get_range(self, names):
        if self.show_all.get():
            return names

        page = self.current_page.get()
        page_size = self.page_size.get()
        first = page*(page_size-1)
        last = first+page_size

        return [ i for i in reversed(names) ][first:last]
    
class _PageAction(flow.Action):
    
    _page = flow.Parent()
    
    def __init__(self, *args, **kwargs):
        super(_PageAction, self).__init__(*args, **kwargs)

    def needs_dialog(self):
        return False
    
    def page_data(self):
        return self._page._page_data
    
class NextPageAction(_PageAction):
    
    def run(self, button):
        self.page_data().next_page()
        
class PreviousPageAction(_PageAction):
    
    def run(self, button):
        self.page_data().previous_page()
        
class FirstPageAction(_PageAction):
    
    def run(self, button):
        self.page_data().first_page()
        
class ShowAllPageAction(_PageAction):
    
    def run(self, button):
        self.page_data().toggle_show_all()

class ClearLogAction(flow.Action):

    _CONFIRM_MSG = 'Confirm? (NO UNDO!)'
    _PASSWORD = 'FUCKIT'
    
    _jobs = flow.Parent()
    password = flow.Param().ui(editor="password")

    def __init__(self, *args, **kwargs):
        super(ClearLogAction, self).__init__(*args, **kwargs)
    
    def get_buttons(self):
        self.password.set('')
        self.message.set('Confirm with admin password.')
        return [self._CONFIRM_MSG]
        
    def run(self, button):
        if button != self._CONFIRM_MSG:
            self.password.set('')
            return
        
        if self.password.get() != self._PASSWORD:
            self.message.set('Sorry, wrong password')
            self.password.set('')
            return 

        self.message.set('Clearing Log...')
        self._jobs.clear()
        self.message.set('Log cleared.')
        self.password.set('')

class EventLog(flow.Map):
    
    _DETAIL_COL_MAX_CHARS = 300
    
    _page_data = flow.Child(PageData)
    
    next_page = flow.Child(NextPageAction).ui(group='1')
    previous_page = flow.Child(PreviousPageAction).ui(group='1')
    first_page = flow.Child(FirstPageAction).ui(group='1')
    
    show_all = flow.Child(ShowAllPageAction).ui(group='2')
    
    clear_log = flow.Child(ClearLogAction).ui(group='3')
    
    @classmethod
    def mapped_type(cls):
        return LogEntry
    
    def add_entry(self, event_name, details):
        ts = time.time()
        index = len(self)+1
        name = 'e%04d_%i' % (index, ts)
        entry = self.add(name)
        entry.timestamp.set(ts)
        entry.event.set(event_name)
        entry.details.set(str(details)) 
    
    def _show_clear_log_password(self):
        return self.clear_log._PASSWORD
    
    def columns(self):
        return ['Date', 'Event', 'Details']

    def paged_children_names(self):
        names = self.mapped_names()
        return self._page_data.get_range(names)
        
    def row_icons(self):
        names = self.paged_children_names()
        return [LogEntry.ICON]*len(names)

    def rows(self, sort_by=None):
        rows = []
        for name in self.paged_children_names():
            entry = self.get_mapped(name)
            details_line = (entry.details.get() or '').replace('\n', ' | ')
            try:
                details_line[self._DETAIL_COL_MAX_CHARS]
            except IndexError:
                pass
            else:
                details_line = details_line[:self._DETAIL_COL_MAX_CHARS]+'...'
            rows.append((
                entry.oid(),
                dict(Date=entry.date.get(), Event=entry.event.get(), Details=details_line),
            ))
        return rows

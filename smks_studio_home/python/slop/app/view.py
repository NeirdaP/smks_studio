'''


'''


class ViewMixin(object):

    def __init__(self, app):

        self.app = app
        
        self._view_title = self.__class__.__name__
        self._on_view_title_change = None
        
        self.app.add_view(self)
        
    def die(self):
        self.app.remove_view(self)
        
    def set_on_view_title_change(self, f):
        self._on_view_title_change = f
        
    def set_view_title(self, title):
        self._view_title = title
        if self._on_view_title_change is not None:
            self._on_view_title_change()
            
    def view_title(self):
        return self._view_title
    
    def update_all(self):
        raise NotImplementedError
        
    def accept_event(self, event):
        return True
    
    def receive_event(self, event):
        raise NotImplementedError
            

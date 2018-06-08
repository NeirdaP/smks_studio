'''


'''

import os

class FileProtocol(object):
    
    @classmethod
    def protocol_name(cls):
        return cls.__name__
    
    @classmethod
    def can_read(cls, url):
        return url and True or False
    
    @classmethod
    def can_write(cls, url):
        return url and True or False
    
    @classmethod
    def get_presets(cls, for_session):
        return []
        
    def __init__(self, session, url):
        super(FileProtocol, self).__init__()
        self._session = session
        self._url = url

    def cleaned_up_url(self):
        return  os.path.abspath(self._url).replace('\\', '/')

    def as_label(self):
        return os.path.basename(self._url)
    
    def read_exists(self):
        p = self.get_read_local_filename()
        return p and os.path.exists(p)

    def get_read_local_filename(self): 
        return self._url
    
    def read_starting(self):
        pass
    
    def read_failed(self):
        pass
    
    def read_succeed(self):
        pass
    
    def write_exists(self):
        p = self.get_write_local_filename()
        return p and os.path.exists(p)

    def get_write_local_filename(self): 
        return self._url
    
    def write_starting(self):
        pass
    
    def write_failed(self):
        pass
    
    def write_succeed(self):
        pass
    
    
    
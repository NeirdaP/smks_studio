'''


'''

from slop.edk import FileProtocol

from smks_studio.naming import Store, Project


class NamedFileProtocol(FileProtocol):
    '''
    The Named protocol interprets the given path as a string representation
    of a named config dict to build a absolute file path.
    The version field of the config is always None for write operations
    and 'VALID' for read operations unless specified in the path.
    
    All config fields' values default to the current stage's config.
    If the current stage has no filename specified or a not named file name, 
    a error will occur when attempting to resolve to a local path.
    '''
    
    @classmethod
    def protocol_name(cls):
        return "Named"
    
    @classmethod
    def can_read(cls, url):
        return url and url.startswith('named://')
    
    @classmethod
    def can_write(cls, url):
        return url and url.startswith('named://')
    
    @classmethod
    def get_presets(cls, for_session):
        return [
            'named://Shot:SHARED',
            'named://Film:MONTAGE/Dept:Cut/Shot:Delivery',
        ]
        
    def __init__(self, session, url):
        super(NamedFileProtocol, self).__init__(session, url)
        self._excluded_urls = [url] # Urls excluded from resolution attempts (needed when used as fallback protocol)
        self._read_named = None
        self._write_named = None

    def as_label(self):
        return self._url

    def extend_excluded_urls(self, urls):
        self._excluded_urls.extend(urls)
        
    def _parse(self):
        if not self._url.startswith('named://'):
            raise ValueError('NamedFileProtocol url should start with "named://"')
        url = self._url[len('named://'):]

        if 0:
            get_config = lambda **kwargs: kwargs
            try:
                input_config = eval(url.strip(), {'config':get_config}, {})
            except Exception as err:
                print('-----------TRYED EVAL, failed', err)
                input_config = None
            if input_config is None:
                try:
                    input_config = dict([ v.split(':') for v in url.split('/') ])
                except Exception as err:
                    print('----------TRYED DICT, failed', err, url, [ v.split(':') for v in url.split('/') ])
                    raise ValueError('NamedFileProtocol error, bad named config syntaxe: %r' % (url.strip(),))
        else:
            try:
                input_config = dict([ v.split(':') for v in url.split('/') ])
            except:
                raise ValueError('NamedFileProtocol error, bad named config syntaxe: %r' % (url.strip(),))
            for k, v in input_config.items():
                if v == 'None':
                    input_config[k] = None
                    
        current_stage = self._session.stage()
        if current_stage is None:
            base_config = {'extension':'vrak'}
        else:
            current_stage_url = current_stage.filename()
            if not current_stage_url:
                # Not yet saved, we cant have a base config
                base_config = {'extension':'vrak'}
            elif current_stage_url in self._excluded_urls:
                # That's a loop. We cant have a base config
                base_config = {'extension':'vrak'}
            else:
                current_stage_protocol_file = self._session.get_read_protocol(current_stage_url)
                named_stage = Store.from_path(current_stage_protocol_file.get_read_local_filename())
                # TODO: should we check for Wild path here?
                base_config = named_stage.get_config()
                #print '*********************************', base_config
        
            
        config = dict(base_config)
        config.update(input_config)
        config['Group'] = None 
        
        if 'Bank' in input_config:
            config.update(dict(
                Film=None,
                Seq=None,
                Shot=None
            ))
        else:
            config.update(dict(
                Bank=None,
                AssetType=None,
                AssetFamily=None,
                Asset=None,
            ))
        
        if 'Project' not in config:
            named_project = Project.from_env()
            config['Project'] = named_project.get_config()['Project']
            
        if 'Store' in config:
            store = Store(drive=config['Store'])
        else:
            store = Store.from_env()
        config['Store'] = None
        
        
        if 'version' not in config:
            config['version'] = 'VALID'
        
        self._read_named = store.to(**config)
        
        if config['version'] == 'WORK':
            config['version'] = None
        self._write_named = store.to(**config)
        
    def get_read_local_filename(self): 
        if self._read_named is None:
            self._parse()
        return self._read_named.path
    
#    def read_starting(self):
#        pass
#    
#    def read_failed(self):
#        pass
#    
#    def read_succeed(self):
#        pass
    
    def get_write_local_filename(self): 
        if self._write_named is None:
            self._parse()
        return self._write_named.path
    
    def write_starting(self):
        pass
    
    def write_failed(self):
        pass
    
    def write_succeed(self):
        pass # TODO: autopublish using a RvsFileProtocol?
        
        
class NeoPipeFileProtocol(FileProtocol):
    '''
    The NeoPipe protocol interprets the given path and expands it into
    an appropriate fallback protocol: NamedFileProtocol, FileProtocol...
    
    '''
    
    @classmethod
    def protocol_name(cls):
        return "NeoPipe"
    
    @classmethod
    def can_read(cls, url):
        return url and url.startswith('neopipe://')
    
    @classmethod
    def can_write(cls, url):
        return url and url.startswith('neopipe://')
    
    @classmethod
    def get_presets(cls, for_session):
        return [
            'neopipe://Bank/DefaultShading',
            'neopipe://Bank/RenderSettings',
            'neopipe://Film/FilmStage',
            'neopipe://Film/SeqStage',
        ]
        
    def __init__(self, session, url):
        super(NeoPipeFileProtocol, self).__init__(session, url)
        self._excluded_urls = [url]
        self._fallback_protocol = None
        
        self._read_local_path = None
        self._write_local_path = None
    
    def as_label(self):
        return self._url

    def cleaned_up_url(self):
        if not self._url.startswith('neopipe://'):
            raise ValueError('NeoPipeFileProtocol url should start with "neopipe://"')
        url = self._url[len('neopipe://'):]
        return 'neopipe://'+url.replace('\\', '/')

    def _parse(self):
        if not self._url.startswith('neopipe://'):
            raise ValueError('NeoPipeFileProtocol url should start with "neopipe://"')
        url = self._url[len('neopipe://'):]
        chunks = url.split('/')
        # BANK PRESETS:
        if chunks[0].lower().startswith('bank'):
            bank = chunks[0]   
            if chunks[1] in ('DefaultShading', 'RenderSettings'):
                asset = chunks[1]
                named_config = {
                    'Bank': bank,
                    'Dept': 'Shad',
                    'AssetType': 'LIB',
                    'AssetFamily': 'SHARED',
                    'Asset': asset,
                    'version': 'VALID',
                    'types': None,
                }
                named_url = '/'.join([ '%s:%s' % (k, v) for k, v in named_config.items() if v ])
                self._fallback_protocol = NamedFileProtocol(self._session, 'named://'+named_url)
                self._fallback_protocol.extend_excluded_urls(self._excluded_urls)
            else:
                raise Exception('Unknown neopipe Bank url: %r' % (self._url,))
            
        # SHOT PRESETS:
        elif chunks[0].lower() == 'film':
            preset = chunks[1]
            if preset == 'FilmStage':
                named_config = {
                    'Seq': 'SHARED',
                    'Shot': 'SHARED',
                    'version': 'VALID',
                    'types': None,
                }
                named_url = '/'.join([ '%s:%s' % (k, v) for k, v in named_config.items() if v ])
                self._fallback_protocol = NamedFileProtocol(self._session, 'named://'+named_url)
                self._fallback_protocol.extend_excluded_urls(self._excluded_urls)
            elif preset == 'SeqStage':
                named_config = {
                    'Shot': 'SHARED',
                    'version': 'VALID',
                    'types': None,
                }
                named_url = '/'.join([ '%s:%s' % (k, v) for k, v in named_config.items() if v ])
                self._fallback_protocol = NamedFileProtocol(self._session, 'named://'+named_url)
                self._fallback_protocol.extend_excluded_urls(self._excluded_urls)
            else:
                raise Exception('Unknown neopipe Film url: %r' % (self._url,))
                
        # DEFAUL BEHAVIOR: FileProtocol
        else:
            self._fallback_protocol = FileProtocol(self._session, url)
        
    def get_read_local_filename(self): 
        if self._read_local_path is None:
            if self._fallback_protocol is None:
                self._parse()
            self._read_local_path = self._fallback_protocol.get_read_local_filename()
        return self._read_local_path
    
    def read_starting(self):
        if self._fallback_protocol is None:
            self._parse()
        self._fallback_protocol.read_starting()
        
    def read_failed(self):
        if self._fallback_protocol is None:
            self._parse()
        self._fallback_protocol.read_failed()
    
    def read_succeed(self):
        if self._fallback_protocol is None:
            self._parse()
        self._fallback_protocol.read_succeed()
    
    def get_write_local_filename(self): 
        if self._write_local_path is None:
            if self._fallback_protocol is None:
                self._parse()
            self._write_local_path = self._fallback_protocol.get_write_local_filename()
        return self._write_local_path
    
    def write_starting(self):
        if self._fallback_protocol is None:
            self._parse()
        self._fallback_protocol.write_starting()
    
    def write_failed(self):
        if self._fallback_protocol is None:
            self._parse()
        self._fallback_protocol.write_failed()
    
    def write_succeed(self):
        if self._fallback_protocol is None:
            self._parse()
        self._fallback_protocol.write_succeed()

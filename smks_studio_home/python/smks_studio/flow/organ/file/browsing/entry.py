
# lib imports

import os
import re


# kabaret.flow imports

# kabaret.flow.objects imports

# smks_studio.flow.neopipe imports


class Entry(object):
    '''
    A class for all browsing content (files, folder, sequences...)
    '''

    SPLIT_SEQ_RE = re.compile(r'(^[.\w_-]+\D)([@#\d]+)$')

    @classmethod
    def from_path(cls, root_path, path, name):
        path = os.path.normpath(path).replace('\\', '/')
        dirname = path[len(root_path):]
        
#        print('=======>>>>', path)
#        try:
#            dirname, basename = path.rsplit('/', 1)
#        except ValueError:
#            dirname = ''
#            basename = path
            
        try:
            basename, extension = name.rsplit('.', 1)
        except ValueError:
            basename = name
            extension = None
        return cls(root_path, dirname, basename, extension)

    def __init__(self, root_path, dirname, basename, extension=None, paddlen=None, first=-1, last=-1):
        super(Entry, self).__init__()
        self.root_path = root_path
        self.dirname = dirname
        self.basename = basename
        self._has_frame_number = None
        self.frame_number = None
        self.paddlen = paddlen
        self.extension = extension
        self.first = first
        self.last = last 
        
        self.frames = set()

    def is_seq(self):
        return (self.frames or self.first != -1 or self.last != -1) and True or False
    
    def is_dir(self):
        return os.path.isdir(self.full_path())
    
    def has_content(self):
        return self.is_seq() or self.is_dir()

    def use_frame_number(self):
        '''
        Finds the frame number in basename and extracts it.
        It is a error to call this if the paddlen is not None or first/last is not -1
        '''
        if self._has_frame_number is not None:
            return
        
        if self.paddlen is not None or self.first != -1 or self.last != -1:
            raise ValueError('Cannot use frame number on a sequence Entry :/')
        
        match = self.SPLIT_SEQ_RE.match(self.basename)
        if match is None:
            #print('-> no match')
            self._has_frame_number = False
            return
                
        basename, frame = match.groups()
        try:
            int_f = int(frame)
        except ValueError:
            #print('-> bad frame', frame)
            self._has_frame_number = False
            return

        self.basename = basename
        self.frame_number = int_f
        self.paddlen = len(frame)
        self._has_frame_number = True

    def padding_str(self):
        hashs, ats = divmod(self.paddlen or 1, 4)
        return (hashs*'#')+(ats*'@')
        
    def full_basename(self, at_frame=None):
        ret = self.basename
        
        at_frame = at_frame or self.frame_number
        
        if at_frame is not None:
            frame_num = str(at_frame).zfill(self.paddlen or 0)
            ret += frame_num
        
        elif self.first != -1 or self.last != -1:
                ret += self.padding_str()
                
        if self.extension is not None:
            ret += '.'+self.extension
            
        return ret

    def display_name(self, at_frame=None, with_range=True):
        d = self.dirname
        if d:
            d+='/'
        basename = self.full_basename(at_frame)
        if at_frame is None and with_range and self.first != -1 and self.last != -1:
            basename += ' [%i->%i]' % (self.first, self.last)
        return '%s%s' % (d, basename)
    
    def get_folder(self):
        if self.is_dir():
            return self.full_path()
        return os.path.dirname(self.full_path())
    
    def full_path(self, at_frame=None):
        rp = self.root_path
        if rp:
            rp += '/'
        dn = self.dirname
        if dn:
            dn += '/'
        return '%s%s%s' % (rp, dn, self.full_basename(at_frame))
    
    def attr_name(self):
        ret = str(self.display_name(at_frame=None, with_range=False))
        for c in '-/ .@#$[]()+~=':
            ret = ret.replace(c, '_')
        if ret[0].isdigit() or ret[0] == '_':
            ret = 'x_'+ret
        return ret
        
    def to_seq(self):
        '''
        Returns the Entry for the sequence containing this Entry, or None
        '''
        #print('TO SEQ', self.full_name())
        
        # Be sure that frame number is extracted:
        self.use_frame_number()
        if self.frame_number is None:
            return None
        ret = self.__class__(self.root_path, self.dirname, self.basename, self.extension, self.paddlen)
        return ret
    
    def to_frame(self, frame_number):
        ret = self.__class__(self.root_path, self.dirname, self.basename, self.extension, self.paddlen)
        ret.frame_number = frame_number
        ret._has_frame_number = True
        return ret
    
    def get_first_frame(self):
        if self.frames:
            frame = sorted(self.frames)[0]
            return self.to_frame(frame)
        return self
    
    def add_frame(self, frame_number):
        self.frames.add(frame_number)
        if self.first == -1 or frame_number < self.first:
            self.first = frame_number
        if self.last == -1 or frame_number > self.last:
            self.last = frame_number
    
    def content(self, show_sequences=True):
        '''
        Returns an unsorted list of sub entries
        '''
        if self.frames:
            return [ self.to_frame(i) for i in self.frames ]
        
        elif self.first != -1 or self.last != -1:
            return [ self.to_frame(i) for i in range(self.first, self.last+1) ]
        
        path = self.full_path()
        if os.path.isdir(path):
            seqs = {}
            files = []
            names = sorted(os.listdir(path))
            for name in names:
                entry = self.from_path(self.root_path, path, name)
                if show_sequences:
                    seq = entry.to_seq()
                    if seq is None:
                        files.append(entry)
                    else:
                        key = seq.display_name()
                        try:
                            seq = seqs[key]
                        except KeyError:
                            seqs[key] = seq
                        seq.add_frame(entry.frame_number)
                else:
                    files.append(entry)
            content = seqs.values()+files
            return content
        
        return []
    
             

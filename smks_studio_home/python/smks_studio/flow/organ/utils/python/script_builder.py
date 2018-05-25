'''

    Utility to programmatically build pyhon script 


'''
import os
import inspect 

class Block(object):
    
    def __init__(self, parent):
        super(Block, self).__init__()
        self._parent = parent
        if self._parent is not None:
            self._parent._blocks.append(self)
    
    def to_script(self, header, body, footer):
        raise NotImplementedError()
    
class FromImport(Block):
    
    def __init__(self, parent, from_name, name):
        super(FromImport, self).__init__(parent)
        self.from_name = from_name
        self.name = name

    def to_script(self, header, body, footer):
        header.append(
            'from %s import %s' % (self.from_name, self.name)
        )
        
class Import(Block):
    
    def __init__(self, parent, name, as_name=None):
        super(Import, self).__init__(parent)
        self.name = name
        self.as_name = as_name

    def to_script(self, header, body, footer):
        if self.as_name is not None:
            header.append(
                'import %s as %s' % (self.name, self.as_name)
            )
        else:
            header.append(
                'import %s' % (self.name)
            )

class DocString(Block):
    
    def __init__(self, parent, docstring, in_header=False):
        super(DocString, self).__init__(parent)
        self._docstring = docstring
        self._in_header = in_header
        
    def to_script(self, header, body, footer):
        l = body
        if self._in_header:
            l = header
        
        l.append(
            "'''\n"+self._docstring+"\n'''\n"
        )
        
class FunctionRef(object):
    
    def __init__(self, function_block):
        super(FunctionRef, self).__init__()
        self._function_block = function_block
    
    def __call__(self, *args, **kwargs):
        fn = self._function_block.get_function_name()
        call = self._function_block._parent.add_call(fn, *args, **kwargs)
        return call

class Function(Block):

    def __init__(self, parent, function):
        super(Function, self).__init__(parent)
        if not inspect.isfunction(function):
            raise ValueError('Cannot add function %r in script, not a function.' % (function,))
        self.function = function
    
    def get_function_name(self):
        return self.function.__name__
    
    def to_script(self, header, body, footer):
        indented_code = inspect.getsource(self.function)#.rstrip()
        lines = indented_code.split('\n')           
        indent_len = (
            len(lines[0]) - len(lines[0].lstrip())
        )
        code_lines = [ l[indent_len:] for l in lines ]
        
        while code_lines and code_lines[0].startswith('@'):
            if (
                not code_lines[0].startswith('@staticmethod')
                and not code_lines[0].endswith('.add_function')
                ):
                raise Exception(
                    'Decorator %r found on function %r (not supported)' % (
                        code_lines[0], self.function
                    )
                )
            code_lines.pop(0)

        body.append('\n'+'\n'.join(code_lines))
    
class Call(Block):
    
    def __init__(self, parent, function_name, args, kwargs):
        super(Call, self).__init__(parent)
        self._if = None
        self.function_name = function_name
        self.args = args
        self.kwargs = kwargs

    def _args_script(self, args, kwargs):
        args = ', '.join(
                    [ repr(a) for a in args ]
                    +[ '%s=%r' % (k,v) for k, v in kwargs.items() ]
                )
        if len(args)>30:
            args = '\n    '+args.replace(', ', ',\n    ')+'\n'

        return args

    def to_script(self, header, body, footer):
        args = self._args_script(self.args, self.kwargs)
        call = '%s(%s)' % (self.function_name, args)

        if self._if is not None:
            if_call = '%s(%s)' % (
                self._if.function_ref._function_block.get_function_name(),
                self._args_script(self._if.args, self._if.kwargs)
            )
            negate = self._if.negate and 'not ' or ''
            body.append('if %s%s:\n    %s' % (negate, if_call, call))
        else:
            body.append(call)

    def only_if(self, function_ref):
        self._if = If(function_ref)
        return self._if

    def only_if_not(self, function_ref):
        self._if = If(function_ref)
        self._if.negate = True
        return self._if

class If(object):
    
    def __init__(self, function_ref):
        super(If, self).__init__()
        self.function_ref = function_ref
        self.negate = False
        self.args = ()
        self.kwargs = {}

    def __call__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
    
class Separator(Block):
    
    def __init__(self, parent, label=None, char='-'):
        super(Separator, self).__init__(parent)
        self.label = label
        self.char = char
    
    def to_script(self, header, body, footer):
        body.append('\n#'+40*self.char+(self.label or ''))

class Include(Block):
    
    def __init__(self, parent, filename, namespace=None):
        super(Include, self).__init__(parent)
        self.filename = filename
        self.namespace = namespace
        if not os.path.isfile(filename):
            raise Exception('Cannot include unexistin file '+filename)
    
    def to_script(self, header, body, footer):
        with open(self.filename, 'r') as fh:
            content = fh.readlines()
        
        body.append('# Include from '+self.filename)
        if not self.namespace:
            body.append(''.join(content))
            body.append('# End of Include\n')
            
        else:
            body.append('''
class AllStaticmethods(type):

    def __new__(cls, name, bases, local):
        for n, o in local.items():
            if callable(o):
                local[n] = staticmethod(o)
        return type.__new__(cls, name, bases, local)
'''
            )
            body.append('class %s:' % (self.namespace,))
            body.append('\n    __metaclass__ = AllStaticmethods')
            for line in content:
                body.append('    '+line.rstrip())
                
class Comment(Block):
    
    def __init__(self, parent, text):
        super(Comment, self).__init__(parent)
        self.text = text
    
    def to_script(self, header, body, footer):
        body.append('#'+self.text.replace('\n', '\n#'))
        
class Builder(object):
    
    def __init__(self, docstring=None):
        super(Builder, self).__init__()
        
        self._blocks = []
        
        if docstring:
            self.add_docstring(docstring, in_header=True)
    
    def add_docstring(self, docstring, in_header=False):
        DocString(self, docstring, in_header=in_header)
        
    def add_from_import(self, from_name, name):
        for b in self._blocks:
            if isinstance(b, FromImport) and (b.from_name, b.name) == (from_name, name):
                return
        FromImport(self, from_name, name)
        
    def add_import(self, name, as_name=None):
        for b in self._blocks:
            if isinstance(b, Import) and (b.name, b.as_name) == (name, as_name):
                return
        Import(self, name, as_name)
        
    def add_function(self, function):
        for b in self._blocks:
            if isinstance(b, Function) and b.function == function:
                return FunctionRef(b)
        b = Function(self, function)
        return FunctionRef(b)
    
    def add_call(self, function_name, *args, **kwargs):
        return Call(self, function_name, args, kwargs)
    
    def add_separator(self, label=None, char='-'):
        Separator(self, label, char)
    
    def include(self, filename, namespace=None):
        Include(self, filename, namespace)
    
    def add_comment(self, text):
        Comment(self, text)
        
    def to_script(self):
        header = []
        body = []
        footer = []
        
        for block in self._blocks:
            block.to_script(header, body, footer)
        
        header += ['\n']
        body += ['\n']
        footer += ['\n']
        
        return '\n'.join((
            '\n'.join(header),
            '\n'.join(body),
            '\n'.join(footer),
        ))
        
        


def test():
    
    builder = Builder('''
    This is a test 
    for the pyhong code Builder...
''')

    builder.add_import('os')
    
    @builder.add_function
    def F(a, b, c):
        print('Calling F(%s, %s, %s)' % (a,b,c))
        print('and os is:', os )
    F(0,0,0)
    
    builder.add_call('F', 1, 2, 3)

    def F(a, b, c):
        print('Calling new F(%s, %s, %s)' % (a,b,c))
    f = builder.add_function(F)
    f = builder.add_function(F)
    f(4,5,6)
    
    class C:
        @staticmethod
        def Static():
            print('STATIC METH!')
    static = builder.add_function(C.Static)
    static()

    @builder.add_function
    def test(a):
        return a > 0

    @builder.add_function
    def doit(txt):
        print(txt+' done')

    doit('job').only_if(test)(0)

    print(builder.to_script())

if __name__ == '__main__':
    test()
    
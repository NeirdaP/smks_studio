

import os

try:
    import nuke
except ImportError:
    pass # not executed in nuke


class Error(Exception):
    pass

class Log(object):
    class Status:
        class Info:
            value = 0
        class Ok:
            value = 1
        class Warning:
            value = 2
        class Error:
            value = 3
    
    class NameSpace(object):
        pass
    
    def __init__(self, title):
        super(Log, self).__init__()
        self.title = title
        self.entries = []
        self.status = Log.Status.Ok
        self.vars = Log.NameSpace()
        self._progress = None
        
    def __str__(self):
        return (
            '\n'.join([ '%-10s: %s' % (status.__name__, txt) for txt, status in self.entries ])
        )
    
    def _append(self, text, status):
        self.entries.append((text, status))
        if status.value > self.status.value:
            self.status = status

    def set_progress(self, title, step, nb_step):
        if self._progress:
            self._progress.setMessage(title)
            self._progress.setProgress((step*100)/nb_step)
        print('Progress: %s/%s %s' % (step, nb_step, title))
        
    def Info(self, *args):
        txt = ' '.join([ str(i) for i in args ])
        self._append(txt, status= Log.Status.Info)
        
    def Ok(self, *args):
        txt = ' '.join([ str(i) for i in args ])
        self._append(txt, status= Log.Status.Ok)
        
    def Warning(self, *args):
        self._append(' '.join([ str(i) for i in args ]), status= Log.Status.Warning)
        
    def Error(self, *args):
        txt = ' '.join([ str(i) for i in args ])
        self._append(txt, status= Log.Status.Error)
        raise Error(txt)
    
def _check_path(path, log):
    log.vars.path = path
    
    if '/WORK/' in path:
        log.Warning('The path is in "WORK" (should be in SYSTEM/RVS/REPO...).')
            
def _check_version(path, log):
    log.set_progress('Checking Version', 1, 2)

    dir_basename = os.path.basename(os.path.dirname(path))
    log.vars.dir_basename = dir_basename

    if not dir_basename.startswith('VALID='):
        if '=' in dir_basename:
            version, _ = dir_basename.split('=', 1)
            log.Warning('The version is not Valid:', version)
        else:
            log.Warning('No version found in the path.')
    else:
        log.Ok('Version is VALID')

def _render_file_exists(f):
    if not os.path.exists(f):
        return False
    if os.path.getsize(f) < 2:
        return False
    return True

def _check_frames(path, start, end, log):
    start = int(start)
    end = int(start)

    log.vars.start = start
    log.vars.end = end

    log.set_progress('Checking Frames', 1, 2)

    dirname, basename = os.path.split(path)
    log.vars.basename = basename
    if basename.count('.') < 2:
        log.Error('The sequence is not like <name>.<padding>.<ext>, cannot check it')
    
    name, padder, ext = basename.rsplit('.', 2)
    if padder.isdigit() or '#' in padder:
        padder = '%0'+str(len(padder))+'i'
    
    miss_blocks = []
    curr_miss_block = None
    nb = (end+1)-start

    i = start
    for i in range(start, end+1):
        log.set_progress('Checking Frame %i' % (i,), i, nb)
        f = ('%s/%s.'+padder+'.%s')%(dirname, name, i, ext)
        print(f)
        if not _render_file_exists(f):
            if curr_miss_block is None:
                curr_miss_block = []
                miss_blocks.append(curr_miss_block)
                curr_miss_block.append(i)
        else:
            if curr_miss_block is not None:
                curr_miss_block.append(i-1)
                log.Warning('Missing frame(s):', curr_miss_block)
                curr_miss_block = None
    if curr_miss_block is not None:
        curr_miss_block.append(i-1)
        log.Warning('Missing frame(s):', curr_miss_block)
        
    log.vars.missing_frame_blocks = miss_blocks
    if not miss_blocks:
        log.Ok('All frames OK.')
    else:
        log.Warning('There are %i missing frames blocks' % (len(miss_blocks)))
        rl = []
        for s, e in miss_blocks:
            if s == e:
                rl.append('%i' % (s,))
            else:
                rl.append('%i-%i' % (s,e))
        log.Info('Smedge range to re-submit:\n    ', ', '.join(rl))

def _check_read(read, log):
    log.title = read.name()
    path = read['file'].getValue()

    _check_path(path, log)
    _check_version(path, log)
    _check_frames(path, read['first'].getValue(), read['last'].getValue(), log)
    
def _check_input(node, log):
    read = node.input(0)
    if not read.Class() == 'Read':
        log.Error("The node %r is not a Read node"%(read.name(),))
    _check_read(read, log)
    
def check_input(node):
    log = Log('Check')
    progress = nuke.ProgressTask("SMKS Read Check")
    progress.setMessage('Checking')
    log._progress = progress
    
    try:
        _check_input(node, log)
    except Error, err:
        pass
    
    show_log(log)
#    txt = str(log)
#    print txt
#    nuke.message(txt)

def check_read(read, do_show_log=True):
    log = Log('Check')
    progress = nuke.ProgressTask("SMKS Read Check")
    progress.setMessage('Checking')
    log._progress = progress
    
    try:
        _check_read(read, log)
    except Error:
        pass
    
    if do_show_log:
        show_log(log)
    return log

def check_reads(reads):
    logs = []
    for read in reads:
        logs.append(check_read(read, False))
    
    show_logs(logs)

def show_log(log):
    show_logs([log])
    
def show_logs(logs):
    dialog = nuke.Panel('Read Check')
    for log in logs:
        #dialog.addKnob(nuke.Text_Knob('', '', log.title+' [Check status is "'+log.status.__name__+'"]'))
        label = '%s (%s)' % (log.title, log.status.__name__)
        dialog.addMultilineTextInput(label, str(log))
    dialog.addButton('Close')
    dialog.setWidth(800)
    print('--------->', dialog.show())
    
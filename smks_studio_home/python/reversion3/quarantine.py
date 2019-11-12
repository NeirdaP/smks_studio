'''

    A command line tool to move revisions to a quarantine folder.

'''
from __future__ import print_function

import sys
import os
import traceback
from collections import defaultdict
import datetime
import argparse  # @UnresolvedImport


DEFAULT_QUARANTINE_PATH = '../QUARANTINE'


def warn_err(msg):
    traceback.print_exc()
    print('!!! WARNING !!!!:\n  ', msg)
    

def err_and_exit(err_message):
    print('!!! ERROR !!!:\n   ', err_message)
    print('')
    sys.exit(2)
    

def get_args_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("repo_path", help='Path of the Reversion Repository to traverse.')
    
    parser.add_argument(
        '-q', '--quarantine-path', default=DEFAULT_QUARANTINE_PATH,
        help='Path for the quarantine. May be absolute or relative to repo_path. Defaults to '+DEFAULT_QUARANTINE_PATH
    )
    parser.add_argument(
        '-s', '--sub_path', default='', 
        help='Sub Path in the Reversion Repository to traverse.'
    )
    parser.add_argument(
        '-n', '--dry-run', action='store_true', 
        help='Dont actually move files, just report what would have been done.'
    )
    
    return parser

def parse_args():
    parser = get_args_parser()
    args = parser.parse_args()
    print(repr(args))
    return args

def ensure_quarantine_path_exits(path):
    if os.path.isdir(path):
        return
    
    if os.path.exists(path):
        err_and_exit('Cannot create Quarantine path:' + path)
    
    os.makedirs(path)
    
class RepoDir(object):
    def __init__(self, repo_path, path, repo_relative_path, dirnames, filenames, quarantine_path):
        super(RepoDir, self).__init__()
        
        self.repo_path = repo_path
        self.path = path
        self.repo_relative_path = repo_relative_path
    
        self.dirnames = dirnames
        self.filenames = filenames

        self.quarantine_path = quarantine_path
        
def repo_walk(repo_path, sub_path, quarantine_path):
    '''
    Yields RepoDir(repo_path, path, repo_relative_path, dirnames, filenames)
    for the project repository sub_path.
    where:
        repo_path is the repository path.
        path is the absolute path of a folder in the repository
        repo_relative_path is the same path relative to the repository
        dirnames is the list of directories in this path
        filenames is the list of files in this path
        
    modifications of the dirnames variable will affect the
    visited folder (see os.walk doc)
    '''
    if os.path.isabs(sub_path):
        err_and_exit('Sub path must be a relative path.')
    
    lrp = len(repo_path)
    root_path = os.path.join(repo_path, sub_path)

    print('Walking under', root_path)
    if not os.path.isdir(root_path):
        err_and_exit('No such directory')
        return

    for path, dirnames, filenames in os.walk(root_path):
        repo_relative_path = path[lrp:].lstrip('/')
        yield RepoDir(
            repo_path, path, repo_relative_path, dirnames, filenames, quarantine_path
        )

def do_quarantine(repo_path, quarantine_path, sub_path, dry_run=False):
    root_path = os.path.normpath(os.path.join(repo_path, sub_path))
    print('Processing path:', root_path)
    if not os.path.exists(root_path):
        err_and_exit('The repo (sub)path does not exists.')
        
    abs_quarantine_path = os.path.normpath(os.path.join(repo_path, quarantine_path))
    quarantine_path_exists = os.path.exists(quarantine_path)
    date_dir = datetime.datetime.now().strftime('%y-%m-%d_%Hh%M')
    dated_quarantine_path = os.path.join(abs_quarantine_path, date_dir)
    print('Quarantine path:', dated_quarantine_path, not quarantine_path_exists and '(will be created)' or '')
    
    if dry_run:
        print(' -> DRY RUN !')
    print('')
    
    if not dry_run:
        ensure_quarantine_path_exits(dated_quarantine_path)
        
    try:
        for repo_dir in repo_walk(repo_path, sub_path, dated_quarantine_path):
            try:
                do_path_quarantine(repo_dir, dry=dry_run)
            except KeyboardInterrupt:
                pass
            except Exception as err:
                warn_err('in path %r:\n%s' % (repo_dir.path, err))
    except KeyboardInterrupt:
        err_and_exit('Operation Stopped.')

def do_path_quarantine(repo_dir, dry=False):
    
    # - Prevent walk into .rvs folders and process them:
    if '.rvs' in repo_dir.dirnames:
        repo_dir.dirnames.remove('.rvs')
        do_rvs_parent_path(repo_dir, dry=dry)
        
    # - Prevent walk into dotted folder ('.*')
    for name in list(repo_dir.dirnames): 
        if name.startswith('.'):
            repo_dir.dirnames.remove(name)
            
def do_rvs_parent_path(repo_dir, dry):
    print('#-', repo_dir.repo_relative_path+'/.rvs/')
    
    DIR, FILE = 1, 2
    for name in os.listdir(os.path.join(repo_dir.path, '.rvs')):
        found = None
        if name in repo_dir.dirnames:
            repo_dir.dirnames.remove(name)
            found = DIR
        elif name in repo_dir.filenames:
            repo_dir.filenames.remove(name)
            found = FILE
        if not found:
            do_headless_rvs(repo_dir, name, is_dir=found==dir, dry=dry)
        else:
            do_rvs_item(repo_dir, name, is_dir=found==dir, dry=dry)

def do_headless_rvs(repo_dir, name, is_dir, dry):
    print(' Headless', name, '(not handled yet)')

def do_rvs_item(repo_dir, name, is_dir, dry):
    print('    ', name)

    vers_path = os.path.join(repo_dir.path, '.rvs', name, 'versions')
    versions = os.listdir(vers_path)
    
    rev_to_vers = defaultdict(list)
    rev_to_user_work = defaultdict(list)
    for version in versions:
        l = os.readlink(vers_path+'/'+version)
        rev = os.path.basename(l)
        if version.startswith('WORK_'):
            rev_to_user_work[rev].append(version)
        else:
            rev_to_vers[rev].append(version)
            
    revs_path = os.path.join(repo_dir.path, '.rvs', name, 'revisions')
    repo_relative_revs_path = os.path.join(repo_dir.repo_relative_path, '.rvs', name, 'revisions')
    revisions = os.listdir(revs_path)
    for revision in revisions:
        if revision not in rev_to_vers:
            if revision in rev_to_user_work:
                clean_up_quarentined_version(vers_path, rev_to_user_work[revision], dry)
            put_to_quarantine(
                repo_dir.quarantine_path, 
                repo_dir.repo_path, 
                repo_relative_revs_path, revision, 
                is_dir, dry
            )

    return


    from reversion import client #@UnresolvedImport from SupaDev
    c = client.Client('rvs_user')
    dir = os.path.join(named_repo.path, repo_dir)
    c.set_item(dir, name) 
    
    locker = c.get_locker()
    try:
        data, col_ids, row_ids = c.get_entries(
            False, lambda nb_step, curr_step, msg: qrtn.log('    ->', msg, '%i/%i' % (curr_step, nb_step))
        )
        for d in data:
            #print(locker, d.name, d.type, d.owner, d.vers)
            if d.vers:
                print('     keep version(s)', d.vers)
                continue
            if locker and 'working' in d.name:
                print('     keep locked working' )
                continue
            
            if d.type == 'w':
                acq_path = os.path.join(repo_dir, '.rvs', name, 'workspaces', d.name)
            else:
                acq_path = os.path.join(repo_dir, '.rvs', name, 'revisions', d.name)
            #print('   ', acq_path)
            acq_dir, acq_name = os.path.split(acq_path) # b/c d.name may have '/' 
            #print('      ', os.path.exists(os.path.join(named_repo.path, acq_dir, acq_name)))
            qrtn.acquire(named_repo, acq_dir, acq_name, isdir=True)
    except:
        print('WARING: Error checking reversionned %s/%s' % (repo_dir, name))
        print('Skipped file...')

def clean_up_quarentined_version(version_path, versions_to_clean, dry):
    '''
    When we put to quarantine a revision having a version, we should remove the version link.
    - BUT -
    If we do so, getting the revision back from quarantine will not show the version is was having
    before. So we keep the dangling version list and hope rvsfs and client won't complain :} 
    '''
    print('Cleaning up version before quarantinize the revision:', versions_to_clean)
    if not dry:
        pass

def put_to_quarantine(quarantine_path, repo_path, repo_relative_path, name, is_dir, dry):
    print('Sending to Quarantine', repo_relative_path, name)

    src = os.path.join(repo_path, repo_relative_path, name)
    if not os.path.exists(src):
        if os.path.islink(src):
            warn_err('Quarantine source is a broken link...')
        else:
            err_and_exit('Quarantine source does not exists: %r' % (src,))
    
    dst_dir = os.path.join(quarantine_path, repo_relative_path)
    if not os.path.exists(dst_dir):
        if not dry:
            os.makedirs(dst_dir)
    
    dst = os.path.join(dst_dir, name)
    if os.path.exists(dst):
        err_and_exit('Quarantine destination already exists: %r' % (dst,))
    
    print(' ->', dst)
    if not dry:
        os.rename(src, dst)



if __name__ == '__main__':
    options = parse_args()
    do_quarantine(**vars(options))
    
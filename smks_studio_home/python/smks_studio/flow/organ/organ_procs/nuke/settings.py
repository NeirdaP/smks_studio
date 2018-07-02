'''

    Project Settings for Nuke Scripts

'''

import os

import nuke

import smks.named


def install():
    print('Installing Setting Module', __name__)
    nuke.addOnScriptLoad(on_script_load)

def on_script_load():
    print("Loading setting for this script.")
    path = nuke.root()['name'].value()
    named = smks.named.Store.from_path(path)

    settings = get_settings(named)
    apply_settings(settings)

def get_settings(named):
    proj = smks.named.Project.from_env()
    
    if named is None:
        settings = proj.settings()
        format_name = '%s: default' % proj.name
    else:
        film = named.find_key('Film')
        if film is not None:
            settings = film.settings()
            format_name = '%s: %s' % (proj.name, film.name)
        else:
            settings = proj.settings()
            format_name = '%s: default' % proj.name
            
    settings['Nuke_User_Away'] = proj / 'AWAY' / 'Users' / os.environ['USERNAME'] / 'Nuke'
    settings['Nuke_Format_Name'] = format_name
    return settings

def apply_settings(settings):
    print('Applying Settings.')
    
    frame_rate = settings.get('FrameRate') or 25
    print('   FrameRate: %r'%frame_rate)
    nuke.root()['fps'].setValue(frame_rate)
    
    w = settings.get('Width', 10)
    h = settings.get('Height', 10)
    par = settings.get('PixelAspectRatio', 1.0)
    fn = settings.get('Nuke_Format_Name', 'SUPA_DEFAULT')
    print('   Width: %r'%w)
    print('   Height: %r'%h)
    print('   PixelAspectRatio: %r'%par)
    if -1 not in (w, h):
        proj_format = None
        for format in nuke.formats():
            if format.name() == fn:
                proj_format = format
                break
        if proj_format is None:
            proj_format = nuke.addFormat('%s %s %s %s' % (w, h , par, fn))
        proj_format.setPixelAspect(par)
        proj_format.setWidth(w)
        proj_format.setHeight(h)
        
        nuke.root()['format'].setValue(fn)
        
    user_away_path = settings.get('Nuke_User_Away')
    if user_away_path is not None:
        print('   Ensuring the user away path exists:', user_away_path.path)
        user_away_path.create()

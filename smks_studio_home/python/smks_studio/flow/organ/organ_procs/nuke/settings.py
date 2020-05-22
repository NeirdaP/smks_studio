'''

    Project Settings for Nuke Scripts

'''

import os

import nuke


def install():
    nuke.addOnScriptLoad(on_script_load)


def on_script_load():
    import smks.named
    path = nuke.root()['name'].value()
    named = smks.named.Store.from_path(path)

    settings = get_settings(named)
    apply_settings(settings)


def get_settings(named):
    import smks.named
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
    frame_rate = settings.get('FrameRate') or 25
    nuke.root()['fps'].setValue(frame_rate)
    
    w = settings.get('Width', 10)
    h = settings.get('Height', 10)
    par = settings.get('PixelAspectRatio', 1.0)
    fn = settings.get('Nuke_Format_Name', 'SUPA_DEFAULT')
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
        user_away_path.create()


def set_ocio_config(image_settings):
    color_config = image_settings.get("ocio_config_file")
    if not color_config or not os.path.exists(color_config):
        raise RuntimeError("OCIO Config is invalid (%r)" % color_config)
    print("OCIO Config: %r %r" %
          (image_settings.get("rendering_color_space"), image_settings.get("monitor_color_space")))
    print(nuke)
    nuke.root()["colorManagement"].setValue("OCIO")
    if not os.getenv("OCIO"):
        nuke.root()["OCIO_config"].setValue("custom")
        nuke.root()["customOCIOConfigPath"].setValue(color_config.replace('\\', '/'))
    nuke.root()["workingSpaceLUT"].setValue("ACES/" + image_settings.get("rendering_color_space"))
    nuke.root()["monitorLut"].setValue("ACES/" + image_settings.get("monitor_color_space"))
    nuke.root()["int8Lut"].setValue("Utility - sRGB - Texture")
    nuke.root()["int16Lut"].setValue("ACES/" + image_settings.get("rendering_color_space"))
    nuke.root()["floatLut"].setValue("ACES/" + image_settings.get("rendering_color_space"))

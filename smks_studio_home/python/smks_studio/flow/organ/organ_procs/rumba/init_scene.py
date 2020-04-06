def run(args):
    import rumba
    from kernel import Framework, export_to_alembic  # non-documented api

    try:
        from . import rumba_utils
    except (ImportError, ValueError):
        import rumba_utils
    import json
    framework = Framework.instance()
    framework_doc = framework.get_current_document()

    anim_scene = args[0].strip('-')
    params = json.loads(args[1])
    settings = params.get("settings", dict())
    print(anim_scene, params)
    framework.fps.get_input().set_float(settings.get('frame_rate', 24.0))

    for alembic in params.get("alembics_input", []):
        try:
            rumba.reference(rumba.active_document(), alembic, "")
        except Exception as e:
            print(str(e))

    for asset in params.get("assets", []):
        try:
            rumba.reference(rumba.active_document(), asset[6], asset[4])
        except Exception as e:
            print(str(e))

    framework_doc.set_start_frame(settings.get('start', 0))
    framework_doc.set_end_frame(settings.get('end', 100))
    framework_doc.set_range_start_frame(settings.get('start', 0))
    framework_doc.set_range_end_frame(settings.get('end', 100))
    rumba_utils.save(anim_scene)

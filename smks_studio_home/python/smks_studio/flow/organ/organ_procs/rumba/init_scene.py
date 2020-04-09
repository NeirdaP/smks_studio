def run(args):
    import rumba
    import os
    from kernel import Framework, export_to_alembic  # non-documented api

    try:
        from . import rumba_utils
    except (ImportError, ValueError):
        import rumba_utils
    import json
    framework = Framework.instance()

    anim_scene = args[0].strip('-')
    params = json.loads(args[1])
    settings = params.get("settings", dict())
    print(anim_scene, params)
    framework.fps.get_input().set_float(settings.get('frame_rate', 24.0))

    doc = rumba.active_document()
    existing = dict()
    override = settings.get("override", False)
    for node in doc.children():
        existing[node.name()] = node.type_name()
        print("%s=%s" % (node.name(), node.type_name()))

    for alembic in params.get("alembics_input", []):
        try:
            node_name = os.path.basename(alembic)
            node_name = os.path.splitext(node_name)[0].replace('=', '_').title()
            if node_name in existing:
                if override:
                    pass  # remove node
                else:
                    continue
            rumba.reference(rumba.active_document(), alembic, node_name)
        except Exception as e:
            print(str(e))

    for asset in params.get("assets", []):
        try:
            node_name = asset[4]
            if node_name in existing:
                if override:
                    pass  # remove node
                else:
                    continue
            rumba.reference(rumba.active_document(), asset[6], node_name)
        except Exception as e:
            print(str(e))

    doc.start_frame.set_value(settings.get('start', 0))
    doc.end_frame.set_value(settings.get('end', 100))
    doc.range_start_frame.set_value(settings.get('start', 0))
    doc.range_end_frame.set_value(settings.get('end', 100))
    rumba_utils.save(anim_scene)

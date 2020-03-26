def run(args):
    import rumba
    import json
    anim_scene = args[0]
    params = json.loads(args[1])
    print(anim_scene, params)
    for alembic in params.get("alembics_input", []):
        try:
            rumba.reference(rumba.active_document(), alembic, "")
        except Exception as e:
            print(str(e))

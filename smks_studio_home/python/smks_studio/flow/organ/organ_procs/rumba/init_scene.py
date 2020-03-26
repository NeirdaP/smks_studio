def run(args):
    import rumba
    import json
    anim_scene = args[0]
    params = json.loads(args[1])
    print(anim_scene, params)
    for alembic in params.get("alembics_input", []):
        rumba.reference(rumba.active_document(), alembic, "")

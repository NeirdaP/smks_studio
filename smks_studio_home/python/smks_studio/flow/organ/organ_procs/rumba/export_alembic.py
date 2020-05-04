def run(args):
    import json
    import rumba
    import rumbapy
    import rumba_alembic

    doc = rumba.active_document()

    nodes = []  # nodes to export
    nodes_group = dict()

    settings = json.loads(args[3])
    rumbapy.settings.set_setting("animation.step", settings.get('block', False))

    for node in doc.children():
        if node.is_reference_root():
            if not node.is_reference_loaded():
                rumba.modify_begin("Load Reference")
                try:
                    node.load_reference()
                except:
                    pass
                finally:
                    rumba.modify_end()

        if not node.has_plug('visible') or not node.visible.as_bool():
            continue

        bksn_nodes = [child for child in node.children() if 'BKSN' in child.name() and child.has_plug('content')]
        if not bksn_nodes:
            continue
        for bksn in bksn_nodes:
            bksn_content = bksn.plug("content").as_string()

            try:
                for to_bake_node in bksn_content.split(';'):
                    to_bake_node = node.child(to_bake_node)
                    nodes.append(to_bake_node)
                    nodes_group[to_bake_node.full_document_name()] = node.name()
            except RuntimeError:
                print("%r is not available for %r" % (bksn_content, node.name()))

    def progress_visitor(ratio, message):
        print("Progress: %s - %s" % (ratio, message))

    rumba_alembic.export_nodes(args[0].strip('-'), nodes, first_frame=int(args[1]),
                               frame_count=int(args[2])-int(args[1])+1,
                               progress=progress_visitor)

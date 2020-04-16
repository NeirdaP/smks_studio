def run(args):
    import rumba
    import rumba_alembic

    doc = rumba.active_document()

    nodes = []  # nodes to export

    for node in doc.children():
        bksn_nodes = [child for child in node.children() if 'BKSN' in child.name() and child.has_plug('content')]
        if not bksn_nodes:
            continue
        for bksn in bksn_nodes:
            bksn_content = bksn.plug("content").as_string()
            try:
                nodes.append(node.child(bksn_content))
            except RuntimeError:
                print("%r is not available for %r" % (bksn_content, node.name()))

    rumba_alembic.export_nodes(args[0].strip('-'), nodes, first_frame=int(args[1]),
                               frame_count=int(args[2])-int(args[1]))

def run(args):
    import rumba
    from kernel import Framework, export_to_alembic  # non-documented api

    try:
        from . import rumba_utils
    except (ImportError, ValueError):
        import rumba_utils

    print("Export to %s" % args[0].strip('-'))
    rumba_utils.export_alembic(args[0].strip('-'), int(args[1]), int(args[2]))
    print("Export Ended")

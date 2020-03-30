def save(filename):
    import kernel  # non-documented api
    doc = kernel.Framework.instance().get_current_document()
    doc.save(filename)


def export_alembic(filename, start=-1, end=-1):
    from kernel import Framework, export_to_alembic # non-documented api
    framework = Framework.instance()
    doc = framework.get_current_document()
    if start < 0:
        start = doc.start_frame.as_int()
    if end < 0:
        end = doc.end_frame.as_int()
    export_to_alembic(doc, filename, start, end, framework.fps.as_float())

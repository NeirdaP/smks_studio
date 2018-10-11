def _print_help():
    logging.info("CloDE UI:\n"
                 "usage:\n"
                 "\tsfr.gui <data_file>\n\n"
                 "\t<data_file>: File describing files to clone and expression to change before cloning, "
                 "use sfr.Descriptor class for creating this file")
    exit(1)


if __name__ == '__main__':
    import sys
    import logging

    from qtpy import QtWidgets

    from window import Window
    from descriptor import Descriptor

    logging.basicConfig(stream=sys.stdout, format="%(levelname)s: %(message)s")
    logging.root.name = 'Asset Cloning'

    app = QtWidgets.QApplication(sys.argv)

    file_to_read = ''
    try:
        file_to_read = sys.argv[1]
    except IndexError:
        logging.error("Please use this command with a file argument")
        _print_help()

    if file_to_read in ("-h", "--help"):
        _print_help()

    data = Descriptor(file_to_read)

    if not data.files:
        logging.error("The file %r is invalid" % file_to_read)
        _print_help()

    window = Window()
    window.set_data(data)
    window.resize(1000, 700)
    window.setWindowTitle("SFR")

    window.show()

    try:
        exit(app.exec_())
    except RuntimeError:
        import traceback
        logging.error(traceback.format_exc())

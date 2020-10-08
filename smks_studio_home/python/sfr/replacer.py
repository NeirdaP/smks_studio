from six import string_types
from sfr.file_tree_model import FileNode


def process_cloning(data):
    """
    :param data: Data Descriptor
    """
    import time
    import os
    import shutil

    file_nodes = []
    replacement = []

    if isinstance(data, string_types):
        data = Descriptor(data)

    for wildcard, replacing_text in data.replacement.items():
        print("Use replacement pattern %s -> %s" % (wildcard, replacing_text))
        replacement.append((wildcard, replacing_text))

    root = FileNode('')
    for source, destination in data.files.items():
        source_node = FileNode(source).leafs()[0]
        destination_node = FileNode(destination).leafs()[0]
        if source_node.is_file():
            source_node.set_finder(replacement)
            file_nodes.append((source_node, destination_node))
    print("Files are:\n-%s\n" %
          '\n-'.join((" %s -> %s" % (source.path, destination.path) for source, destination in file_nodes)))

    i = 0
    last = len(file_nodes)
    files_count = len(file_nodes)
    for source, destination in file_nodes:
        print("Compute file %d/%d: %s from %s" % (i+1, last, destination.path, source.path))
        if not source.skipped() and not destination.skipped() and source.finder:
            try:
                os.makedirs(os.path.dirname(destination.path))
            except OSError:
                pass
            try:
                with open(destination.path, 'w') as fs:
                    result = source.finder.result()
                    if result:
                        fs.write(result)
                    else:
                        fs.close()
                        raise RuntimeError("Cannot process replacement in %r" % source.path)
            except (UnicodeError, OSError, RuntimeError) as e:
                print(str(e))
                try:
                    print("Copy without replacement")
                    shutil.copyfile(source.path, destination.path)
                except Exception as e:
                    print(str(e))
            except Exception as e:
                print(str(e))
        time.sleep(0.6)  # let the time to abort if wanted
        i = i + 1
    print("Compute %r files done." % files_count)


def get_args_parser():
    import argparse
    parser = argparse.ArgumentParser(
        prog='SFR',
        description="SFR UI:\n"
                     "usage:\n"
                     "\tsfr.replacer <data_file>\n\n"
                     "\t<data_file>: File describing files to clone and expression to change before cloning, "
                     "use sfr.Descriptor class for creating this file"
    )
    parser.add_argument("descriptor", help='Path of the descriptor file')
    return parser


if __name__ == '__main__':
    import sys
    import os
    import logging

    from .descriptor import Descriptor

    logging.basicConfig(stream=sys.stdout, format="%(levelname)s: %(message)s")
    logging.root.name = 'Asset Cloning'

    parser = get_args_parser()
    args = parser.parse_args(sys.argv[1:])
    file_to_read = args.descriptor

    data = Descriptor(file_to_read)

    if not data.files:
        logging.error("The file %r is invalid" % file_to_read)
        parser.print_help()
        exit(1)

    try:
        process_cloning(data)
    except:
        import traceback
        logging.error(traceback.format_exc())
        exit(1)
    exit(0)

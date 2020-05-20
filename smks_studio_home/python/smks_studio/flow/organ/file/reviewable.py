import os

from kabaret import flow

from ..file.file import Folder
from ..file.browsing.browser import PDPlayer
from .video import ConvertVideoAction
from .reversion_file import ReversionFolder
from .krita import KritaDocument


class FolderReview(KritaDocument):

    _folder = flow.Parent(1)

    def path_dirname(self):
        directory_name = os.path.basename(self._folder.path()) + "_review"
        return os.path.join(os.path.dirname(self._folder.path()), directory_name)

    def inputs(self):
        return [self._folder.path()]

    def output(self):
        return os.path.join(self._folder.reviews.path(), 'review')


class ReviewsFolder(Folder):

    _folder = flow.Parent(1)
    open = flow.Child(PDPlayer)

    def path_dirname(self):
        return os.path.dirname(self._folder.path())

    def get_first_frame_full_path(self):
        if not os.path.isdir(self.path()):
            return ''
        last = sorted(os.listdir(self.path()))[-1]
        folder = os.path.join(self.path(), last)
        return folder


class ExportSequenceAction(ConvertVideoAction):

    _folder = flow.Parent()

    def source_path(self):
        return self._folder.path()


class ReviewableFolder(ReversionFolder):

    review = flow.Child(FolderReview)
    reviews = flow.Child(ReviewsFolder)
    export = flow.Child(ExportSequenceAction)
    _products_info = flow.Param({})

    def make_key_from_layer(self, layer_name):
        prefix = self.name()

        key = layer_name.split(prefix, 1)[-1]
        if not key:
            key = prefix
        if key.startswith('.'):
            key = key[1:]
        return key

    def update_products_list(self):
        from smks_studio.flow.organ.file import seq_matcher
        from collections import OrderedDict

        products = OrderedDict()
        files = []
        if not self._products_info.get():
            root = self.path()
        else:
            root = self.get_direct_read_path()
        if not os.path.isdir(root):
            return
        for item in os.listdir(root):
            file = os.path.join(root, item)
            if os.path.isdir(file):
                sub_files = [os.path.join(file, sub_file) for sub_file in os.listdir(file)]
                files += [sub_file for sub_file in sub_files if os.path.isfile(sub_file)]
            elif os.path.isfile(file):
                if os.stat(file).st_size > 10000:  # prevent empty file
                    files.append(file)

        matcher = seq_matcher()
        for file in sorted(files):
            basename = os.path.basename(file)
            if not file.endswith('mov') and not file.endswith('avi') and not file.endswith('mp4'):
                match = matcher.search(file)
                if match:
                    basename = basename.split(match.group(), 1)[0]
                    frame = int(match.group(2))
                    key = self.make_key_from_layer(basename)
                    if key not in products:
                        products[key] = (basename, file, frame, frame, self.oid())
                    else:
                        product = products[key]
                        products[key] = (basename, product[1], min(frame, product[2]), max(frame, product[3]), self.oid())
            else:
                key = self.make_key_from_layer(basename)
                products[key] = (basename, file, -1, -1, self.oid())
        self._products_info.set(products)

    def has_products(self):
        root = self.get_direct_read_path()
        if not os.path.isdir(root):
            return False
        return len(os.listdir(root)) > 1

    def match_products(self, paths):
        from smks_studio.flow.organ.file import seq_matcher

        matcher = seq_matcher()
        paths_corresponding = dict()
        for path in sorted(paths):
            basename = os.path.basename(path)
            if not path.endswith('mov') and not path.endswith('avi'):
                match = matcher.search(path)
                if match:
                    basename = basename.split(match.group(), 1)[0]
            if basename not in paths_corresponding:
                paths_corresponding[basename] = path

        result = dict([(path, '') for path in paths])
        for product in self.products():
            if product[0] in paths_corresponding:
                result[paths_corresponding[product[0]]] = product[1]
        return result

    def products(self, direct_path=False):
        """
        :return: [layer_name, first_frame_path, start, end, oid]
        """
        products = self._products_info.get()
        if not self._products_info.get():
            self.update_products_list()
        if direct_path:
            valid_root = self.get_direct_read_path()
            revision_root = self.get_direct_read_path(revision_path=True)
            for key in products:
                product = products[key][1]
                if valid_root in product:
                    products[key][1] = product.replace(valid_root, revision_root)
        return products

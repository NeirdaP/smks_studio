
def block_method_signals(original_method):
    def modified_method(self, *args, **kwargs):
        self.blockSignals(True)
        original_method(self, *args, **kwargs)
        self.blockSignals(False)

    return modified_method

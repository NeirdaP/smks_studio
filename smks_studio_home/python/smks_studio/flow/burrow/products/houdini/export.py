from smks_studio.flow.burrow.products.houdini import HoudiniProduct
from smks_studio.flow.common.file.alembic import AlembicArchive
from smks_studio.flow.common.file.usd import USDFile
from smks_studio.flow.common.file.vdb import VDBSequence, VDBFile

class HoudiniAlembicExport(HoudiniProduct):
    TYPENAME = "HoudiniAlembicExport"
    ICON = "alembic"

    @classmethod
    def type_name(cls):
        return "Houdini Alembic export"
    
    def build(self, job, worker):
        #not implemented yet
        return
    
    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive
    

class HoudiniUSDExport(HoudiniProduct):
    TYPENAME = "HoudiniUSDExport"
    ICON = "usd"

    @classmethod
    def type_name(cls):
        return "Houdini USD export"
    
    def build(self, job, worker):
        #not implemented yet
        return
    
    def _injection_provider(self, slot_name, default_type):
        return USDFile
    

class HoudiniUSDExport(HoudiniProduct):
    TYPENAME = "HoudiniUSDExport"
    ICON = "usd"

    @classmethod
    def type_name(cls):
        return "Houdini USD export"
    
    def build(self, job, worker):
        #not implemented yet
        return
    
    def _injection_provider(self, slot_name, default_type):
        return USDFile

class HoudiniVDBSequenceExport(HoudiniProduct):
    TYPENAME = "HoudiniVDBSequenceExport"
    ICON = "vdb"

    @classmethod
    def type_name(cls):
        return "Houdini VDB sequence export"
    
    def build(self, job, worker):
        #not implemented yet
        return
    
    def _injection_provider(self, slot_name, default_type):
        return VDBSequence
    
class HoudiniVDBExport(HoudiniProduct):
    TYPENAME = "HoudiniVDBExport"
    ICON = "vdb"

    @classmethod
    def type_name(cls):
        return "Houdini VDB export"
    
    def build(self, job, worker):
        #not implemented yet
        return
    
    def _injection_provider(self, slot_name, default_type):
        return VDBFile
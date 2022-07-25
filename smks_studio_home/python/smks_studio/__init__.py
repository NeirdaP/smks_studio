"""
SmksStudio is a Kabaret GUI Session, this tool allows exploring Supamonks projects.
Please see first https://kabaret.readthedocs.io/en/latest/ to learn about kabaret which
is the base of SmksStudio.

To run SmksStudio, you have to:
 * put <smks_studio_root>/smks_studio_home/python into PYTHONPATH
 * run smks_studio.gui.configurable_gui --host <db_hostname> --db <db_number> --cluster <cluster_name>
    * specify host and db options to configure Redis connexion
    * Db number and Cluster name define where data are stored and the communication channel
    if one of these options is different in another session, the data will not be the same
    * use `smks_studio.gui.configurable_gui --help` for more information
"""
import os

os.environ["SMKS_STUDIO_ROOT"] = os.path.abspath(os.path.join(__file__, '..', '..', '..'))

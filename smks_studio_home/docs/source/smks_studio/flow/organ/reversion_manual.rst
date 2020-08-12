
Reversion
=========

Reversion is the system managing the files access control and their versionning. It's unconnected  with Kabaret or Organ,
meaning that it can be used without their and works on its own. Organ use it to manage artist's works.

Reversion is a background task watching the file system, when someone access to a file, it tackle the request itself
rather than letting the filesystem give the requested file. Especially if you save a file, it will redirect the access to
create a new increment, called a **revision**, of the file rather than replacing the original file. When it happen,
it activate
also an access control to lock the file for user who just modified it, meaning that nobody else can modified the file
until the lock is released. The user can release it by publishing or trashing his/her work. Nevertheless, you can read
the given file, Reversion will give you the last public version.

In Organ, in the page of your work you will see its state, it can be `uninitialised`, `available` or `locked`. You
will also have some actions like `initialise`, `publish`, `trash work`, `open history` or `steal`.

.. image:: /images/reversion_example.gif
   :align: center



Versions and Validation
-----------------------

Reversion make a revision for each save you make, these revisions are private (you can retrieve theirs but you should not)
but their exposed to the public with some mirror links (symbolic link in `Linux`, quite like a shortcut on windows), these
links are **versions** of the file and appear like normal files on Windows. You mainly have the ``HEAD`` version, which
is normally the one you open when you open the file normally, this is the last public version, you have the ``WORK`` one
which is used when you lock the file and finally the ``VALID`` version which is a special flag used by the workflow to
build the next steps of the production. For example the setup take as reference the ``VALID`` version of the mod.

You can validate your work with the corresponding option in the publish action or with the `Publish last version` action.

.. image:: /images/reversion_example2.png
   :align: center

.. image:: /images/reversion_example3.png
   :align: center



Weakness
--------

Since Reversion make some stuff when you access to a file, it may slow down the server. You can bypass Reversion
by using a special path of your file. In fact, Reversion is the mirror of a file system, everything you do in Reversion
affect actually another folder. Reversion work in the ``Work`` folder of the project and it affect the ``SYSTEM\RVS\REPO``
folder of the same project. So if you just read heavy files quickly, you can replace ``Work`` by ``SYSTEM\RVS\REPO``.


.. container:: warning

    This is only for reading heavy files. For example when you use Read nodes in Nuke. If you have some doubts, please
    refer to your lead !

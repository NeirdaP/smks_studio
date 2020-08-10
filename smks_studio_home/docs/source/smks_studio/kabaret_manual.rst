Kabaret
=======

*Kabaret* is the core of *Smks Studio*, this is a framework (a set of programming tool) which allow to build some
pipe (workflow). It manage data and the connection between these different data (that's we call the dataflow) and provide
some tools to manipulate theirs. But moreover and especially for the user, *Kabaret* provide the GUI to browse this
dataflow.

Globally, Kabaret build a tree of data, each node is displayed as a page which contains data, actions and other page.

.. image:: /images/kabaret_example.png

Oid/Navigation
--------------

this page display the node ``Angry`` which is the child of ``assets`` which is itself the child of ``Bank`` and so on.
Like a file system, each element of Kabaret has an unique id corresponding to it path, for example the path of ``Angry``
is ``/FrutiiVeggi/banks/Bank/assets/Angry``. This id/path is an **oid** (**O** bject **ID**).

This oid is displayed in the navigation bar, you can navigate within Kabaret with this navigation bar, either with a
normal click or a right click for more options.

.. image:: /images/navigation_example.gif
   :align: center


**Notes**:

 * You can unfold each section and see the children pages without changing the current oid.

Home
----
The root of Kabaret is the projects list, this is the ``/Home`` page and this is one which is displayed at the
opening of Smks Studio. You can access to your assigned project, when you click on a project, it be become the
current root. You can go back to the home with the navigation buttons, either with the `home` button or the `previous`
button.

.. image:: /images/kabaret_home.png
   :align: center



Map
---
A **Map** in Kabaret is a list, this is a special child node in which we can add many others. For example the `Bank`
node has a Map called assets in which we can create some assets. Each element added in a Map should have a unique name
(without special characters or spaces), most maps will ask you for a unique name (the assets for example), the others
will generate their own names.

**Notes**:

 * In the navigation bar, maps are displayed with colons ':' ("assets:Angry")
 * If needed you can access to a Map page by double clicking in its name

.. image:: /images/map_example.png
   :align: center


Refs
----
Kabaret has been created by **Damien "Dee" Coureau** <gitlab.com/dee909>, for more information please visit Kabaret
website https://www.kabaretstudio.com

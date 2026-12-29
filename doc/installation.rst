*************
Installation
*************

Use Python 3.8 or later to install ``parallel-ssh``. Check your interpreter with
``python --version`` and run ``pip`` through that same interpreter.

Pip Install
------------

``pip`` may need to be updated to be able to install binary wheel packages.

.. code-block:: shell

   python -m pip install -U pip

   python -m pip install parallel-ssh

If ``pip`` is not available on your Python platform, `see this installation guide <http://docs.python-guide.org/en/latest/starting/installation/>`_.

From Source Dependencies
-------------------------

In a Git checkout or an unpacked source distribution, ``python -m pip install .``
installs the dependencies declared in ``setup.py``. To install just the dependencies
from a Git checkout, run ``python -m pip install -r requirements.txt``.

For binary packages, see `Pip Install`_.

===============    =====================
Dependency         Minimum Version
===============    =====================
``ssh2-python``    per setup.py
``ssh-python``     per setup.py
``gevent``         per setup.py
===============    =====================


Building from Source
----------------------

``parallel-ssh`` is hosted on GitHub and the repository can be cloned with the following

.. code-block:: shell

  git clone git@github.com:ParallelSSH/parallel-ssh.git
  cd parallel-ssh

To install from source run:

.. code-block:: shell

  python -m pip install .

For development in a Git checkout, run:

.. code-block:: shell

  python -m pip install -r requirements_dev.txt


Python 2
--------

Python 2 is no longer supported. Starting with version 2.13.0,
``parallel-ssh`` supports Python 3.8 and later.

If your company requires Python 2 support contact the author directly at the email address on Github commits to discuss rates.

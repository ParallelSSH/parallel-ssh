#  This file is part of parallel-ssh.
#  Copyright (C) 2014-2025 Panos Kittenis.
#  Copyright (C) 2014-2025 parallel-ssh Contributors.
#
#  This library is free software; you can redistribute it and/or
#  modify it under the terms of the GNU Lesser General Public
#  License as published by the Free Software Foundation, version 2.1.
#
#  This library is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
#  Lesser General Public License for more details.
#
#  You should have received a copy of the GNU Lesser General Public
#  License along with this library; if not, write to the Free Software
#  Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301  USA

import logging
import os

from ..exceptions import PKeyFileError, InvalidAPIUseError

logger = logging.getLogger('pssh')


def _validate_pkey_path(pkey):
    if pkey is None:
        return
    pkey = os.path.normpath(os.path.expanduser(pkey))
    if not os.path.exists(pkey):
        msg = "File %s does not exist. " \
              "Please use either absolute or relative to user directory " \
              "paths like '~/.ssh/my_key' for pkey parameter"
        ex = PKeyFileError(msg, pkey)
        raise ex
    return pkey


def _validate_pkey(pkey):
    if pkey is None:
        return
    if isinstance(pkey, str):
        return _validate_pkey_path(pkey)
    return pkey


def _validate_api(keyboard_interactive, password):
    if keyboard_interactive and not password:
        msg = "Keyboard interactive authentication is enabled but no password is provided - cannot continue"
        logger.error(msg)
        raise InvalidAPIUseError(msg)


def _first_not_none(*values):
    """Return the first value that is not ``None``.

    Per-host ``HostConfig`` fields default to ``None`` when unset, so an
    explicitly configured ``False`` or ``0`` (for example
    ``allow_agent=False`` or ``keepalive_seconds=0`` to disable keepalives)
    must win over the parallel client's global setting instead of being
    treated as unset by an ``or`` fallback.
    """
    for value in values:
        if value is not None:
            return value
    return None

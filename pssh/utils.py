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


"""Module containing static utility functions for parallel-ssh."""

import logging

host_logger = logging.getLogger('pssh.host_logger')
logger = logging.getLogger('pssh')


def enable_logger(_logger, level=logging.INFO):
    """Enables logging to stdout for given logger"""
    _logger.setLevel(level)
    # This logger prints its own records (below, or via a handler it
    # already has); propagating them to a parent that was also enabled
    # (pssh.host_logger -> pssh) printed each record twice.
    _logger.propagate = False
    # Exact type: FileHandler is a StreamHandler subclass, and counting it
    # here made enabling a logger that only logs to a file a no-op.
    stream_handlers = [h for h in _logger.handlers
                       if type(h) is logging.StreamHandler]
    if stream_handlers:
        _logger.warning("Logger already has a StreamHandler attached")
        return
    handler = logging.StreamHandler()
    host_log_format = logging.Formatter('%(asctime)s %(levelname)-8s %(name)-15s %(message)s')
    handler.setFormatter(host_log_format)
    _logger.addHandler(handler)


def enable_host_logger():
    """Enable host logger for logging stdout from remote commands
    as it becomes available.
    """
    enable_logger(host_logger)


def enable_debug_logger():
    """Enable debug logging for the library to sdout."""
    return enable_logger(logger, level=logging.DEBUG)

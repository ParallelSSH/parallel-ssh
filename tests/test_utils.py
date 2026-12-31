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

import io
import logging
import unittest

from unittest.mock import MagicMock
from logging import NullHandler, DEBUG

from pssh import utils
from pssh.clients.base.single import PollMixIn


class ParallelSSHUtilsTest(unittest.TestCase):

    def test_enabling_host_logger(self):
        self.assertTrue(len([h for h in utils.host_logger.handlers
                             if isinstance(h, NullHandler)]) == 1)
        utils.enable_host_logger()
        # And again to test only one non-null handler is attached
        utils.enable_host_logger()
        self.assertTrue(len([h for h in utils.host_logger.handlers
                             if not isinstance(h, NullHandler)]) == 1)
        utils.host_logger.handlers = [NullHandler()]

    def test_enabling_pssh_logger(self):
        self.assertTrue(len([h for h in utils.logger.handlers
                             if isinstance(h, NullHandler)]) == 1)
        utils.enable_logger(utils.logger)
        utils.enable_logger(utils.logger)
        self.assertTrue(len([h for h in utils.logger.handlers
                             if not isinstance(h, NullHandler)]) == 1)
        utils.enable_debug_logger()
        self.assertEqual(utils.logger.level, DEBUG)
        utils.logger.handlers = [NullHandler()]

    def test_poll_mixin(self):
        my_sock = MagicMock()
        mixin = PollMixIn(my_sock)
        directions_func = MagicMock()
        directions_func.return_value = 0
        self.assertEqual(mixin.sock, my_sock)
        self.assertIsNone(mixin._poll_errcodes(directions_func, 1, 1))

    def test_host_logger_does_not_duplicate_through_parent(self):
        # pssh.host_logger propagates to pssh: with both enabled, one host
        # record was printed twice, once per handler.
        try:
            utils.enable_host_logger()
            utils.enable_debug_logger()
            streams = []
            for _logger in (utils.host_logger, utils.logger):
                for handler in _logger.handlers:
                    if type(handler) is logging.StreamHandler:
                        handler.stream = io.StringIO()
                        streams.append(handler.stream)
            utils.host_logger.info("hello-host")
            emissions = [s.getvalue() for s in streams if "hello-host" in s.getvalue()]
            self.assertEqual(len(emissions), 1)
        finally:
            utils.host_logger.handlers = [NullHandler()]
            utils.logger.handlers = [NullHandler()]
            utils.host_logger.propagate = True
            utils.logger.propagate = True

    def test_file_handler_does_not_block_stdout_handler(self):
        # FileHandler is a StreamHandler subclass; counting it as the
        # stdout handler made enable_logger() a no-op for such loggers.
        _logger = logging.getLogger("pssh.test_file_handler")
        file_handler = logging.FileHandler("/dev/null")
        _logger.handlers = [file_handler]
        try:
            utils.enable_logger(_logger)
            self.assertTrue(
                any(type(h) is logging.StreamHandler for h in _logger.handlers)
            )
        finally:
            for handler in _logger.handlers:
                handler.close()
            _logger.handlers = []
            _logger.propagate = True

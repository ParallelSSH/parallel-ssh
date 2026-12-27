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

import unittest
from socket import AF_INET, AF_INET6, IPPROTO_TCP, SOCK_STREAM, timeout as sock_timeout
from unittest.mock import patch

from pssh.clients.base.single import BaseSSHClient
from pssh.exceptions import ConnectionError

ADDR_V6 = ('2001:db8::1', 22, 0, 0)
ADDR_V4 = ('192.0.2.1', 22)


class ConnectTest(unittest.TestCase):

    def setUp(self):
        patcher = patch('pssh.clients.base.single.socket')
        self.socket = patcher.start()
        self.addCleanup(patcher.stop)
        self.socket.getaddrinfo.return_value = [
            (AF_INET6, SOCK_STREAM, IPPROTO_TCP, '', ADDR_V6),
            (AF_INET, SOCK_STREAM, IPPROTO_TCP, '', ADDR_V4),
        ]
        self.connect = self.socket.socket.return_value.connect
        self.client = BaseSSHClient.__new__(BaseSSHClient)
        self.client.sock = None
        self.client.session = None
        self.client.ipv6_only = False
        self.client.timeout = 1
        self.client.num_retries = 2
        self.client.retry_delay = 0

    def _addresses(self):
        return [call[0][0] for call in self.connect.call_args_list]

    def test_next_address_used_on_any_connection_error(self):
        for error in (OSError(101, 'Network is unreachable'), sock_timeout('timed out'),
                      ConnectionRefusedError(111, 'Connection refused')):
            with self.subTest(error=error):
                self.connect.reset_mock()
                self.connect.side_effect = [error, None]
                self.client._connect('host', 22)
                self.assertEqual(self._addresses(), [ADDR_V6, ADDR_V4])

    def test_all_addresses_tried_on_each_retry(self):
        self.connect.side_effect = OSError(101, 'Network is unreachable')
        with self.assertRaises(ConnectionError) as ctx:
            self.client._connect('host', 22)
        self.assertEqual(self._addresses(), [ADDR_V6, ADDR_V4] * 2)
        self.assertEqual(ctx.exception.args[1:], ('host', 22, 'Network is unreachable', 2, 2))

    def test_refused_by_all_addresses_not_retried(self):
        self.connect.side_effect = [ConnectionRefusedError(111, 'Connection refused') for _ in range(2)]
        with self.assertRaises(ConnectionRefusedError) as ctx:
            self.client._connect('host', 22)
        self.assertEqual(self._addresses(), [ADDR_V6, ADDR_V4])
        self.assertEqual(ctx.exception.args[-2:], ('host', 22))

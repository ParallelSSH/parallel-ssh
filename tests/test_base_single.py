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
from unittest import mock

from pssh.clients.base import single as base_single
from pssh.clients.base.single import BaseSSHClient
from pssh.exceptions import ConnectionError


class _FailingSocket:
    def settimeout(self, timeout):
        pass

    def connect(self, sock_addr):
        raise OSError(101, "Network unreachable")


class BaseSingleClientTest(unittest.TestCase):

    def test_connect_error_message_is_formatted(self):
        # ConnectionError is the builtin, which does not printf-format
        # extra args: the message must arrive pre-formatted, not as the
        # raw ("... %s ...", host, port, ...) tuple.
        client = object.__new__(BaseSSHClient)
        client.timeout = None
        client.num_retries = 1
        client.retry_delay = 0
        client.sock = None
        with mock.patch.object(base_single.socket, "socket",
                               return_value=_FailingSocket()):
            with self.assertRaises(ConnectionError) as caught:
                client._connect_socket(
                    base_single.socket.AF_INET, base_single.socket.SOCK_STREAM,
                    ("192.0.2.1", 22), "host.example.com", 22, retries=1)
        self.assertEqual(
            str(caught.exception),
            "Error connecting to host 'host.example.com:22' - "
            "Network unreachable - retry 1/1")

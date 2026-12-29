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
from unittest.mock import Mock

from gevent.event import AsyncResult

from pssh.clients.base.parallel import BaseParallelSSHClient
from pssh.exceptions import Timeout
from pssh.output import HostOutput


class TestJoin(unittest.TestCase):

    def test_join_ignores_output_without_a_client_or_exception(self):
        client = BaseParallelSSHClient(['host'])
        self.assertIsNone(client._join(HostOutput('host', None, None, None)))

    def test_timeout_keeps_failed_host_in_finished_output(self):
        client = BaseParallelSSHClient(['failed', 'pending'])
        failed = HostOutput('failed', None, None, None, exception=ValueError())
        pending = HostOutput('pending', None, None, Mock())

        # Complete only the first join before the deadline, without sleeping.
        ready = AsyncResult()
        ready.set(client._join(failed))
        client.pool = Mock()
        client.pool.spawn.side_effect = [ready, AsyncResult()]

        with self.assertRaises(Timeout) as caught:
            client.join([failed, pending], timeout=0)
        self.assertEqual(caught.exception.args[2], [failed])
        self.assertEqual(caught.exception.args[3], [pending])

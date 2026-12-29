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

from pssh.clients.base.parallel import BaseParallelSSHClient
from pssh.config import HostConfig


class TestParallelValidation(unittest.TestCase):

    def test_pool_size_zero_rejected(self):
        # A zero-size gevent pool can never run a greenlet, so the first
        # pool.spawn() blocks forever instead of failing fast.
        with self.assertRaises(ValueError):
            BaseParallelSSHClient(['host1'], pool_size=0)

    def test_pool_size_negative_rejected(self):
        with self.assertRaises(ValueError):
            BaseParallelSSHClient(['host1'], pool_size=-1)

    def test_hosts_not_iterable_rejected(self):
        with self.assertRaises(TypeError):
            BaseParallelSSHClient(123)

    def test_hosts_setter_rechecks_host_config_length(self):
        client = BaseParallelSSHClient(
            ['host1', 'host2'],
            host_config=[HostConfig(alias='a'), HostConfig(alias='b')])
        with self.assertRaises(ValueError):
            client.hosts = ['host1', 'host2', 'host3']
        # The rejected assignment must not take effect: previously the
        # longer host list was kept and _get_host_config(2) raised
        # IndexError on the next command.
        self.assertEqual(client.hosts, ['host1', 'host2'])
        self.assertEqual(client._get_host_config(1).alias, 'b')

    def test_hosts_setter_same_length_still_works(self):
        client = BaseParallelSSHClient(
            ['host1', 'host2'],
            host_config=[HostConfig(alias='a'), HostConfig(alias='b')])
        client.hosts = ['other1', 'other2']
        self.assertEqual(client.hosts, ['other1', 'other2'])

    def test_hosts_setter_without_host_config_still_works(self):
        client = BaseParallelSSHClient(['host1'])
        client.hosts = ['host1', 'host2', 'host3']
        self.assertEqual(client.hosts, ['host1', 'host2', 'host3'])


if __name__ == '__main__':
    unittest.main()

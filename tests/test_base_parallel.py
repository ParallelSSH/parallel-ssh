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
from unittest.mock import MagicMock, call

import gevent
from gevent import joinall

from pssh.clients.base.parallel import BaseParallelSSHClient
from pssh.exceptions import HostArgumentError


class BaseParallelTest(unittest.TestCase):

    def test_copy_file_passes_recurse_as_bool(self):
        # recurse=False used to reach the single client as the dict
        # {'recurse': False}, which is truthy, so directories were
        # copied recursively even when recurse was not requested.
        client = BaseParallelSSHClient(['host1', 'host2'])
        single = MagicMock()
        client._get_ssh_client = lambda host_i, host: single
        joinall(client.copy_file('local', 'remote', recurse=False),
                raise_error=True)
        self.assertEqual(
            single.copy_file.call_args_list,
            [call('local', 'remote', recurse=False)] * 2)

    def test_short_host_args_run_nothing(self):
        client = BaseParallelSSHClient(['host1', 'host2'])
        ran = []
        client._run_command = lambda host_i, host, command, **kw: \
            ran.append((host, command))
        with self.assertRaises(HostArgumentError):
            client.run_command('echo %s', host_args=('only-one',))
        gevent.sleep(0.1)
        self.assertEqual(ran, [])

    def test_short_copy_args_copy_nothing(self):
        client = BaseParallelSSHClient(['host1', 'host2'])
        copied = []
        client._copy_file = lambda host_i, host, local, remote, **kw: \
            copied.append((host, local, remote))
        client._copy_remote_file = \
            lambda host_i, host, remote, local, **kw: \
            copied.append((host, remote, local))
        with self.assertRaises(HostArgumentError):
            client.copy_file('local-%s', 'remote-%s',
                             copy_args=('only-one',))
        with self.assertRaises(HostArgumentError):
            client.copy_remote_file('remote-%s', 'local-%s',
                                    copy_args=('only-one',))
        gevent.sleep(0.1)
        self.assertEqual(copied, [])

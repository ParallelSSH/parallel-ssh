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

import base64
import hashlib
import hmac
import os
import struct
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from pssh.config import HostConfig
from pssh.exceptions import HostKeyVerificationError
from pssh.hostkeys import (
    _line_matches_host, _match_hashed, _parse_line,
    key_fingerprint, key_type_from_blob, verify_host_key,
)

# Real OpenSSH public key blobs generated for this test suite.
ED25519_KEY = (
    'AAAAC3NzaC1lZDI1NTE5AAAAICEuw/uv8ARPq7Y7IqVUqU16/1sILUsW/UfEi5q9xn+A'
)
RSA_KEY = (
    'AAAAB3NzaC1yc2EAAAADAQABAAABAQCWFvui6WXjNgF3uoVRq8LKZy3WuoywlA8sk9XyrNbbaMKo6AKB'
    'IP9aVOOw83DEBNTYRlwMWLBM9FDrERxxuRc5sZCasxi2iC7wuXcORDTEq/wZjH+rCDGItOQtE+jf4OIrG'
    'Pf/kjNcyRhXTMRyUydkjOzFNCV2QfSx4TRunKvnGnoAeXs/+aZeJJJuIo01AGcyREtXrkIFPDPQlQV9ev'
    '7uh3GEfecPFS1wBaCA1NR79iW5zuLPAtC9sg1/V4yarrQDUHmB0SZdsGV52kd3sQ5/Cbhk59EK3dDc+4H'
    'XXst39jd3GH0nIXlRAjSfoRX1J2LTawef3p9uic+OXh5TyPbV'
)


class HostKeysTest(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        for name in os.listdir(self.tmpdir):
            os.unlink(os.path.join(self.tmpdir, name))
        os.rmdir(self.tmpdir)

    def _write(self, *lines):
        path = os.path.join(self.tmpdir, 'known_hosts')
        with open(path, 'w') as fh:
            fh.write('\n'.join(lines) + '\n')
        return path

    def test_plain_host_match(self):
        path = self._write('host.example.com ssh-ed25519 %s' % ED25519_KEY)
        self.assertTrue(verify_host_key('host.example.com', 22, ED25519_KEY, path))

    def test_multiple_hosts_on_one_line(self):
        path = self._write(
            'other.example.com,host.example.com ssh-ed25519 %s' % ED25519_KEY)
        self.assertTrue(verify_host_key('host.example.com', 22, ED25519_KEY, path))

    def test_non_default_port(self):
        path = self._write('[host.example.com]:2222 ssh-ed25519 %s' % ED25519_KEY)
        self.assertTrue(verify_host_key('host.example.com', 2222, ED25519_KEY, path))

    def test_non_default_port_does_not_match_default_port(self):
        path = self._write('[host.example.com]:2222 ssh-ed25519 %s' % ED25519_KEY)
        with self.assertRaises(HostKeyVerificationError):
            verify_host_key('host.example.com', 22, ED25519_KEY, path)

    def test_wildcard_match(self):
        path = self._write('*.example.com ssh-ed25519 %s' % ED25519_KEY)
        self.assertTrue(verify_host_key('node.example.com', 22, ED25519_KEY, path))

    def test_wildcard_does_not_match_bare_domain(self):
        path = self._write('*.example.com ssh-ed25519 %s' % ED25519_KEY)
        with self.assertRaises(HostKeyVerificationError):
            verify_host_key('example.com', 22, ED25519_KEY, path)

    def test_negated_pattern(self):
        path = self._write(
            '*.example.com,!bad.example.com ssh-ed25519 %s' % ED25519_KEY)
        self.assertTrue(verify_host_key('good.example.com', 22, ED25519_KEY, path))
        with self.assertRaises(HostKeyVerificationError):
            verify_host_key('bad.example.com', 22, ED25519_KEY, path)

    def test_hashed_host(self):
        salt = b'0123456789abcdef'
        host = 'hashed.example.com'
        digest = hmac.new(salt, host.encode('utf-8'), hashlib.sha1).digest()
        line = '|1|%s|%s ssh-ed25519 %s' % (
            base64.b64encode(salt).decode('ascii'),
            base64.b64encode(digest).decode('ascii').rstrip('='),
            ED25519_KEY,
        )
        path = self._write(line)
        self.assertTrue(verify_host_key(host, 22, ED25519_KEY, path))

    def test_hashed_host_mismatch(self):
        salt = b'0123456789abcdef'
        digest = hmac.new(salt, b'other.example.com', hashlib.sha1).digest()
        line = '|1|%s|%s ssh-ed25519 %s' % (
            base64.b64encode(salt).decode('ascii'),
            base64.b64encode(digest).decode('ascii').rstrip('='),
            ED25519_KEY,
        )
        path = self._write(line)
        with self.assertRaises(HostKeyVerificationError):
            verify_host_key('hashed.example.com', 22, ED25519_KEY, path)

    def test_key_mismatch(self):
        path = self._write('host.example.com ssh-rsa %s' % RSA_KEY)
        with self.assertRaises(HostKeyVerificationError) as ctx:
            verify_host_key('host.example.com', 22, ED25519_KEY, path)
        self.assertIn('verification failed', str(ctx.exception))

    def test_unknown_host(self):
        path = self._write('other.example.com ssh-ed25519 %s' % ED25519_KEY)
        with self.assertRaises(HostKeyVerificationError) as ctx:
            verify_host_key('host.example.com', 22, ED25519_KEY, path)
        self.assertIn('No known_hosts entry', str(ctx.exception))

    def test_revoked_key(self):
        path = self._write('@revoked host.example.com ssh-ed25519 %s' % ED25519_KEY)
        with self.assertRaises(HostKeyVerificationError) as ctx:
            verify_host_key('host.example.com', 22, ED25519_KEY, path)
        self.assertIn('revoked', str(ctx.exception))

    def test_cert_authority_entry_is_not_a_host_key(self):
        path = self._write(
            '@cert-authority host.example.com ssh-ed25519 %s' % ED25519_KEY)
        with self.assertRaises(HostKeyVerificationError) as ctx:
            verify_host_key('host.example.com', 22, ED25519_KEY, path)
        self.assertIn('No known_hosts entry', str(ctx.exception))

    def test_comments_and_blank_lines_ignored(self):
        path = self._write(
            '# a comment', '', 'host.example.com ssh-ed25519 %s' % ED25519_KEY)
        self.assertTrue(verify_host_key('host.example.com', 22, ED25519_KEY, path))

    def test_missing_file(self):
        path = os.path.join(self.tmpdir, 'does-not-exist')
        with self.assertRaises(HostKeyVerificationError) as ctx:
            verify_host_key('host.example.com', 22, ED25519_KEY, path)
        self.assertIn('does not exist', str(ctx.exception))

    def test_true_uses_home_directory(self):
        home = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__('shutil').rmtree(home))
        os.makedirs(os.path.join(home, '.ssh'))
        with open(os.path.join(home, '.ssh', 'known_hosts'), 'w') as fh:
            fh.write('host.example.com ssh-ed25519 %s\n' % ED25519_KEY)
        with patch.dict(os.environ, {'HOME': home}):
            self.assertTrue(verify_host_key('host.example.com', 22, ED25519_KEY, True))

    def test_key_type_and_fingerprint(self):
        self.assertEqual('ssh-ed25519', key_type_from_blob(ED25519_KEY))
        self.assertEqual('ssh-rsa', key_type_from_blob(RSA_KEY))
        self.assertTrue(key_fingerprint(ED25519_KEY).startswith('SHA256:'))

    def test_host_config_accepts_known_hosts(self):
        self.assertEqual('/tmp/known_hosts', HostConfig(known_hosts='/tmp/known_hosts').known_hosts)
        self.assertTrue(HostConfig(known_hosts=True).known_hosts)
        self.assertIsNone(HostConfig().known_hosts)

    def test_host_config_rejects_invalid_known_hosts(self):
        with self.assertRaises(ValueError):
            HostConfig(known_hosts=123)

    def test_client_skips_verification_by_default(self):
        from pssh.clients.base.single import BaseSSHClient
        client = object.__new__(BaseSSHClient)
        client.host = 'host.example.com'
        client.port = 22
        client.known_hosts = None
        client._get_host_key = MagicMock()
        client._verify_host_key()
        client._get_host_key.assert_not_called()

    def test_client_verifies_when_configured(self):
        from pssh.clients.base.single import BaseSSHClient
        client = object.__new__(BaseSSHClient)
        client.host = 'host.example.com'
        client.port = 22
        client.known_hosts = '/tmp/known_hosts'
        client._get_host_key = MagicMock(return_value=ED25519_KEY)
        with patch('pssh.clients.base.single.verify_host_key') as verify:
            client._verify_host_key()
        verify.assert_called_once_with(
            'host.example.com', 22, ED25519_KEY, '/tmp/known_hosts')

    def test_native_host_key(self):
        from pssh.clients.native.single import SSHClient
        client = object.__new__(SSHClient)
        client.session = MagicMock()
        client.session.hostkey.return_value = (base64.b64decode(ED25519_KEY), 6)
        self.assertEqual(ED25519_KEY, client._get_host_key())

    def test_libssh_host_key(self):
        from pssh.clients.ssh.single import SSHClient
        client = object.__new__(SSHClient)
        client.session = MagicMock()
        key = MagicMock()
        key.export_pubkey_base64.return_value = ED25519_KEY
        client.session.get_server_publickey.return_value = key
        self.assertEqual(ED25519_KEY, client._get_host_key())

    def test_parallel_client_propagates_known_hosts(self):
        from pssh.clients.native.parallel import ParallelSSHClient
        client = ParallelSSHClient(['host.example.com'], known_hosts='/tmp/known_hosts')
        self.assertEqual('/tmp/known_hosts', client._get_host_config(0).known_hosts)

    def test_parallel_client_per_host_override(self):
        from pssh.clients.native import parallel
        client = parallel.ParallelSSHClient(['host.example.com'], known_hosts='/global')
        client.host_config = [HostConfig(known_hosts=False)]
        with patch.object(parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host.example.com', client._get_host_config(0), None)
        self.assertFalse(ssh_client.call_args.kwargs['known_hosts'])

    def test_parallel_client_falls_back_to_global(self):
        from pssh.clients.native import parallel
        client = parallel.ParallelSSHClient(['host.example.com'], known_hosts='/global')
        client.host_config = [HostConfig()]
        with patch.object(parallel, 'SSHClient') as ssh_client:
            client._make_ssh_client('host.example.com', client._get_host_config(0), None)
        self.assertEqual('/global', ssh_client.call_args.kwargs['known_hosts'])

    def test_malformed_hashed_entry_is_not_a_match(self):
        self.assertFalse(_match_hashed('|1|onlythree', 'host.example.com'))
        self.assertFalse(_match_hashed('|2|c2FsdA==|aGFzaA==', 'host.example.com'))

    def test_hashed_entry_with_invalid_base64(self):
        self.assertFalse(_match_hashed('|1|a|aGFzaA==', 'host.example.com'))

    def test_empty_host_pattern_is_skipped(self):
        self.assertTrue(
            _line_matches_host(
                'host.example.com,,other.example.com', 'host.example.com', 22))

    def test_malformed_line_is_ignored(self):
        self.assertIsNone(_parse_line('host.example.com ssh-ed25519'))
        self.assertIsNone(_parse_line('@revoked'))

    def test_key_type_from_invalid_base64(self):
        self.assertEqual('unknown', key_type_from_blob('a'))

    def test_key_type_from_short_blob(self):
        blob = base64.b64encode(b'\x00\x00').decode('ascii')
        self.assertEqual('unknown', key_type_from_blob(blob))

    def test_key_type_from_invalid_length(self):
        blob = base64.b64encode(
            struct.pack('>I', 10) + b'ssh').decode('ascii')
        self.assertEqual('unknown', key_type_from_blob(blob))

    def test_key_fingerprint_from_invalid_base64(self):
        self.assertEqual('unknown', key_fingerprint('a'))

    def test_verify_accepts_bytes_key(self):
        path = self._write('host.example.com ssh-ed25519 %s' % ED25519_KEY)
        self.assertTrue(
            verify_host_key(
                'host.example.com', 22, ED25519_KEY.encode('ascii'), path))

    def test_revoked_entry_with_different_key_is_skipped(self):
        path = self._write(
            '@revoked host.example.com ssh-rsa %s' % RSA_KEY,
            'host.example.com ssh-ed25519 %s' % ED25519_KEY)
        self.assertTrue(
            verify_host_key('host.example.com', 22, ED25519_KEY, path))


if __name__ == '__main__':
    unittest.main()

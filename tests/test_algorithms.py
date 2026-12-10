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

from ssh import options
from ssh2.session import (
    LIBSSH2_METHOD_CRYPT_CS, LIBSSH2_METHOD_CRYPT_SC,
    LIBSSH2_METHOD_HOSTKEY, LIBSSH2_METHOD_KEX,
    LIBSSH2_METHOD_MAC_CS, LIBSSH2_METHOD_MAC_SC,
)

from pssh.algorithms import validate_algorithms
from pssh.clients.native.single import SSHClient as NativeSSHClient
from pssh.clients.ssh.single import SSHClient as LibSSHClient
from pssh.config import HostConfig


class _Recorder(object):
    def __init__(self):
        self.calls = []

    def method_pref(self, method, preferences):
        self.calls.append((method, preferences))

    def options_set(self, option, value):
        self.calls.append((option, value))


class AlgorithmValidationTest(unittest.TestCase):
    def test_none_is_unset(self):
        self.assertIsNone(validate_algorithms('kex_algorithms', None))

    def test_comma_separated_string(self):
        self.assertEqual(
            ['curve25519-sha256', 'ecdh-sha2-nistp256'],
            validate_algorithms(
                'kex_algorithms',
                ' curve25519-sha256, ecdh-sha2-nistp256 '))

    def test_sequence(self):
        self.assertEqual(
            ['curve25519-sha256', 'ecdh-sha2-nistp256'],
            validate_algorithms(
                'kex_algorithms',
                ('curve25519-sha256', 'ecdh-sha2-nistp256')))

    def test_empty_string(self):
        with self.assertRaises(ValueError):
            validate_algorithms('kex_algorithms', ' , ')

    def test_empty_sequence(self):
        with self.assertRaises(ValueError):
            validate_algorithms('kex_algorithms', [])

    def test_non_string_entry(self):
        with self.assertRaises(ValueError):
            validate_algorithms('kex_algorithms', ['curve25519-sha256', 1])

    def test_invalid_type(self):
        with self.assertRaises(ValueError):
            validate_algorithms('kex_algorithms', 1)


class HostConfigTest(unittest.TestCase):
    def test_algorithm_options_are_normalised(self):
        config = HostConfig(
            kex_algorithms='curve25519-sha256,ecdh-sha2-nistp256',
            encryption_algorithms=['aes256-gcm@openssh.com'],
            mac_algorithms='hmac-sha2-256',
            hostkey_algorithms=['ssh-ed25519'],
        )
        self.assertEqual(
            ['curve25519-sha256', 'ecdh-sha2-nistp256'],
            config.kex_algorithms)
        self.assertEqual(
            ['aes256-gcm@openssh.com'], config.encryption_algorithms)
        self.assertEqual(['hmac-sha2-256'], config.mac_algorithms)
        self.assertEqual(['ssh-ed25519'], config.hostkey_algorithms)

    def test_algorithm_options_default_to_none(self):
        config = HostConfig()
        self.assertIsNone(config.kex_algorithms)
        self.assertIsNone(config.encryption_algorithms)
        self.assertIsNone(config.mac_algorithms)
        self.assertIsNone(config.hostkey_algorithms)


class PreferenceApplicationTest(unittest.TestCase):
    def _native_client(self, **kwargs):
        client = object.__new__(NativeSSHClient)
        client.session = _Recorder()
        client.kex_algorithms = kwargs.get('kex_algorithms')
        client.encryption_algorithms = kwargs.get('encryption_algorithms')
        client.mac_algorithms = kwargs.get('mac_algorithms')
        client.hostkey_algorithms = kwargs.get('hostkey_algorithms')
        return client

    def _libssh_client(self, **kwargs):
        client = object.__new__(LibSSHClient)
        client.session = _Recorder()
        client.kex_algorithms = kwargs.get('kex_algorithms')
        client.encryption_algorithms = kwargs.get('encryption_algorithms')
        client.mac_algorithms = kwargs.get('mac_algorithms')
        client.hostkey_algorithms = kwargs.get('hostkey_algorithms')
        return client

    def test_native_preferences_are_applied(self):
        client = self._native_client(
            kex_algorithms=['kex'],
            encryption_algorithms=['cipher'],
            mac_algorithms=['mac'],
            hostkey_algorithms=['hostkey'],
        )
        client._set_algorithm_preferences()
        self.assertEqual([
            (LIBSSH2_METHOD_KEX, 'kex'),
            (LIBSSH2_METHOD_CRYPT_CS, 'cipher'),
            (LIBSSH2_METHOD_CRYPT_SC, 'cipher'),
            (LIBSSH2_METHOD_MAC_CS, 'mac'),
            (LIBSSH2_METHOD_MAC_SC, 'mac'),
            (LIBSSH2_METHOD_HOSTKEY, 'hostkey'),
        ], client.session.calls)

    def test_native_unset_preferences_are_a_noop(self):
        client = self._native_client()
        client._set_algorithm_preferences()
        self.assertEqual([], client.session.calls)

    def test_libssh_preferences_are_applied(self):
        client = self._libssh_client(
            kex_algorithms=['kex'],
            encryption_algorithms=['cipher'],
            mac_algorithms=['mac'],
            hostkey_algorithms=['hostkey'],
        )
        client._set_algorithm_preferences()
        self.assertEqual([
            (options.KEY_EXCHANGE, 'kex'),
            (options.CIPHERS_C_S, 'cipher'),
            (options.CIPHERS_S_C, 'cipher'),
            (options.HMAC_C_S, 'mac'),
            (options.HMAC_S_C, 'mac'),
            (options.HOSTKEYS, 'hostkey'),
        ], client.session.calls)

    def test_libssh_unset_preferences_are_a_noop(self):
        client = self._libssh_client()
        client._set_algorithm_preferences()
        self.assertEqual([], client.session.calls)


if __name__ == '__main__':
    unittest.main()

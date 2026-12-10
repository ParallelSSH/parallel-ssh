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

"""OpenSSH ``known_hosts`` host key verification.

The verifier is deliberately independent of the SSH backend: callers pass the
server's public key as the base64-encoded SSH wire blob, which is the same
representation OpenSSH stores in ``known_hosts``.
"""

import base64
import binascii
import hashlib
import hmac
import os
import re

from .exceptions import HostKeyVerificationError


def _b64decode(value):
    """Decode base64 tolerating missing padding."""
    padding = '=' * (-len(value) % 4)
    return base64.b64decode(value + padding)


def _host_candidates(host, port):
    """Return the names a ``known_hosts`` entry may use for this host."""
    if port is None or int(port) == 22:
        return [host]
    return ['[%s]:%s' % (host, port)]


def _match_hashed(pattern, host):
    """Match an OpenSSH hashed host name (``|1|salt|hash``)."""
    fields = pattern.split('|')
    if len(fields) != 4 or fields[1] != '1':
        return False
    try:
        salt = _b64decode(fields[2])
    except (binascii.Error, ValueError):
        return False
    digest = hmac.new(salt, host.encode('utf-8'), hashlib.sha1).digest()
    expected = base64.b64encode(digest).decode('ascii').rstrip('=')
    return hmac.compare_digest(expected, fields[3].rstrip('='))


def _match_pattern(pattern, value):
    """Match OpenSSH host patterns, which only use ``*`` and ``?``.

    ``fnmatch`` is not used because it treats ``[`` as a character class,
    which breaks the ``[host]:port`` syntax.
    """
    regex = ''.join(
        '.*' if char == '*' else '.' if char == '?' else re.escape(char)
        for char in pattern
    )
    return re.fullmatch(regex, value) is not None


def _line_matches_host(host_field, host, port):
    """Return True if any non-negated pattern matches and no negated one does."""
    candidates = _host_candidates(host, port)
    matched = False
    for raw_pattern in host_field.split(','):
        pattern = raw_pattern.strip()
        if not pattern:
            continue
        negated = pattern.startswith('!')
        if negated:
            pattern = pattern[1:]
        if pattern.startswith('|'):
            hit = any(_match_hashed(pattern, candidate) for candidate in candidates)
        else:
            hit = any(_match_pattern(pattern, candidate) for candidate in candidates)
        if hit and negated:
            return False
        if hit:
            matched = True
    return matched


def _parse_line(line):
    """Return ``(marker, host_field, key_type, key)`` or ``None``."""
    line = line.strip()
    if not line or line.startswith('#'):
        return None
    marker = None
    if line.startswith('@'):
        marker, _, line = line.partition(' ')
        line = line.strip()
    fields = line.split()
    if len(fields) < 3:
        return None
    return marker, fields[0], fields[1], fields[2]


def _iter_entries(path):
    with open(path, 'r', encoding='utf-8', errors='replace') as fh:
        for line in fh:
            entry = _parse_line(line)
            if entry is not None:
                yield entry


def resolve_known_hosts_path(known_hosts):
    """Resolve the ``known_hosts`` client option to a filesystem path.

    ``True`` selects ``~/.ssh/known_hosts``.  Strings, bytes and path-like
    objects are used as given.
    """
    if known_hosts is True:
        return os.path.expanduser('~/.ssh/known_hosts')
    return os.fspath(known_hosts)


def key_type_from_blob(key):
    """Extract the algorithm name from a base64 SSH public key blob."""
    try:
        blob = _b64decode(key)
    except (binascii.Error, ValueError):
        return 'unknown'
    if len(blob) < 4:
        return 'unknown'
    length = int.from_bytes(blob[:4], 'big')
    if length <= 0 or 4 + length > len(blob):
        return 'unknown'
    return blob[4:4 + length].decode('ascii', 'replace')


def key_fingerprint(key):
    """Return the OpenSSH SHA256 fingerprint of a base64 public key blob."""
    try:
        blob = _b64decode(key)
    except (binascii.Error, ValueError):
        return 'unknown'
    digest = hashlib.sha256(blob).digest()
    return 'SHA256:' + base64.b64encode(digest).decode('ascii').rstrip('=')


def verify_host_key(host, port, key, known_hosts):
    """Verify a server host key against an OpenSSH ``known_hosts`` file.

    :param host: Host name or address used to connect.
    :param port: SSH port used to connect.
    :param key: Base64-encoded SSH public key blob presented by the server.
    :param known_hosts: Path to a ``known_hosts`` file, or ``True`` for
      ``~/.ssh/known_hosts``.
    :raises HostKeyVerificationError: if the key is revoked, the host is
      unknown, or the key does not match the entry for the host.
    """
    path = resolve_known_hosts_path(known_hosts)
    if isinstance(key, bytes):
        key = key.decode('ascii')
    key = key.strip()
    if not os.path.isfile(path):
        raise HostKeyVerificationError(
            "Cannot verify host key for %s:%s - known_hosts file %s does not exist",
            host, port, path)
    matched_host = False
    for marker, host_field, _key_type, entry_key in _iter_entries(path):
        if not _line_matches_host(host_field, host, port):
            continue
        if marker == '@cert-authority':
            # Certificate authorities are not used by this library.
            continue
        if marker == '@revoked':
            if hmac.compare_digest(entry_key, key):
                raise HostKeyVerificationError(
                    "Host key %s for %s:%s is marked as revoked in %s",
                    key_fingerprint(key), host, port, path)
            continue
        matched_host = True
        if hmac.compare_digest(entry_key, key):
            return True
    if not matched_host:
        raise HostKeyVerificationError(
            "No known_hosts entry for %s:%s - refusing to connect to an unknown host "
            "(server key %s, type %s)",
            host, port, key_fingerprint(key), key_type_from_blob(key))
    raise HostKeyVerificationError(
        "Host key verification failed for %s:%s - server presented %s (%s) which does "
        "not match the entry in %s",
        host, port, key_fingerprint(key), key_type_from_blob(key), path)

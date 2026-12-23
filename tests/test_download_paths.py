import os
import unittest
from unittest.mock import Mock

from pssh.clients.native.single import SSHClient, SFTPError


class DownloadPaths(unittest.TestCase):
    def test_download_parent(self):
        for target in ('sub/file', './nested/sub/file', 'file', os.path.abspath('sub/file')):
            for method in (SSHClient.copy_remote_file, SSHClient.scp_recv):
                with self.subTest(target=target, method=method):
                    client = Mock()
                    client._sftp_openfh.side_effect = SFTPError()
                    method(client, '/remote/file', target, sftp=Mock())
                    client._make_local_dir.assert_called_once_with(os.path.dirname(target) or '.')
                    if method is SSHClient.scp_recv:
                        client._scp_recv.assert_called_once_with('/remote/file', target)
                    else:
                        self.assertEqual(client.sftp_get.call_args[0][-1], target)

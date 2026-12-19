"""Local tag store must never overwrite an unreadable or malformed collection."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fmh_studio.store import TagStore, TagStoreError


class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = TagStore(tmp.name)
        self.path = self.root / 'tags.json'
        self.a = {'id': 'a', 'created': 1}
        self.b = {'id': 'b', 'created': 2}

    def test_new_and_existing(self):
        self.assertEqual(self.store.all(), [])
        self.store.save(self.b)
        self.store.save(self.a)
        self.assertEqual(self.store.all(), [self.a, self.b])
        self.store.delete('a')
        self.assertEqual(self.store.all(), [self.b])

    def test_malformed_store_never_overwritten(self):
        for bad in (b'{', b'\xff', b'{}', b'[null]', b'[{"id":"a"},{"id":"a"}]',
                    b'[{"id":"a","created":"bad"}]'):
            with self.subTest(bad=bad):
                self.path.write_bytes(bad)
                for call in (self.store.all, lambda: self.store.save(self.a),
                             lambda: self.store.delete('a')):
                    with self.assertRaises(TagStoreError):
                        call()
                    self.assertEqual(self.path.read_bytes(), bad)

    def test_read_permission_failure(self):
        self.path.write_text(json.dumps([self.a]))
        original = self.path.read_bytes()
        with patch('builtins.open', side_effect=PermissionError()):
            with self.assertRaises(TagStoreError):
                self.store.save(self.b)
        self.assertEqual(self.path.read_bytes(), original)

    def test_failed_replace_preserves_existing_and_removes_temp(self):
        self.store.save(self.a)
        original = self.path.read_bytes()
        with patch('fmh_studio.store.os.replace', side_effect=OSError()):
            with self.assertRaises(TagStoreError):
                self.store.save(self.b)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(set(self.root.iterdir()), {self.path})

    def test_serialization_failure_preserves_existing(self):
        self.store.save(self.a)
        original = self.path.read_bytes()
        with self.assertRaises(TagStoreError):
            self.store.save({'id': 'b', 'bad': object()})
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(set(self.root.iterdir()), {self.path})

    def test_nonexistent_delete_does_not_create_file(self):
        self.store.delete('a')
        self.assertFalse(self.path.exists())


if __name__ == '__main__':
    unittest.main()

"""Tags created with the Studio, kept in the user's data folder (tags.json)."""
import json
import math
import os
import tempfile
import threading


class TagStoreError(Exception):
    """The existing store cannot safely be read or changed."""


def _validate(tags):
    if not isinstance(tags, list):
        raise TagStoreError('Invalid tags.json structure. No changes were saved.')
    ids = set()
    for tag in tags:
        if not isinstance(tag, dict):
            raise TagStoreError('Invalid tag record. No changes were saved.')
        tag_id = tag.get('id')
        created = tag.get('created', 0)
        if (not isinstance(tag_id, str) or not tag_id or tag_id in ids or
                type(created) not in (int, float)):
            raise TagStoreError('Invalid or duplicate tag record. No changes were saved.')
        try:
            if not math.isfinite(created):
                raise ValueError()
        except (OverflowError, ValueError):
            raise TagStoreError('Invalid tag creation date. No changes were saved.') from None
        ids.add(tag_id)


class TagStore:

    def __init__(self, folder):
        self.path = os.path.join(folder, 'tags.json')
        self._lock = threading.Lock()

    def all(self):
        try:
            with open(self.path, 'r', encoding='utf-8') as f:
                tags = json.load(f)
        except FileNotFoundError:
            # A broken symlink is not a new store.
            if not os.path.lexists(self.path):
                return []
            raise TagStoreError('Cannot read tags.json. No changes were saved.') from None
        except (OSError, ValueError, RecursionError):
            raise TagStoreError('Cannot read tags.json. No changes were saved.') from None
        _validate(tags)
        return tags

    def get(self, tag_id):
        return next((t for t in self.all() if t['id'] == tag_id), None)

    def save(self, tag):
        with self._lock:
            _validate([tag])
            tags = [t for t in self.all() if t['id'] != tag['id']]
            tags.append(tag)
            tags.sort(key=lambda t: t.get('created', 0))
            self._write(tags)
        return tag

    def delete(self, tag_id):
        with self._lock:
            tags = self.all()
            remaining = [t for t in tags if t['id'] != tag_id]
            if len(remaining) != len(tags):
                self._write(remaining)

    def _write(self, tags):
        _validate(tags)
        tmp = None
        try:
            # Unique, private temp file on the same filesystem as the store.
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                    dir=os.path.dirname(self.path), prefix='.tags-',
                    suffix='.tmp', delete=False) as f:
                tmp = f.name
                json.dump(tags, f, indent=2, allow_nan=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except (OSError, ValueError, TypeError, RecursionError):
            raise TagStoreError('Cannot save tags.json. Existing data was not replaced.') from None
        finally:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

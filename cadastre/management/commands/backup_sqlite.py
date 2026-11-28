import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Write and verify a consistent SQLite backup without replacing existing files.'

    def add_arguments(self, parser):
        parser.add_argument('source', type=Path)
        parser.add_argument('destination', type=Path)

    def handle(self, *args, source, destination, **options):
        if not source.is_file():
            raise CommandError('The SQLite source must be an existing file.')
        if destination.exists() or destination.is_symlink():
            raise CommandError('The backup destination already exists.')
        try:
            with NamedTemporaryFile(dir=destination.parent, prefix='.bhu-backup-') as temporary:
                with (
                    closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as original,
                    closing(sqlite3.connect(temporary.name)) as backup,
                ):
                    original.backup(backup)
                    if backup.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                        raise CommandError('The backup failed SQLite integrity verification.')
                os.fsync(temporary.fileno())
                os.link(temporary.name, destination)
        except (OSError, sqlite3.Error) as error:
            raise CommandError(f'Could not create the SQLite backup: {error}') from error
        self.stdout.write(self.style.SUCCESS(f'Verified SQLite backup written to {destination}'))

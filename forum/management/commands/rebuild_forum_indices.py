"""Management command for rebuild forum indices"""

from argparse import ArgumentParser
from typing import Any

from django.core.management.base import BaseCommand

from forum.search import get_index_search_backend
from forum.utils import get_int_value_from_collection, get_str_value_from_collection


class Command(BaseCommand):
    """
    Django management command for rebuilding search indices from scratch.
    """

    help = "Rebuild Elasticsearch indices by creating new indices and reindexing data."

    def add_arguments(self, parser: ArgumentParser) -> None:
        """
        Adds command line arguments to the rebuild_forum_indices command.

        Args:
            parser: The argument parser to which the --batch_size, --extra_catchup_minutes
                and --db arguments are added.
        """
        parser.add_argument(
            "--batch_size",
            type=int,
            default=500,
            help="Number of documents to process in each batch.",
        )
        parser.add_argument(
            "--extra_catchup_minutes",
            type=int,
            default=5,
            help="Extra minutes to adjust the start time for catch-up.",
        )
        parser.add_argument(
            "--db",
            choices=["all", "mysql"],
            default="all",
            help=(
                "Database to index documents from: 'all' (MongoDB and MySQL) or "
                "'mysql' (MySQL only). The rebuilt indices replace the current ones, "
                "so only use 'mysql' once every course has been migrated to MySQL."
            ),
        )

    def handle(self, *args: list[str], **kwargs: Any) -> None:
        """
        Handles the execution of the rebuild_indices command.

        Rebuilds Elasticsearch indices by creating new indices and reindexing data.
        Batch size, extra catch-up minutes and the source database can be specified.

        Args:
            args: Additional arguments.
            kwargs: Command options.
        """
        search_backend = get_index_search_backend()

        batch_size = get_int_value_from_collection(kwargs, "batch_size", 500)
        extra_catchup_minutes = get_int_value_from_collection(
            kwargs, "extra_catchup_minutes", 5
        )
        db = get_str_value_from_collection(kwargs, "db")

        search_backend.rebuild_indices(
            batch_size=batch_size,
            extra_catchup_minutes=extra_catchup_minutes,
            db=db,
        )
        self.stdout.write(self.style.SUCCESS("Forum indices rebuilt successfully."))

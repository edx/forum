"""Tests for the rebuild_forum_indices command and its --db option."""

# pylint: disable=protected-access

from typing import Any, Generator
from unittest.mock import MagicMock, call, patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from forum.models import Comment, CommentThread
from forum.search.es import ElasticsearchIndexBackend

INDEX_NAMES = ["comment_threads_20261203000000", "comments_20261203000000"]


@pytest.fixture(name="search_backend")
def fixture_search_backend() -> Generator[MagicMock, None, None]:
    """Replace the search backend the command uses with a mock."""
    backend = MagicMock()
    with patch(
        "forum.management.commands.rebuild_forum_indices.get_index_search_backend",
        return_value=backend,
    ):
        yield backend


@pytest.fixture(name="es_backend")
def fixture_es_backend() -> Generator[ElasticsearchIndexBackend, None, None]:
    """
    A real ElasticsearchIndexBackend whose Elasticsearch and database calls are mocked.
    """
    backend = ElasticsearchIndexBackend()
    with patch.multiple(
        backend,
        create_indices=MagicMock(return_value=list(INDEX_NAMES)),
        _import_to_es_from_mongo=MagicMock(return_value=[]),
        _import_to_es_from_mysql=MagicMock(return_value=[]),
        move_alias=MagicMock(),
        delete_unused_indices=MagicMock(return_value=0),
    ):
        yield backend


def test_command_defaults_to_all_databases(search_backend: MagicMock) -> None:
    call_command("rebuild_forum_indices")

    search_backend.rebuild_indices.assert_called_once_with(
        batch_size=500, extra_catchup_minutes=5, db="all"
    )


def test_command_passes_mysql_to_backend(search_backend: MagicMock) -> None:
    call_command("rebuild_forum_indices", "--db", "mysql")

    search_backend.rebuild_indices.assert_called_once_with(
        batch_size=500, extra_catchup_minutes=5, db="mysql"
    )


def test_command_rejects_unknown_db(search_backend: MagicMock) -> None:
    with pytest.raises(CommandError):
        call_command("rebuild_forum_indices", "--db", "mongodb")

    search_backend.rebuild_indices.assert_not_called()


def test_rebuild_mysql_only_never_reads_mongodb(es_backend: Any) -> None:
    es_backend.rebuild_indices(db="mysql")

    es_backend._import_to_es_from_mongo.assert_not_called()
    mysql_import = es_backend._import_to_es_from_mysql
    # One full import and one catch-up per index.
    assert [(c.args[0], c.args[1]) for c in mysql_import.call_args_list] == [
        (CommentThread, INDEX_NAMES[0]),
        (Comment, INDEX_NAMES[1]),
        (CommentThread, INDEX_NAMES[0]),
        (Comment, INDEX_NAMES[1]),
    ]
    es_backend.move_alias.assert_has_calls(
        [
            call("comment_threads", INDEX_NAMES[0], force_delete=True),
            call("comments", INDEX_NAMES[1], force_delete=True),
        ]
    )
    es_backend.delete_unused_indices.assert_called_once_with()


def test_rebuild_all_reads_mongodb_and_mysql(es_backend: Any) -> None:
    es_backend.rebuild_indices()

    mongo_import = es_backend._import_to_es_from_mongo
    mysql_import = es_backend._import_to_es_from_mysql
    assert [c.args[1] for c in mongo_import.call_args_list] == INDEX_NAMES * 2
    assert [c.args[1] for c in mysql_import.call_args_list] == INDEX_NAMES * 2


def test_rebuild_rejects_unknown_db_before_creating_indices(es_backend: Any) -> None:
    with pytest.raises(ValueError):
        es_backend.rebuild_indices(db="mongodb")

    es_backend.create_indices.assert_not_called()

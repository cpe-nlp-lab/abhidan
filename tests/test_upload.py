from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from upload_huggingface import upload

VERSION = "2099.01.01"


def hugging_face(private):
    api = MagicMock()
    api.repo_info.return_value = SimpleNamespace(private=private)
    return api


def test_new_dataset_is_private():
    api = hugging_face(private=True)
    upload(api, "lab/words", VERSION, public_allowed=False)
    assert api.create_repo.call_args.kwargs["private"] is True
    assert api.create_tag.call_args.kwargs["tag"] == VERSION


def test_public_dataset_is_refused_while_releases_are_off():
    api = hugging_face(private=False)
    with pytest.raises(SystemExit):
        upload(api, "lab/words", VERSION, public_allowed=False)
    api.upload_folder.assert_not_called()


def test_public_dataset_is_updated_once_releases_are_on():
    api = hugging_face(private=False)
    upload(api, "lab/words", VERSION, public_allowed=True)
    api.upload_folder.assert_called_once()

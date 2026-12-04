import os
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO

from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContentSettings

"""
Gestion du stockage des photos de l'application Travel Bucket List.

Ce fichier centralise les opérations liées aux images :
- validation des fichiers envoyés ;
- enregistrement des photos ;
- lecture et récupération des photos ;
- suppression des photos ;
- gestion du stockage local ou Azure Blob Storage.

L'objectif est de fournir une interface unique pour manipuler
les images tout en assurant leur sécurité et leur intégrité.
"""

CONTENT_TYPES = {
    ".gif": "image/gif",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def photo_content_type(filename: str):
    content_type = CONTENT_TYPES.get(Path(filename).suffix.lower())
    if content_type is None:
        raise ValueError("Extension de photo non prise en charge.")
    return content_type


def _validate_filename(filename: str):
    if filename in {".", ".."} or "/" in filename or "\\" in filename:
        raise ValueError("Nom de photo invalide.")


def uses_blob_storage():
    return bool(os.environ.get("AZURE_STORAGE_ACCOUNT_URL"))


@lru_cache(maxsize=1)
def _container_client():
    account_url = os.environ.get("AZURE_STORAGE_ACCOUNT_URL")
    container_name = os.environ.get("AZURE_STORAGE_CONTAINER")
    if not account_url or not container_name:
        raise RuntimeError(
            "AZURE_STORAGE_ACCOUNT_URL et AZURE_STORAGE_CONTAINER "
            "doivent être définis pour utiliser Azure Blob Storage."
        )

    credential = DefaultAzureCredential(
        managed_identity_client_id=os.environ.get("AZURE_CLIENT_ID") or None
    )
    service = BlobServiceClient(account_url, credential=credential)
    return service.get_container_client(container_name)


def save_photo(filename: str, stream: BinaryIO):
    _validate_filename(filename)
    content_type = photo_content_type(filename)

    if uses_blob_storage():
        _container_client().upload_blob(
            name=filename,
            data=stream,
            overwrite=False,
            content_settings=ContentSettings(content_type=content_type),
        )
        return

    upload_dir = Path(__file__).parent / "static" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    with (upload_dir / filename).open("wb") as destination:
        while chunk := stream.read(1024 * 1024):
            destination.write(chunk)


def read_photo(filename: str):
    _validate_filename(filename)
    if uses_blob_storage():
        return _container_client().download_blob(filename).readall()

    upload_dir = Path(__file__).parent / "static" / "uploads"
    return (upload_dir / filename).read_bytes()


def delete_photo(filename: str):
    _validate_filename(filename)
    if uses_blob_storage():
        _container_client().delete_blob(filename)
        return

    upload_dir = Path(__file__).parent / "static" / "uploads"
    (upload_dir / filename).unlink(missing_ok=True)

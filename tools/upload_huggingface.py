import argparse
import os

from huggingface_hub import HfApi

import dataset
from build_release import OUTPUT


def upload(api: HfApi, name: str, version: str, public_allowed: bool) -> None:
    api.create_repo(name, repo_type="dataset", private=True, exist_ok=True)
    if not public_allowed and not api.repo_info(name, repo_type="dataset").private:
        raise SystemExit(f"{name} is public on Hugging Face, but dataset releases are off. Nothing was uploaded.")
    commit = api.upload_folder(
        repo_id=name, repo_type="dataset", folder_path=OUTPUT / "huggingface",
        delete_patterns="data/*", commit_message=f"Version {version}",
    )
    api.create_tag(name, repo_type="dataset", tag=version, revision=commit.oid)


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy a built release to Hugging Face, creating a private dataset the first time.")
    parser.add_argument("version", type=dataset.valid_version)
    parser.add_argument("--dataset", required=True, help="organization/name on Hugging Face")
    parser.add_argument("--public-allowed", action="store_true", help="upload even if the dataset is public")
    args = parser.parse_args()
    upload(HfApi(token=os.environ["HF_TOKEN"]), args.dataset, args.version, args.public_allowed)
    print(f"https://huggingface.co/datasets/{args.dataset}/tree/{args.version}")


if __name__ == "__main__":
    main()

import argparse
import os

from huggingface_hub import HfApi

import dataset
from build_release import OUTPUT


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy a built release to Hugging Face. The dataset must already exist there.")
    parser.add_argument("version", type=dataset.valid_version)
    parser.add_argument("--dataset", required=True, help="organization/name on Hugging Face")
    args = parser.parse_args()
    api = HfApi(token=os.environ["HF_TOKEN"])
    commit = api.upload_folder(
        repo_id=args.dataset, repo_type="dataset", folder_path=OUTPUT / "huggingface",
        delete_patterns="data/*", commit_message=f"Version {args.version}",
    )
    api.create_tag(args.dataset, repo_type="dataset", tag=args.version, revision=commit.oid)
    print(f"https://huggingface.co/datasets/{args.dataset}/tree/{args.version}")


if __name__ == "__main__":
    main()

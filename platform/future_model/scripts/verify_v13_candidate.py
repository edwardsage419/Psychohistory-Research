"""Run the unchanged public scorer with explicit candidate registration."""
import argparse
from pathlib import Path
from unittest.mock import patch

import evaluate_v07_public as public
from psychohistory import api


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--candidate-model", type=Path, required=True)
    parser.add_argument("--candidate-sha256", required=True)
    options, remaining = parser.parse_known_args()
    create_app = api.create_app

    def candidate_app(*args, **kwargs):
        return create_app(*args, **kwargs, candidate_model=options.candidate_model,
                          candidate_sha256=options.candidate_sha256)

    # The original scorer still determines all inputs, annotations and scores.
    import sys

    with patch.object(api, "create_app", candidate_app), patch.object(sys, "argv", [sys.argv[0], *remaining]):
        return public.main()


if __name__ == "__main__":
    main()

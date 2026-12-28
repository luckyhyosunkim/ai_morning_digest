"""Run from backend with $ uv run python -m trigger.daily_digest --cli."""

import argparse
import subprocess

import httpx

from database.digest_preferences import load_digest_preferences


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", action="store_true",
                        help="Use the local Supabase CLI login.")
    args = parser.parse_args()
    try:
        preferences = load_digest_preferences(use_cli=args.cli)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(
            "Supabase CLI query failed. Check installation, login and project access.") from exc
    except httpx.HTTPError as exc:
        raise SystemExit(
            "Could not retrieve preferences from the Supabase Data API.") from exc
    except (KeyError, ValueError, TypeError) as exc:
        raise SystemExit(
            "Supabase returned unexpected preference data.") from exc
    print(f"Saved preference records loaded and validated: {len(preferences)}")


# Every Python module has a special variable called __name__.
# When you execute your file as the starting module: $ python -m trigger.daily_digest
# Then Python sets: __name__ == "__main__"
# Therefore, if __name__ == "__main__" is True.
# This prevents your daily digest from accidentally starting whenever another file imports it.
if __name__ == "__main__":
    main()

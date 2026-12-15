import argparse

from dotenv import set_key

from company_lab.database import ENV_PATH, FAULT_MODES


def set_mode(mode: str):

    if mode not in FAULT_MODES:
        raise ValueError("Unsupported database fault mode")

    if not ENV_PATH.is_file():
        raise RuntimeError(".env file not found")

    success, _, _ = set_key(
        str(ENV_PATH),
        "COMPANY_DB_FAULT_MODE",
        mode,
        quote_mode="never"
    )

    if not success:
        raise RuntimeError("Unable to update fault mode")


def main():
    parser = argparse.ArgumentParser(
        description="Company Lab database fault simulator"
    )

    parser.add_argument(
        "mode",
        choices=FAULT_MODES
    )

    args = parser.parse_args()

    set_mode(args.mode)

    print("Database fault mode:", args.mode)
    print("Configuration updated successfully.")


if __name__ == "__main__":
    main()
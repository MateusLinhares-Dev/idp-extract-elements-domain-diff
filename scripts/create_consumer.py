import argparse

import httpx

from scripts.get_token import admin_token


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--url", default="http://localhost:8000")
    args = parser.parse_args()

    response = httpx.post(
        f"{args.url.rstrip('/')}/consumers",
        json={"name": args.name},
        headers={"Authorization": f"Bearer {admin_token(args.url)}"},
    )
    if response.status_code != 201:
        raise SystemExit(f"{response.status_code}: {response.text}")

    consumer = response.json()
    print(f"client_id:     {consumer['consumer_id']}")
    print(f"client_secret: {consumer['client_secret']}")
    print("Guarde o client_secret agora: ele não aparece de novo.")


if __name__ == "__main__":
    main()

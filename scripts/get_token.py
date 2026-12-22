import argparse

import httpx

from src.idp_parser_edge.modules.consumers.domain.consumer import ADMIN_ID
from src.idp_parser_edge.shared.config import get_settings


def request_token(url: str, client_id: str, client_secret: str) -> str:
    response = httpx.post(
        f"{url.rstrip('/')}/auth/token", json={"client_id": client_id, "client_secret": client_secret}
    )
    if response.status_code != 200:
        raise SystemExit(f"{response.status_code}: {response.text}")
    return response.json()["access_token"]


def admin_token(url: str) -> str:
    return request_token(url, ADMIN_ID, get_settings().auth_admin_secret.get_secret_value())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("client_id", nargs="?")
    parser.add_argument("client_secret", nargs="?")
    parser.add_argument("--url", default="http://localhost:8000")
    args = parser.parse_args()

    if args.client_id and args.client_secret:
        print(request_token(args.url, args.client_id, args.client_secret))
    else:
        print(admin_token(args.url))


if __name__ == "__main__":
    main()

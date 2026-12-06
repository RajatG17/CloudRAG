import getpass
import os

import boto3
import requests

from dotenv import load_dotenv

load_dotenv()

def main():

    api_url = os.environ["CLOUDRAG_API_URL"].rstrip("/")

    username = input("Cognito username: ").strip()

    password = getpass.getpass("Cognito password: ")

    session = boto3.Session(
        region_name=os.getenv(
            "AWS_REGION",
            "ap-south-1",
        )
    )

    cognito = session.client("cognito-idp")

    auth = cognito.initiate_auth(
        ClientId=os.environ["COGNITO_APP_CLIENT_ID"],
        AuthFlow="USER_PASSWORD_AUTH",
        AuthParameters={
            "USERNAME": username,
            "PASSWORD": password,
        },
    )

    result = auth.get("AuthenticationResult")

    if not result:
        raise RuntimeError(
            "Authentication challenge required: "
            f"{auth.get("ChallengeName")}"
        )

    access_token = result["AccessToken"]

    print("\n[1] Testing health")

    health = requests.get(
        f"{api_url}/health",
        timeout=35,
    )

    health.raise_for_status()

    print(health.json())

    print("\n[2] Testing authentication query")

    response = requests.post(
        f"{api_url}/v1/query",
        headers={
            "Authorization": (
                f"Bearer {access_token}"
            )
        },
        json={
            "question": (
                "What is the company's policy for underwater hotel construction in Rapture city?"
            ),
            "top_k": 5,
        },
        timeout=35,
    )

    print("HTTP_STATUS:", response.status_code)

    if response.status_code != 200:
        print(response.text[:1000])
        raise SystemExit(1)

    body = response.json()

    print("\n Answer: ")

    print(body.get("answer", "No answer found"))

    for source in body["sources"]:
        print(
            source["citation"],
            source["source"],
            f"page {source['page']}",
        )

    print("\nMetadata: ")
    print(body["metadata"])

    assert isinstance(body["answer"], str)
    assert body["answer"].strip()

    assert isinstance(body["sources"], list)

    print("\nAPI SMOKE TEST PASSED")


if __name__ == "__main__":
    main()



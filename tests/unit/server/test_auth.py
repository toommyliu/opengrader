from opengrader.server.auth import user_from_claims


def test_google_claims_must_be_verified_and_from_sjsu():
    claims = {
        "sub": "google-subject",
        "email": "Grader@SJSU.edu",
        "email_verified": True,
        "hd": "sjsu.edu",
        "name": "Test Grader",
    }
    assert user_from_claims(claims, "sjsu.edu").email == "grader@sjsu.edu"

    for invalid in (
        {**claims, "hd": "gmail.com"},
        {**claims, "email_verified": False},
        {**claims, "sub": ""},
    ):
        try:
            user_from_claims(invalid, "sjsu.edu")
        except ValueError:
            pass
        else:
            raise AssertionError("invalid Google claims should be rejected")

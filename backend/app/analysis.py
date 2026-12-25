from difflib import SequenceMatcher
import re


USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._]{1,30}$")


def validate_instagram_username(value: str) -> str:
    username = value.strip()
    if username.startswith("@"):
        username = username[1:]

    if not USERNAME_PATTERN.fullmatch(username):
        raise ValueError(
            "Instagram usernames must be 1 to 30 characters and contain only letters, numbers, periods, or underscores."
        )

    return username


def _text_similarity(first: str, second: str) -> float:
    normalized_first = " ".join(first.casefold().split())
    normalized_second = " ".join(second.casefold().split())
    return SequenceMatcher(None, normalized_first, normalized_second).ratio()


def _username_similarity(first: str, second: str) -> float:
    normalized_first = re.sub(r"[._]", "", first.casefold())
    normalized_second = re.sub(r"[._]", "", second.casefold())
    return SequenceMatcher(None, normalized_first, normalized_second).ratio()


def analyze_profile(
    suspected_username: str,
    original_username: str | None = None,
    suspected_display_name: str | None = None,
    original_display_name: str | None = None,
    suspected_bio: str | None = None,
    original_bio: str | None = None,
) -> dict[str, object]:
    suspected_handle = validate_instagram_username(suspected_username)
    original_handle = (
        validate_instagram_username(original_username)
        if original_username and original_username.strip()
        else None
    )

    indicators: list[dict[str, object]] = []
    comparison_fields: list[str] = []
    score = 0

    if original_handle is not None:
        comparison_fields.append("username")
        if suspected_handle.casefold() != original_handle.casefold():
            similarity = _username_similarity(suspected_handle, original_handle)
            if similarity >= 0.9:
                points = 50
                indicators.append(
                    {
                        "code": "username_similarity",
                        "label": "Very similar username",
                        "points": points,
                        "similarity": round(similarity, 3),
                        "reason": (
                            f"The usernames are {similarity:.0%} similar after ignoring case, periods, and underscores. "
                            "This is a review signal, not proof of impersonation."
                        ),
                    }
                )
                score += points
            elif similarity >= 0.75:
                points = 30
                indicators.append(
                    {
                        "code": "username_similarity",
                        "label": "Similar username",
                        "points": points,
                        "similarity": round(similarity, 3),
                        "reason": (
                            f"The usernames are {similarity:.0%} similar after ignoring case, periods, and underscores. "
                            "This is a review signal, not proof of impersonation."
                        ),
                    }
                )
                score += points

    if suspected_display_name and suspected_display_name.strip() and original_display_name and original_display_name.strip():
        comparison_fields.append("display_name")
        similarity = _text_similarity(suspected_display_name, original_display_name)
        if similarity >= 0.9:
            points = 25
            indicators.append(
                {
                    "code": "display_name_similarity",
                    "label": "Very similar display name",
                    "points": points,
                    "similarity": round(similarity, 3),
                    "reason": (
                        f"The supplied display names are {similarity:.0%} similar. "
                        "Display names can be shared by unrelated accounts."
                    ),
                }
            )
            score += points

    if suspected_bio and suspected_bio.strip() and original_bio and original_bio.strip():
        comparison_fields.append("bio")
        similarity = _text_similarity(suspected_bio, original_bio)
        if similarity >= 0.85:
            points = 25
            indicators.append(
                {
                    "code": "bio_similarity",
                    "label": "Very similar bio",
                    "points": points,
                    "similarity": round(similarity, 3),
                    "reason": (
                        f"The supplied bios are {similarity:.0%} similar. "
                        "Copied or common text alone does not establish who operates an account."
                    ),
                }
            )
            score += points

    if score >= 60 and len(indicators) >= 2:
        risk_level = "High"
    elif score >= 25:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    if comparison_fields:
        assessment_note = (
            "This heuristic indicator score uses only the information entered here. "
            "It is not a probability that an account is fake, a live Instagram lookup, or proof of impersonation."
        )
    else:
        assessment_note = (
            "No original-account comparison details were supplied. The username was format-checked, "
            "but similarity could not be assessed. This is not a live Instagram lookup or a probability "
            "that the account is fake; a low score does not mean the account is safe."
        )

    return {
        "suspected_username": suspected_handle,
        "risk_score": score,
        "risk_level": risk_level,
        "indicators": indicators,
        "comparison_fields": comparison_fields,
        "assessment_note": assessment_note,
        "recommendations": [
            "Confirm the person's identity through a contact method you already trust, not details supplied by the profile.",
            "Never share passwords, login codes, or payment information in response to an account message.",
            "If you independently confirm impersonation, use Instagram's official reporting process.",
        ],
    }
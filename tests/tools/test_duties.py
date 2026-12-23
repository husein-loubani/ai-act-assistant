from ai_act_assistant.tools.duties import list_duties


def labels(result) -> str:
    return " | ".join(fact.label for fact in result.facts)


def test_an_employer_who_uses_recruitment_software_tells_the_workers():
    result = list_duties("deployer", "high_risk", employer=True)

    assert "art_26.7" in result.references
    assert "2 December 2027" in result.facts[0].value


def test_the_one_date_of_high_risk_duties_is_explained():
    """Article 86 applies from August 2026, but only high-risk systems fall under it."""
    result = list_duties("deployer", "high_risk", employer=True)

    assert result.facts[-1].label == "Why this date"
    assert result.facts[-1].references == ["art_113"]
    assert f"{len(result.facts) - 1} duties" in result.summary


def test_only_public_bodies_and_the_named_services_assess_fundamental_rights():
    private = list_duties("deployer", "high_risk")
    public = list_duties("deployer", "high_risk", public_body=True)

    assert "art_27.1" not in private.references
    assert "art_27.1" in public.references
    assert any("Article 27" in question for question in private.questions)


def test_products_have_the_later_date():
    result = list_duties("provider", "high_risk_product")

    assert "2 August 2028" in result.facts[0].value
    assert "2 December 2027" not in result.facts[0].value


def test_every_company_that_uses_ai_supports_ai_literacy():
    for role in ("provider", "deployer"):
        assert list_duties(role, "minimal").references == ["art_4.1"]


def test_transparency_duties_differ_between_provider_and_deployer():
    assert {"art_50.1", "art_50.2"} <= set(list_duties("provider", "transparency").references)
    assert {"art_50.3", "art_50.4"} <= set(list_duties("deployer", "transparency").references)


def test_a_role_without_duties_in_a_class_is_said_plainly():
    result = list_duties("importer", "minimal")

    assert result.facts == []
    assert "no duties" in result.summary

from app.services.apply_links import choose_apply_link


def test_company_site_is_preferred():
    r = choose_apply_link([
        {"publisher": "LinkedIn", "url": "https://www.linkedin.com/jobs/view/1", "is_direct": False},
        {"publisher": "Infosys Careers", "url": "https://career.infosys.com/job/1", "is_direct": True},
    ], None, None)
    assert r["url"] == "https://career.infosys.com/job/1"
    assert r["label"] == "Company Career Page"
    assert r["is_company_site"] is True
    assert r["other_links"][0]["publisher"] == "LinkedIn"


def test_trusted_site_order_when_no_company_link():
    r = choose_apply_link([
        {"publisher": "Indeed", "url": "https://in.indeed.com/1"},
        {"publisher": "Naukri.com", "url": "https://www.naukri.com/1"},
        {"publisher": "LinkedIn", "url": "https://www.linkedin.com/1"},
    ], None, None)
    assert r["label"] == "LinkedIn"


def test_job_board_marked_direct_is_not_trusted_as_company():
    r = choose_apply_link([{"publisher": "X", "url": "https://www.naukri.com/1", "is_direct": True}], None, None)
    assert r["is_company_site"] is False
    assert r["label"] == "Naukri"


def test_fallback_to_default_link():
    r = choose_apply_link([], "https://www.adzuna.in/land/ad/1", "Adzuna")
    assert r["url"] == "https://www.adzuna.in/land/ad/1"
    assert r["label"] == "Adzuna"


def test_bad_urls_ignored_and_no_link():
    r = choose_apply_link([{"publisher": "X", "url": "javascript:alert(1)"}], None, None)
    assert r["url"] is None

"""A team page's investor and advisor lists are not the company's people."""
from openleads.discover.people import extract_people

PAGE = """
<h2>Our team</h2>
<div><h3>Ada Lovelace</h3><p>Chief Executive Officer</p></div>
<div><h3>Grace Hopper</h3><p>Head of Engineering</p></div>
<h2>Our investors</h2>
<p>We've raised money from some of the world's leading investors.</p>
<h3>Individual investors</h3>
<div><p>Alex Solomon</p><p>PagerDuty Cofounder</p></div>
<div><p>Guillermo Rauch</p><p>Vercel Founder</p></div>
<h2>Advisors</h2>
<div><p>Alan Turing</p><p>Advisor, former CTO at Bletchley</p></div>
<h2>Leadership</h2>
<div><h3>Katherine Johnson</h3><p>VP of Sales</p></div>
"""


def test_people_under_an_investor_or_advisor_heading_are_skipped():
    names = [p["name"] for p in extract_people(PAGE)]
    assert names == ["Ada Lovelace", "Grace Hopper", "Katherine Johnson"]


def test_a_sentence_about_investors_is_not_a_heading():
    page = ("<h2>Team</h2><p>We are backed by great investors and work with many partners.</p>"
            "<div><h3>Ada Lovelace</h3><p>Chief Executive Officer</p></div>")
    assert [p["name"] for p in extract_people(page)] == ["Ada Lovelace"]


def test_a_law_firms_partners_are_its_own_people():
    page = ("<h2>Our Partners</h2><div><h3>Ada Lovelace</h3><p>Managing Partner</p></div>"
            "<div><h3>Grace Hopper</h3><p>Senior Partner</p></div>")
    assert [p["name"] for p in extract_people(page)] == ["Ada Lovelace", "Grace Hopper"]


def test_an_investors_founder_title_is_not_a_founders_heading():
    page = ("<h2>Our investors</h2><p>Ankit Jain</p><p>Infinitus Founder</p>"
            "<p>Ben Tossell</p><p>Makerpad Founder</p>"
            "<h2>Founders</h2><div><h3>Ada Lovelace</h3><p>Chief Executive Officer</p></div>")
    assert [p["name"] for p in extract_people(page)] == ["Ada Lovelace"]

from jobagent.ats import (AtsRegistry, GreenhouseAdapter, RecruiteeAdapter,
                          SmartRecruitersAdapter)
from jobagent.company import Company, company_key
from jobagent.contacts import discover_contacts, merge_contacts
from jobagent.crawler import Link, PublicCrawler
from jobagent.discovery import DiscoveryService, harvest_ats_boards
from jobagent.job import Job
from jobagent.registry import crawl_company_jobs, import_ats_boards
from jobagent.stipend import benchmark_for
from jobagent.store import JobStore


class AllowAll:
    def allowed(self, url):
        return True


class FakeSource:
    def __init__(self, name, jobs):
        self.name = name
        self.jobs = jobs

    def fetch(self):
        return self.jobs


class FakeCrawler:
    def job_links(self, seeds, allowed_hosts=None, max_pages=1, max_depth=1):
        return [Link("https://acme.test/jobs/java-intern", "Java Developer Intern")]

    def page_text(self, url, allowed_hosts=None):
        return "Java, Spring Boot and SQL internship in Surat. Apply now."


def test_company_key_normalizes_legal_suffixes():
    assert company_key("Acme Technologies Pvt. Ltd.") == "acme"
    assert company_key("Acme Tech") == "acme"


def test_greenhouse_adapter_normalizes_board():
    url = "https://boards-api.greenhouse.io/v1/boards/acme/jobs?content=true"
    payload = {"jobs": [{
        "id": 7, "title": "Java Developer Intern", "absolute_url": "https://acme.test/jobs/7",
        "location": {"name": "Surat, India"}, "content": "<p>Java and Spring Boot</p>",
        "updated_at": "2026-01-01",
    }]}

    def fetcher(fetch_url, hosts):
        assert fetch_url == url
        assert "boards-api.greenhouse.io" in hosts
        return payload

    adapter = GreenhouseAdapter(fetcher=fetcher)
    jobs = adapter.fetch_jobs(Company("Acme", city="Surat"), "acme")
    assert len(jobs) == 1
    assert jobs[0].title == "Java Developer Intern"
    assert jobs[0].company == "Acme"
    assert jobs[0].location == "Surat, India"
    assert jobs[0].key == "Greenhouse:acme:7"


def test_recruitee_adapter_normalizes_board():
    payload = {"offers": [{
        "id": 42, "title": "Analytics Intern", "location": "Bengaluru, India",
        "careers_url": "https://acme.recruitee.com/o/analytics-intern",
        "published_at": "2026-11-26 13:38:14 UTC", "remote": False, "hybrid": False,
        "department": "Technology", "description": "<p>SQL and Python analytics.</p>",
    }]}

    def fetcher(url, hosts):
        assert url == "https://acme.recruitee.com/api/offers/"
        assert hosts == {"acme.recruitee.com"}
        return payload

    adapter = RecruiteeAdapter(fetcher=fetcher)
    jobs = adapter.fetch_jobs(Company("Acme"), "acme")
    assert jobs[0].source == "Recruitee"
    assert jobs[0].key == "Recruitee:acme:42"
    assert jobs[0].title == "Analytics Intern"
    assert jobs[0].description == "SQL and Python analytics."
    assert not jobs[0].remote


def test_remote_detection_does_not_treat_hybrid_as_remote():
    assert not GreenhouseAdapter._remote(
        "Hybrid - San Francisco, CA", "Coinbase is a remote-first company.", False)
    assert GreenhouseAdapter._remote("Remote - India", "Build with us.", False)
    assert GreenhouseAdapter._remote("Bengaluru, India", "This is a fully remote role.", False)


def test_smartrecruiters_adapter_normalizes_board():
    payload = {"content": [{
        "id": "7440001", "name": "Software Engineering Intern",
        "company": {"name": "Freshworks"},
        "location": {"city": "Bengaluru", "region": "Karnataka", "country": "India"},
        "department": {"label": "Engineering"}, "typeOfEmployment": {"label": "Intern"},
        "releasedDate": "2026-01-01",
    }]}

    def fetcher(url, hosts):
        assert url.endswith("/v1/companies/Freshworks/postings?limit=100")
        return payload

    adapter = SmartRecruitersAdapter(fetcher=fetcher)
    jobs = adapter.fetch_jobs(Company("Freshworks"), "Freshworks")
    assert jobs[0].title == "Software Engineering Intern"
    assert jobs[0].location == "Bengaluru, Karnataka, India"
    assert jobs[0].url == "https://jobs.smartrecruiters.com/Freshworks/7440001"


def test_ats_registry_detects_supported_urls():
    registry = AtsRegistry()
    adapter, token = registry.detect("https://jobs.lever.co/acme")
    assert adapter.name == "lever" and token == "acme"
    adapter, token = registry.detect("https://apply.workable.com/acme/")
    assert adapter.name == "workable" and token == "acme"
    adapter, token = registry.detect("https://careers.smartrecruiters.com/Freshworks")
    assert adapter.name == "smartrecruiters" and token == "Freshworks"
    adapter, token = registry.detect("https://lenskartcareers.recruitee.com/")
    assert adapter.name == "recruitee" and token == "lenskartcareers"
    adapter, token = registry.detect("https://example.test/careers")
    assert adapter is None and token == ""


def test_public_crawler_finds_job_links_through_careers_page():
    pages = {
        "https://acme.test/": '<a href="/careers">Careers</a>',
        "https://acme.test/careers": '<a href="/jobs/java-intern">Java Developer Intern</a>',
    }

    def fetcher(url, hosts):
        return pages[url], "acme.test"

    crawler = PublicCrawler(fetcher=fetcher, robots=AllowAll(), delay=0)
    links = crawler.job_links("https://acme.test/", {"acme.test"}, max_pages=5, max_depth=2)
    assert [link.url for link in links] == ["https://acme.test/jobs/java-intern"]


def test_public_crawler_discovers_external_company_links():
    html = ('<a href="https://other.test/">Other Co</a>'
            '<a href="https://linkedin.com/company/acme">LinkedIn</a>'
            '<a href="/about">About</a>')

    def fetcher(url, hosts):
        return html, "acme.test"

    crawler = PublicCrawler(fetcher=fetcher, robots=AllowAll(), delay=0)
    links = crawler.external_links("https://acme.test/")
    assert [link.url for link in links] == ["https://other.test/"]


def test_crawl_company_jobs_builds_job_from_page():
    jobs = crawl_company_jobs(Company("Acme", careers_url="https://acme.test/careers",
                                      city="Surat"), crawler=FakeCrawler())
    assert len(jobs) == 1
    assert jobs[0].company == "Acme"
    assert "java" in jobs[0].tags


def test_discovery_service_deduplicates_same_role_from_sources():
    first = Job("Greenhouse", "acme:1", "Java Intern", "Acme", "Surat",
                "https://acme.test/jobs/1", "", "Java Spring Boot")
    second = Job("Crawl", "abc", "Java Intern", "Acme Technologies Pvt Ltd", "Surat",
                 "https://acme.test/jobs/1", "", "Java Spring Boot")
    result = DiscoveryService([FakeSource("one", [first]), FakeSource("two", [second])]).discover()
    assert len(result["jobs"]) == 1
    assert len(result["stats"]) == 2


class ContactCrawler:
    robots = AllowAll()

    def links(self, seeds, allowed_hosts=None, max_pages=1, max_depth=1, follow=None):
        return [Link("https://acme.test/contact", "Contact")]


def test_contact_discovery_prefers_hiring_address(tmp_path):
    store = JobStore(tmp_path / "contacts.sqlite3")
    store.save_companies([Company("Microsoft India", website="https://acme.test",
                                  city="Hyderabad")])
    html = ('<a href="mailto:careers@acme.test">Careers</a> '
            'support@acme.test privacy@acme.test '
            '30ed5fe42dcf432e8d986e3cb3a148cd@o515678.ingest.sentry.io')

    def fetcher(url, hosts):
        return html, "acme.test"

    result = discover_contacts(store, min_stipend=0, crawler=ContactCrawler(), fetcher=fetcher)
    assert result["found"][0]["email"] == "careers@acme.test"
    assert result["found"][0]["type"] == "hr"
    path = tmp_path / "contacts.json"
    path.write_text('{"Existing Co": {"email": "hr@existing.test"}}', encoding="utf-8")
    added = merge_contacts(path, result["found"])
    assert added == 1
    assert "Microsoft India" in path.read_text(encoding="utf-8")


def test_stipend_benchmark_does_not_match_unrelated_company():
    benchmarks = {"tata-motors": 25000, "microsoft-india": 80000}
    assert benchmark_for("Tata Consultancy Services", benchmarks) is None
    assert benchmark_for("Microsoft", benchmarks) == 80000


def test_company_upsert_preserves_existing_metadata(tmp_path):
    store = JobStore(tmp_path / "companies.sqlite3")
    store.save_companies([Company("Acme", website="https://acme.test",
                                  careers_url="https://acme.test/careers",
                                  city="Pune", ats="greenhouse", ats_token="acme")])
    store.save_companies([Company("Acme", city="")])
    row = store.find_company("acme")
    assert row["website"] == "https://acme.test"
    assert row["careers_url"] == "https://acme.test/careers"
    assert row["city"] == "Pune"
    assert row["ats"] == "greenhouse"


def test_ats_board_import_enriches_matching_companies(tmp_path):
    store = JobStore(tmp_path / "companies.sqlite3")
    store.save_companies([Company("Acme Technologies", city="Pune")])
    path = tmp_path / "boards.csv"
    path.write_text(
        "ats,slug,company_name,open_jobs,board_url,api_url\n"
        "greenhouse,acme,Acme Technologies,12,https://boards.greenhouse.io/acme,"
        "https://boards-api.greenhouse.io/v1/boards/acme/jobs\n"
        "workday,acme,Acme Technologies,2,https://acme.workday.com,\n"
        "greenhouse,other,Other Co,2,https://boards.greenhouse.io/other,\n",
        encoding="utf-8",
    )
    result = import_ats_boards(store, path)
    row = store.find_company("acme")
    assert result["matched"] == 1
    assert result["updated"] == 1
    assert row["ats"] == "greenhouse"
    assert row["ats_token"] == "acme"
    assert row["careers_url"] == "https://boards.greenhouse.io/acme"


def test_harvest_ats_boards_keeps_only_scoped_internships(tmp_path):
    store = JobStore(tmp_path / "jobs.sqlite3")
    jobs = [
        Job("ATS", "1", "Software Engineer Intern", "Acme", "Bengaluru, India",
            "https://acme.test/1", "", "Python", remote=False),
        Job("ATS", "2", "Software Engineer Intern", "Remote Co", "Berlin, Germany",
            "https://remote.test/2", "", "Python", remote=True),
        Job("ATS", "3", "Software Engineer Intern", "US Co", "Palo Alto, United States",
            "https://us.test/3", "", "Python", remote=False),
        Job("ATS", "4", "Senior Software Engineer", "Acme", "India",
            "https://acme.test/4", "", "Python", remote=False),
    ]
    result = harvest_ats_boards(store, tmp_path / "missing.csv", source=FakeSource("ATS", jobs))
    assert result["fetched"] == 4
    assert result["in_scope"] == 2
    assert store.count() == 2
    assert {job.title for job in store.all_jobs()} == {"Software Engineer Intern"}


def test_discovery_company_limit_prioritizes_routable_companies(tmp_path):
    store = JobStore(tmp_path / "companies.sqlite3")
    store.save_companies([
        Company("Aardvark", city=""),
        Company("Beta", city="", careers_url="https://beta.test/careers"),
        Company("Gamma", city="", ats="greenhouse", ats_token="gamma"),
    ])
    rows = store.all_companies("", 2, prioritize_routes=True)
    assert {row["name"] for row in rows} == {"Beta", "Gamma"}


def test_store_company_send_guard_and_limit(tmp_path):
    store = JobStore(tmp_path / "companies.sqlite3")
    company = Company("Acme Technologies", city="Surat")
    store.save_companies([company])
    assert store.company_count() == 1
    assert not store.company_already_contacted("Acme")
    store.record_company_send("Acme Technologies", "hr@acme.test")
    assert store.company_already_contacted("Acme Technologies Pvt Ltd")
    assert store.company_sends(1)[0]["contact_email"] == "hr@acme.test"
